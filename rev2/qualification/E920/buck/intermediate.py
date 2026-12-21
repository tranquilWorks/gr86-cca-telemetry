"""Challenge sampled collapse around the local slew maxima."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os
import sys
from protection import ramp
from inlet import write


def solve(job):
    folder,n,scenario=job
    work=folder/str(n)
    work.mkdir(exist_ok=True,parents=True)
    row,_=ramp(work,n,scenario)
    (work/'forced.txt').unlink()
    return row


def run(dest,folder):
    cases=[('intermediate',v,v/rate,1.05,1.56,delay,v/.020,.05,cap,th,0.,.04,sink,0)
           for v,rate in [(16,.20),(16,.204),(16,.22),(12.6,.204),(12.6,.20),(8,.204)]
           for cap,th in [('typ',.8),('typ',2.4),('junction',.8),('junction',2.4)]
           for delay,sink in [(9.9,.003),(9.9,.005),(14.,.005),(20.,.010)]]
    with ProcessPoolExecutor(max_workers=int(os.environ.get("EN_JOBS","2"))) as pool:
        rows=list(pool.map(solve,[(folder,n,case)for n,case in enumerate(cases)]))
    write(dest/'intermediate-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
