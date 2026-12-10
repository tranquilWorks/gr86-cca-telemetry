"""Screen compensation values in independently identified issued load-step and startup corner rows."""
import argparse,csv,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from issued import FIELDS,HASHES,simulate
from pair_issued import check,fit
from native import read,verify
import hashlib
def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));check(parts)
    cases=[]
    for src,nums in [('timing',[14,71,130]),('main',[2494,2506,3711,3723,2367])]:
        f=a.issued/(src+'.csv');assert hashlib.sha256(f.read_bytes()).hexdigest()==HASHES[src]
        with f.open() as h:rr=list(csv.DictReader(h))
        for i in nums:cases.append((src,i,rr[i-1]))
    a.work.mkdir(parents=True,exist_ok=True)
    def trial(job):
        r,c,src,i,row=job;mod=dict(parts)
        for ref,val in [('R124',r),('C125',c)]:mod[ref]=(val,parts[ref][1],parts[ref][2])
        data=fit(mod,row);name=f'{r}-{c}-{src}-{i}'
        return [r,c,src,i,*simulate((name,data),a)[1]]
    with ThreadPoolExecutor(a.jobs) as pool:
        rows=list(pool.map(trial,[(r,c,*row) for r in ('1.6k','1.8k','2k','2.21k','2.49k') for c in ('150n','180n','220n','270n') for row in cases]))
    with (a.work/'corners.csv').open('w') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow(['trial_R124','trial_C125','suite','row','solve',*FIELDS,'pass']);w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('xml','contract','issued','work'):p.add_argument(name,type=Path)
    p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');run(p.parse_args())
