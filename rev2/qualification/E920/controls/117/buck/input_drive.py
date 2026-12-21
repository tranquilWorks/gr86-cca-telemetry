"""Re-cross the actual U156 and aggregate leakage loads against the AC study."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import sys

from input_board import artwork
import input_edges as ac
from input_check import read
from input_spice import run
from inlet import HERE,require,write


def recalculate(dest,scratch):
    artwork.toolcheck()
    q=read(HERE/'load-HOLD.csv')
    cases=('fitted','leakage + R413 stress')
    levels={r['population']:float(r['total_A'])for r in q if r['bound']=='simultaneous load'
            and r['population']in cases}
    require(len(levels)==2 and levels['fitted']==.869025775 and
            levels['leakage + R413 stress']==.870695775,'U156 service budget')
    rows=[];low=[]
    for profile,bank,kHz in product(ac.SWEEPS,(.35,1.,1.56),ac.FREQ):
        for vin,edge,label in product(ac.LINES+ac.LOW,ac.EDGE,cases):
            target=low if vin in ac.LOW else rows
            target.append(dict(population=label,**ac.solve(profile,bank,kHz,edge,vin,levels[label],n=16384)))
    write(dest/'pwm-drive-HOLD.csv',rows)
    write(dest/'pwm-drive-low-HOLD.csv',low)
    tasks=list(product(ac.SWEEPS,(.35,1.56),(440,560),('cold','hot'),(8.,16.),cases))
    def worker(job):
        i,(profile,bank,f,mode,vin,label)=job
        data=run(scratch/str(i),profile,bank,f,8192,mode,vin,levels[label])
        return [dict(population=label,**r)for r in data]
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        enables=[r for group in pool.map(worker,enumerate(tasks))for r in group]
    write(dest/'pwm-drive-enable-HOLD.csv',enables)
    print(len(rows),'power,',len(low),'cut,',len(enables),'enable')


if __name__=='__main__':
    recalculate(Path(sys.argv[1]),Path(sys.argv[2]))
