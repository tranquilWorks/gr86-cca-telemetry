"""Distinguish a fixed 4.55 V transfer load from physically coupled U151 input."""
from pathlib import Path
import sys
from inlet import write
import extracted
from physical import solve
import recorder


def trials():
    for q in extracted.cases():
        c=q['changes']
        if c['local_V']!=16 or c['divider_extreme']!= -1:
            continue
        # Remove only the 4.67 V guard in the load demand calculation.
        # Keep physical X and Y acceptance thresholds unchanged.
        for kind,damping,yfloor in (('fixed 4.55 V',.065,4.55),
                                    ('low Z fixed',.035,4.55),
                                    ('low Z guarded',.035,4.67),
                                    ('without C175',0.,4.67)):
            n=dict(q['network'],yv=yfloor)
            if damping:
                n['ohm175']=damping
            else:
                n['cap175']=0.
            yield dict(q,group=kind,network=n)


def run(dest,folder):
    original=recorder.harness
    try:
        recorder.harness=lambda:extracted.harness(original)
        rows=solve(folder,list(trials()))
    finally:
        recorder.harness=original
    write(dest/'forced-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
