"""Refine the four most sensitive EN and upstream warning edge families."""
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import sys
from inlet import write
from vin_transition import execute


def cases():
    for tau in (95,500):
        for scale,cold,source,part,gate,bank,key in (
                (.5,False,12.6,'cold',6.3,.35,1),
                (1.1,True,12.6,'cold',6.3,.35,0),
                (1.1,False,15.9,'low',6.3,.35,0),
                (1.1,True,12.6,'cold',7.3,1.56,1)):
            yield scale,cold,(source,part,gate,bank,key,.03125),tau


def run(dest,folder):
    folder.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=int(os.environ.get('EN_JOBS','1'))) as pool:
        data=list(pool.map(execute,[(i,q,folder) for i,q in enumerate(cases())]))
    write(dest/'vin-resolution-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
