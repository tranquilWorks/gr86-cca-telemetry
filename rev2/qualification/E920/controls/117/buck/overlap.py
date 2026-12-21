"""Continuous current overrun as a conservative clock-edge overlap challenge."""
from pathlib import Path
import sys
from inlet import write
import probe
import lifecycle
import y_route
import recorder
from physical import solve


def cases(kind):
    if kind=='estimated':
        a,b=list(probe.cases()),list(lifecycle.trials())
        selected=[('shunt',i,a[i])for i in (227,131,179,224)]+[
                  ('media',i,b[i])for i in (388,400,404,464)]
    else:
        c=list(y_route.cases())
        selected=[('Y',i,c[i])for i in (24,72,78)]
    for label,i,q in selected:
        for add in (.003,.004,.006,.013):
            yield dict(q,group=f'{label} {i}',network=dict(q['network'],logicExtra=add))


def run(dest,folder):
    a=solve(folder/'estimated',list(cases('estimated')))
    origin=recorder.harness
    try:
        recorder.harness=lambda:y_route.harness(origin)
        b=solve(folder/'distributed',list(cases('distributed')))
    finally:
        recorder.harness=origin
    write(dest/'overlap-HOLD.csv',a+b)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
