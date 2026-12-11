"""Measure the effect of the auxiliary gate supply's power draw in previously limiting issued cases."""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from issued import HASHES, FIELDS, simulate
from native import read,verify
from pair_issued import check,fit
def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));check(parts)
    cases=[]
    for suite,ids in [('timing',[14,130,206]),('main',[106,1642,1654,1999,2369,2506])]:
        f=a.issued/(suite+'.csv')
        if hashlib.sha256(f.read_bytes()).hexdigest()!=HASHES[suite]:raise ValueError(suite)
        with f.open() as h:records=list(csv.DictReader(h))
        for idx in ids:cases.append((suite,idx,fit(parts,records[idx-1])))
    def run_case(job):
        suite,idx,(circuit,stop,clk,vz),node,ma=job
        # 8.8 V auxiliary rail at 75% efficiency. Input loading starts between
        # 2.6 and 3.0 V. The smooth enable avoids an impossible constant-power
        # load at 0 V. This only tests the demand on the existing regulator.
        power=8.8*ma/1000/.75
        delay='*max(0,min(1,(v(rail)-2.6)/.4))' if node=='rail' else '*max(0,min(1,(v(vin)-5.5)/.4))'
        add=f'Bauxload {node} 0 I={{{power:.9g}*max(0,min(1,v({node})/1.6))/max(1.6,v({node})){delay}}}\n'
        test=circuit.replace('.options',add+'.options',1)
        digest=hashlib.sha256(test.encode()).hexdigest()
        _,m=simulate((digest,(test,stop,clk,vz)),SimpleNamespace(work=a.out,spice=a.spice))
        return [suite,idx,node,ma,8.8,.75,digest,*m]
    jobs=[(*c,n,m) for c in cases for n in ('rail','vin') for m in (0,20,30,40)]
    a.out.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(a.jobs) as ex:rows=list(ex.map(run_case,jobs))
    with (a.out/'supply-load.csv').open('w') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow(['suite','row','supply_drawn_from','bias_load_mA','bias_V','efficiency','deck_sha256','solve',*FIELDS,'averaged_screen']);w.writerows(rows)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','issued','out'):ap.add_argument(k,type=Path)
    ap.add_argument('--spice',default='ngspice');ap.add_argument('--jobs',default=4,type=int)
    run(ap.parse_args())
