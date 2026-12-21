"""Rechallenge C175 damping, winding, low-line RF and converter loading."""
from itertools import product
from pathlib import Path
import sys
from inlet import write
from physical import solve
import extracted
import recorder


def cases():
    # The largest displacement was measured at index 26 for the lower
    # charge, 16 V, low-loss T/X, 28 uF P and 91 mOhm arm before copper.
    samples=list(extracted.cases())
    for route,esr,L,yfloor,phase,pwm in product((.5,1.),(.016,.024,.035,.05,.065),
                      (2.,8.,16.),(4.55,4.67),(0.,.5),(460.,700.)):
        recent=samples[26 if route==.5 else 98]
        q=dict(recent,group='guarded' if yfloor>4.55 else 'fixed',attempts=1,
             changes=dict(recent['changes'],maxstep_us=.05,pwm_kHz=pwm,phase_cycles=phase),
             network=dict(recent['network'],yv=yfloor,nH175=L,ohm175=esr))
        yield q
    # The 1.8 V coefficient extrapolated to 3.46 V is faster than
    # the 3.6 V data. Include every restart and both phase extrema.
    for attempts,phase,clock,storage in product((1,2,3),(0.,.25,.5,.75),(460.,700.),(False,True)):
        base=samples[26 if not storage else 98]
        yield dict(base,group='fast socket',attempts=attempts,edge=.75,
               changes=dict(base['changes'],maxstep_us=.05,pwm_kHz=clock,phase_cycles=phase))


def run(dest,folder):
    base=recorder.harness
    try:
        recorder.harness=lambda:extracted.harness(base)
        rows=solve(folder,list(cases()))
    finally:
        recorder.harness=base
    write(dest/'damping-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
