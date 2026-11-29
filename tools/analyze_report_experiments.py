"""Audit the report runs and export data-derived Markdown tables (no new timing)."""
import ctypes
import hashlib
import json
import platform
import statistics as st
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.game.loader import load_puzzle
from src.logic.kb_builder import CNFEncoder

OUT = ROOT / 'experiments/report_2026-11-26'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(map(str, headers)) + ' |',
                       '| ' + ' | '.join(['---'] * len(headers)) + ' |'] +
                      ['| ' + ' | '.join(map(str, row)) + ' |' for row in rows])


def main():
    rows = []
    traces = {}
    for name in ('main', 'failures'):
        manifest = read_json(OUT / name / 'manifest.json')
        assert all(hashlib.sha256(Path(p['path']).read_bytes()).hexdigest() == p['sha256'] for p in manifest['puzzles'])
        assert all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h for p, h in manifest['source_sha256'].items())
        for path in sorted((OUT / name / 'traces').glob('*.json')):
            obj = read_json(path)
            r, t = obj['result'], obj['trace']
            key = (r['puzzle_id'], r['variant'], r['mode'], r['repeat'])
            traces[key] = t
            rows.append(r)
            assert r['sat_calls'] == r['agent_sat_calls'] + r['verifier_sat_calls']
            if t is not None:
                assert r['sat_calls'] == t['metrics']['agent']['sat_calls'] + t['metrics']['verifier']['sat_calls']
                assert r['deduction_steps'] == len(t['steps'])
    assert len(rows) == 120
    ids = [f'puzzle_{i:02}' for i in range(1, 7)]
    configs = [('baseline', 'step'), ('shortcut', 'step'), ('baseline', 'wave'), ('shortcut', 'wave')]
    def group(pid, v='shortcut', mode='step'):
        return [r for r in rows if (r['puzzle_id'],r['variant'],r['mode']) == (pid,v,mode)]
    def row(pid,v='shortcut',mode='step'):
        g = group(pid,v,mode)
        assert len(g)==3
        fields = ('outcome','primary_vars','auxiliary_vars','cnf_clauses','sat_calls','decisions','propagations','backtracks','deduction_steps','reveal_waves','agent_sat_calls','verifier_sat_calls')
        assert all(all(r[f] == g[0][f] for f in fields) for r in g)
        return g[0]
    same_sequences = 0
    proofs = 0
    for pid in ids:
        for mode in ('step','wave'):
            for repeat in (1,2,3):
                def sequence(v):
                    return [(s['cell_id'], s['verdict'], s['newly_revealed_clue_id']) for s in traces[pid,v,mode,repeat]['steps']]
                assert sequence('baseline') == sequence('shortcut')
                same_sequences += 1
        for v,mode in configs:
            base = traces[pid,v,mode,1]
            assert all(traces[pid,v,mode,i]['steps'] == base['steps'] or
                       [(s['cell_id'],s['verdict']) for s in traces[pid,v,mode,i]['steps']] ==
                       [(s['cell_id'],s['verdict']) for s in base['steps']] for i in (2,3))
            for repeat in (1,2,3):
                t = traces[pid,v,mode,repeat]
                size = row(pid,v,mode)['size']
                for step in t['steps']:
                    c = step['cell_id']
                    var = (int(c[1:])-1)*size + ord(c[0])-64
                    opposite = -var if step['verdict']=='CRIMINAL' else var
                    queries = step['queries'] if mode=='step' else next(w['queries'] for w in t['waves'] if step['step'] in w['step_numbers'])
                    assert any(q['assumptions']==[opposite] and q['result']=='UNSAT' for q in queries)
                    proofs += 1
    dataset = []
    clue_totals = Counter()
    regions = Counter()
    clause_counts = []
    for pid in ids:
        p = load_puzzle(str(ROOT / f'data/puzzles/{pid}.json'))
        counts = Counter(c.type for c in p['clues_by_id'].values())
        clue_totals.update(counts)
        dataset.append([pid, f"{p['size']}×{p['size']}", len(p['initial_revealed']), sum(counts.values()), counts['FACT'], counts['FLAVOR']])
        for clue in p['clues_by_id'].values():
            clause_counts.append(dict(puzzle_id=pid, clue_id=clue.clue_id, type=clue.type,
                                     clauses=len(CNFEncoder(p['size']).encode_clue(clue))))
            for k in ('region','left_region','right_region'):
                if k in clue.params:
                    regions[clue.params[k]['type']] += 1
    details, calls, times, roles = [], [], [], []
    for pid in ids:
        r = row(pid)
        details.append([pid, f"{r['primary_vars']}/{r['auxiliary_vars']}", r['cnf_clauses'], r['decisions'], r['propagations'], r['backtracks'], r['deduction_steps'], r['outcome']])
        calls.append([pid] + [row(pid,v,m)['sat_calls'] for v,m in configs] + [row(pid,mode='wave')['reveal_waves']])
        ts = []
        for v,m in configs:
            values = [x['solve_runtime_ms'] for x in group(pid,v,m)]
            ts.append(f'{st.median(values):.1f} [{min(values):.1f}–{max(values):.1f}]')
        times.append([pid]+ts)
        roles.append([pid, r['agent_sat_calls'], r['verifier_sat_calls'], row(pid,mode='wave')['agent_sat_calls'],row(pid,mode='wave')['verifier_sat_calls']])
    failures=[]
    for pid in ('puzzle_07_unsolvable','puzzle_08_notunique','demo_error_01_multiple_solutions','demo_error_02_false_clue'):
        r=row(pid)
        t=traces[pid,'shortcut','step',1]
        failures.append([pid,r['outcome'],r['cnf_clauses'],r['sat_calls'], str(t['solved_cells'])+'/9' if t else 'Chưa nạp',r['error'] or 'Không có verdict bị ép'])
    totals = {v+'/'+m: sum(r['sat_calls'] for r in rows if r['puzzle_id'] in ids and (r['variant'],r['mode'])==(v,m)) for v,m in configs}
    env = {'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
           'python':sys.version,'platform':platform.platform(),'processor':platform.processor()}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
            env['cpu']=winreg.QueryValueEx(key,'ProcessorNameString')[0].strip()
        class Memory(ctypes.Structure):
            _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(x,ctypes.c_ulonglong) for x in ('total','avail','totalpage','availpage','totalvirtual','availvirtual','extended')]
        mem=Memory(); mem.length=ctypes.sizeof(mem)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            env['ram_gib']=round(mem.total/2**30,2)
    except OSError:
        pass
    # Preserve the recorded measurement environment when auditing stored runs.
    # The current Git HEAD can differ after publishing or history maintenance.
    if (OUT / 'audit.json').exists():
        env = read_json(OUT / 'audit.json').get('environment', env)
    audit={'environment':env,'outcomes':dict(Counter(r['outcome'] for r in rows)),
           'same_verdict_sequences':same_sequences,'verdicts_with_opposite_UNSAT_query':proofs,
           'clue_totals':dict(clue_totals),'region_occurrences':dict(regions),
           'sat_call_totals_main':totals,'per_clue_clauses':clause_counts,
           'role_counts':roles,'hashes_verified':True,'repeat_counters_identical':True}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    sections = [table(['Puzzle','Cỡ','Lật sẵn','Tổng clue','FACT','FLAVOR'],dataset),
                table(['Puzzle','Biến chính/phụ','Clause tối đa','Decisions','Propagations','Backtracks','Steps','Outcome'],details),
                table(['Puzzle','baseline/step','shortcut/step','baseline/wave','shortcut/wave','Wave'],calls),
                table(['Puzzle','baseline/step','shortcut/step','baseline/wave','shortcut/wave'],times),
                table(['Case','Outcome','Clause','SAT calls','Ô đã lật','Lý do'],failures)]
    for i, section in enumerate(sections,1):
        (OUT/f'table_{i}.md').write_text(section+'\n',encoding='utf-8')
    print(json.dumps({k: audit[k] for k in ('outcomes', 'same_verdict_sequences',
                    'verdicts_with_opposite_UNSAT_query', 'hashes_verified',
                    'repeat_counters_identical')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
