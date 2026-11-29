"""Freeze public gameplay queries, then replay a controlled 2x2 ablation."""
import csv
from dataclasses import asdict
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import platform
import random
import subprocess
import sys
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.agent.deduction import LogicAgent
from src.agent.uniqueness import PuzzleValidator
from src.agent.verifier import EntailmentVerdictVerifier
from src.controller.controller import AutoSolveController
from src.game.engine import GameEngine
from src.game.loader import load_puzzle
from src.logic.kb_builder import CNFEncoder
from src.sat.dpll import DPLLSolver
from src.verification.ablation import AuxiliaryCompareEncoder, FrequencyDPLL
from src.verification.semantics import SemanticEvaluator
from src.logic.regions import resolve_region

OUT=ROOT/'experiments/ablation_2026-11-27'


def capture(path):
    events=[]
    current={}
    class Encoder(CNFEncoder):
        def build_kb(self,state):
            formula=super().build_kb(state)
            index=len(events)
            events.append(('build',index,state))
            current[id(formula)]=index
            return formula
    class Solver(DPLLSolver):
        def solve(self,formula,assumptions=None):
            result=super().solve(formula,assumptions)
            events.append(('solve',current[id(formula)],list(assumptions or []),result.status.value))
            return result
    verifier=EntailmentVerdictVerifier(Encoder,Solver(),False)
    validator=PuzzleValidator(CNFEncoder,DPLLSolver())
    engine=GameEngine(verifier,check_uniqueness=validator.check_uniqueness)
    engine.load(str(path))
    result=AutoSolveController(engine,LogicAgent(Encoder,Solver(),False),'step',verifier).run()
    assert result.status.value=='SOLVED'
    # Final KB shape is observed separately; no synthetic solve query is added.
    final=result.final_state
    return events,final,[(s.cell_id,s.verdict.value) for s in result.steps]


def worker(events,final,encoding,policy,connection):
    row=dict(outcome='ERROR',build_ms=0.,sat_ms=0.,wall_ms=0.,sat_calls=0,
             builds=0,decisions=0,propagations=0,backtracks=0,max_clauses=0,max_aux=0,error=None)
    encoder_type=CNFEncoder if encoding=='direct' else AuxiliaryCompareEncoder
    solver=DPLLSolver() if policy=='first' else FrequencyDPLL()
    started=perf_counter()
    current_index=None
    formula=None
    try:
        for event in events:
            if event[0]=='build':
                _,current_index,state=event
                start=perf_counter()
                formula=encoder_type(state.size).build_kb(state)
                row['build_ms']+=(perf_counter()-start)*1000
                row['builds']+=1
                row['max_clauses']=max(row['max_clauses'],len(formula.clauses))
                row['max_aux']=max(row['max_aux'],formula.num_aux_vars)
            else:
                _,index,assumptions,expected=event
                assert index==current_index
                start=perf_counter()
                result=solver.solve(formula,assumptions)
                row['sat_ms']+=(perf_counter()-start)*1000
                row['sat_calls']+=1
                for field in ('decisions','propagations','backtracks'):
                    row[field]+=getattr(result.stats,field)
                assert result.status.value==expected, (index,assumptions,expected,result.status.value)
        row['wall_ms']=(perf_counter()-started)*1000
        last=encoder_type(final.size).build_kb(final)
        row['max_clauses']=max(row['max_clauses'],len(last.clauses))
        row['max_aux']=max(row['max_aux'],last.num_aux_vars)
        row['outcome']='MATCH'
    except Exception as exc:
        row['error']=repr(exc)
    connection.send(row)
    connection.close()


def run_case(events,final,encoding,policy,timeout=60):
    ctx=mp.get_context('spawn')
    reader,writer=ctx.Pipe(False)
    process=ctx.Process(target=worker,args=(events,final,encoding,policy,writer))
    process.start(); writer.close()
    try:
        if reader.poll(timeout):
            try:
                return reader.recv()
            except EOFError:
                return dict(outcome='ERROR',error='Worker exited without result')
        return dict(outcome='TIMEOUT',error=f'Exceeded {timeout}s; no completed metrics')
    finally:
        process.join(.1)
        if process.is_alive():
            process.terminate(); process.join()
        reader.close()


def validate_actual_comparisons(paths):
    """Exhaust all assignments on each real comparison's referenced variables."""
    from itertools import product
    checks=[]
    for path in paths:
        puzzle=load_puzzle(str(path))
        for clue in puzzle['clues_by_id'].values():
            if clue.type!='COUNT_COMPARE':
                continue
            cells=sorted(set(resolve_region(clue.params['left_region'],puzzle['size'])+resolve_region(clue.params['right_region'],puzzle['size'])))
            from src.contracts.models import PublicState
            formula=AuxiliaryCompareEncoder(puzzle['size']).build_kb(PublicState('projection',puzzle['size'],(),(clue,),{},0))
            for values in product((False,True),repeat=len(cells)):
                assignment=dict(zip(cells,values))
                expected=SemanticEvaluator().evaluate(clue,assignment,puzzle['size'])
                assumptions=[formula.primary_var_map[c]*(1 if bit else -1) for c,bit in assignment.items()]
                result=DPLLSolver().solve(formula,assumptions)
                assert (result.status=='SAT')==expected
            direct=CNFEncoder(puzzle['size']).build_kb(PublicState('projection',puzzle['size'],(),(clue,),{},0))
            checks.append(dict(puzzle=path.stem,clue=clue.clue_id,assignments=2**len(cells),direct_clauses=len(direct.clauses),aux_clauses=len(formula.clauses),aux_vars=formula.num_aux_vars))
            print('Projection verified:',path.stem,clue.clue_id,2**len(cells),flush=True)
    return checks


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    paths=sorted((ROOT/'data/puzzles').glob('*.json'))
    checks=validate_actual_comparisons(paths)
    (OUT/'projection_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
    workloads={}
    for path in paths:
        events,final,steps=capture(path)
        workloads[path.stem]=(events,final)
        serialized=[(e[0],e[1],asdict(e[2])) if e[0]=='build' else e for e in events]
        (OUT/f'{path.stem}_workload.json').write_text(json.dumps(dict(events=serialized,final=asdict(final),verdicts=steps),ensure_ascii=False,indent=2),encoding='utf-8')
        print('Captured',path.stem,len(events),flush=True)
    manifest=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                  python=sys.version,platform=platform.platform(),repeats=3,timeout_seconds=60,seed=271126,
                  fixed_variant='baseline',fixed_mode='step',
                  definition='Replay identical public build states and assumptions; MATCH means all SAT/UNSAT equal reference; final KB shape outside timing; no process startup or validation in wall_ms',
                  hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths+list((ROOT/'src').rglob('*.py'))+[Path(__file__).resolve()]},
                  workload_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.glob('*_workload.json')})
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    rows=[]
    for repeat in range(1,4):
        order=[(pid,e,p) for pid in workloads for e in ('direct','aux') for p in ('first','frequency')]
        random.Random(271126+repeat).shuffle(order)
        for pid,encoding,policy in order:
            events,final=workloads[pid]
            result=run_case(events,final,encoding,policy)
            row=dict(puzzle_id=pid,encoding=encoding,policy=policy,repeat=repeat,**result)
            rows.append(row)
            keys=list(dict.fromkeys(k for r in rows for k in r))
            with (OUT/'results.csv').open('w',newline='',encoding='utf-8') as handle:
                writer=csv.DictWriter(handle,fieldnames=keys);writer.writeheader();writer.writerows(rows)
            print(pid,encoding,policy,repeat,result['outcome'],round(result.get('wall_ms',0),2),flush=True)


if __name__=='__main__':
    main()
