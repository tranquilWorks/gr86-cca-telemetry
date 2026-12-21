"""Resolve the rail tail near the smallest upper EN margin."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from itertools import product
import os
import sys
from tolerance import solve
from inlet import write
import protection


def run(dest,folder):
    scenarios=list(protection.cases())
    jobs=[]
    cases=[(k,t,.100)for k,t in product(range(62,82),(1.2,1.4,1.6))]
    cases.extend((k,t,.025)for k,t in product((63.5,64,64.5,65,78.5,80),(.8,1.0,1.2)))
    cases.extend((k,.8,.0125)for k in (64,64.5,78.5))
    for fall,vth,step in cases:
        case=list(scenarios[60])
        case[2]=fall
        case[6]=800
        case[7]=step
        case[9]=vth
        jobs.append((folder,len(jobs),60,case,(1,-1,-1,-1,0)))
    for fall,vth,side in product((64,65,70,76,78.5,80),(.8,1.4),(-1,1)):
        case=list(scenarios[60])
        case[2]=fall
        case[6]=800
        case[7]=.025
        case[9]=vth
        jobs.append((folder,len(jobs),60,case,(1,-1,-1,-1,side)))
    with ProcessPoolExecutor(max_workers=int(os.environ.get("EN_JOBS","3")))as pool:
        rows=list(pool.map(solve,jobs))
    write(dest/'dense-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
