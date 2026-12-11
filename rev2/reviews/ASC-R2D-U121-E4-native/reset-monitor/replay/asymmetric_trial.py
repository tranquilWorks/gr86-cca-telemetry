"""Screen unequal high/low turn-on resistance at the limiting line and clock conditions."""
import argparse,csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from gate_network_windows import solve
from channel_energy import measure

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('work',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=3)
    a=p.parse_args()
    options=[(4.7,0),(10,0),(22,0),(0,10)]
    windows=[('balanced-clock/locked','16-3.3-3.3-0.503-0.04-0.15-420'),('balanced-powered/pin','7.8-3.267-3.135-0.503-0.16-0.99-420'),('balanced-powered/lost-high','7.8-3.267-3.135-0.503-0.16-0.99-420')]
    def run(job):
        (high,low),(group,case)=job
        out=a.out/f'high-{high}-low-{low}'/group.split('/')[-1]/case
        r=solve(a.work/group/case,out,high,2,'gear',a.spice,low)
        if r['solve']=='measured':
            rows=list(measure(out));t=sum(float(x[3]) for x in rows)
            r.update(max_pair_channel_W=max(x[5]+x[6] for x in rows),mean_pair_channel_W=sum((x[5]+x[6])*float(x[3]) for x in rows)/t)
        return r
    with ThreadPoolExecutor(a.jobs) as pool:rows=list(pool.map(run,[(o,w) for o in options for w in windows]))
    with (a.out/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
