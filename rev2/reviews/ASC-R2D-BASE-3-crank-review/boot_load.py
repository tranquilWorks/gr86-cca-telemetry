"""Vary the assumed load only during the 8.260 V recovery plateau."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import sys

import return_sweep as sweep

base = sweep.study.deck


def run(job):
    corner,level = job
    def deck(*args):
        source,start,end,stop = base(*args)
        # State-dependent load law from the submitted model. Change the current
        # demand during the staged return. It is restored to 0.99 A at 12 V.
        new=f'if(time<{end:.7f},0.99,if(time<{end+.082:.7f},{level},0.99))'
        assert source.count('clip(v(rail),0,5)*0.99')==1
        source=source.replace('clip(v(rail),0,5)*0.99','clip(v(rail),0,5)*'+new)
        return source,start,end,stop
    sweep.study.deck=deck
    try:
        result=sweep.run(('shelf8','issued',corner,.99,.25,2.5))
    finally:
        sweep.study.deck=base
    return dict(recovery_demand_A=level,**result)


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool:
        for i,row in enumerate(pool.map(run,product(('stress','R135+1'),(.15,.30,.50,.75,.85,.90,.95,.99)))):
            if not i:
                w=csv.DictWriter(sys.stdout,row,lineterminator='\n')
                w.writeheader()
            w.writerow(row)
            sys.stdout.flush()
