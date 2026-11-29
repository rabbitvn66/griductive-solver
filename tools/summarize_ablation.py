"""Audit ablation counters and export reproducible tables; no timing runs."""
import csv
import hashlib
import json
from pathlib import Path
import statistics as st

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'experiments/ablation_2026-11-27'


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str,r))+' |' for r in rows])


def main():
    rows=list(csv.DictReader((OUT/'results.csv').open(encoding='utf-8')))
    assert len(rows)==72 and all(r['outcome']=='MATCH' for r in rows)
    manifest=json.loads((OUT/'manifest.json').read_text())
    assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in manifest['hashes'].items())
    assert all(hashlib.sha256((OUT/p).read_bytes()).hexdigest()==h for p,h in manifest['workload_hashes'].items())
    def group(pid,e,p):
        g=[r for r in rows if (r['puzzle_id'],r['encoding'],r['policy'])==(pid,e,p)]
        assert len(g)==3 and {r['repeat'] for r in g}=={'1','2','3'}
        for f in ('builds','sat_calls','decisions','propagations','backtracks','max_aux','max_clauses'):
            assert len({r[f] for r in g})==1
        return g
    def val(pid,e,p,k):
        return st.median(float(r[k]) for r in group(pid,e,p))
    def pair(pid,k):
        return f"{val(pid,'direct','first',k):.2f} → {val(pid,'aux','first',k):.2f}"
    summary=[]; full=[]
    for pid in sorted({r['puzzle_id'] for r in rows}):
        g=[r for r in rows if r['puzzle_id']==pid]
        assert len({r['sat_calls'] for r in g})==len({r['builds'] for r in g})==1
        if pid=='puzzle_05':
            for p in ('first','frequency'):
                for f in ('decisions','propagations','backtracks','max_clauses','max_aux'):
                    assert val(pid,'direct',p,f)==val(pid,'aux',p,f)
        ratio=val(pid,'direct','first','wall_ms')/val(pid,'aux','first','wall_ms')
        summary.append([pid,f"{int(val(pid,'direct','first','max_clauses'))} → {int(val(pid,'aux','first','max_clauses'))}",int(val(pid,'aux','first','max_aux')),pair(pid,'build_ms'),pair(pid,'sat_ms'),f'{ratio:.2f}×'])
        for e in ('direct','aux'):
            for p in ('first','frequency'):
                times=[float(r['wall_ms']) for r in group(pid,e,p)]
                full.append([pid,e,p,f"{val(pid,e,p,'build_ms'):.2f}",f"{val(pid,e,p,'sat_ms'):.2f}",f'{st.median(times):.2f} [{min(times):.2f}–{max(times):.2f}]',int(val(pid,e,p,'decisions')),int(val(pid,e,p,'propagations')),int(val(pid,e,p,'backtracks'))])
    headers=['Puzzle','Encoding','Chọn biến','Dựng CNF (ms)','SAT (ms)','Tổng replay (ms) [min–max]','Decisions','Propagations','Backtracks']
    (OUT/'summary_all.md').write_text(table(['Puzzle','Clause direct → aux','Biến phụ aux','Dựng CNF ms: direct → aux','SAT ms: direct → aux','Tỷ số thời gian direct/aux'],summary)+'\n',encoding='utf-8')
    (OUT/'factorial_puzzle06.md').write_text(table(headers[1:],[r[1:] for r in full if r[0]=='puzzle_06'])+'\n',encoding='utf-8')
    (OUT/'full_table.md').write_text(table(headers,full)+'\n',encoding='utf-8')
    checks=json.loads((OUT/'projection_checks.json').read_text())
    result=dict(cases=72,outcomes={'MATCH':72},projection_assignments=sum(c['assignments'] for c in checks),
                projections=len(checks),hashes_verified=True,repeat_counters_identical=True,
                same_build_and_query_count_per_puzzle=True,negative_control_puzzle05=True)
    (OUT/'audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
