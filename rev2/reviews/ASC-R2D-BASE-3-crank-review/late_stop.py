"""Revisit the two single late shutdowns without changing the normal hold rule."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import csv
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from input_study import run

if __name__=='__main__':
    args=[('restart_memory','high',.99,.25,ramp,'falling',8.317,step,dwell)
          for ramp,step,dwell in product((1,10),(5,2.5,1.25),(.04,.16))]
    with ProcessPoolExecutor(4) as pool:
        for i,r in enumerate(pool.map(run,args)):
            if not i:
                writer=csv.DictWriter(sys.stdout,r,lineterminator='\n')
                writer.writeheader()
            writer.writerow(r)
            sys.stdout.flush()
