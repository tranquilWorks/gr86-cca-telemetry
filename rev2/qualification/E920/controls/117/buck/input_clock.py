"""Hypothetical external-clock and charger loads before any population decision."""
from pathlib import Path
from itertools import product
import sys
import physical,recorder,y_route
from inlet import write,require


def cases():
    jobs=list(y_route.cases())
    for i,f,phase in product((0,24,48,72),(490.,620.,775.),(0.,.5)):
        q=jobs[i]
        for inc in (.035,.156):
            yield dict(q,group='Y'+str(i),changes=dict(q['changes'],pwm_kHz=f,phase_cycles=phase),
                 network=dict(q['network'],yy=q['network']['yy']+inc,
                              ye=.001 if i in (0,48) else .08))


def run(dest,folder):
    original=recorder.harness
    def patch():
        s=y_route.harness(original)
        anchor='w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);'
        require(s.count(anchor)==1,'external clock load')
        # .001 + .0006 external source and R413 overrun, .00047 additional
        # C162 leakage, .00060 additional C131/C136 load on the X side.
        return s.replace(anchor,'w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad+.00207*norm(w.Y),h,imax,imin);')
    try:
        recorder.harness=patch
        rows=physical.solve(folder,list(cases()))
        for r in rows:
            r['extra_Y_uA']=2070
            r['extra_X_uA']=600
        write(dest/'pwm-clock-HOLD.csv',rows)
    finally:
        recorder.harness=original


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
