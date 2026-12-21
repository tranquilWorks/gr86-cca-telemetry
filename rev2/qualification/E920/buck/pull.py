"""R126 production tolerance at nominal R140. Retain the old 2.20k failures in E919."""
import os
import sys
from pathlib import Path
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import protection
from tolerance import solve
from inlet import write


def run(dest,folder):
    jobs=[]
    cases=list(protection.cases())
    for r,fall,vth in product((1950,2050),(62,63,64,65,66,70,78.5),(.8,1.4,2.4)):
        case=list(cases[60])
        case[2]=fall
        case[6]=800
        case[7]=.05
        case[9]=vth
        jobs.append((folder,len(jobs),60,case,(1,-1,-1,-1,0,r)))
    for n,r in product((101,102,103,104,105,131,152,172),(1950,2050)):
        jobs.append((folder,len(jobs),n,cases[n],(-1,1,1,1,0,r)))
    with ProcessPoolExecutor(max_workers=int(os.environ.get("EN_JOBS","3")))as pool:
        rows=list(pool.map(solve,jobs))
    write(dest/'pull-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
