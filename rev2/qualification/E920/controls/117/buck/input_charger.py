"""Independent Y demand from extended R413 drift, plus explicit leakage."""
from pathlib import Path
from itertools import product
import sys
import physical,recorder,y_route
from inlet import write,require


def jobs():
    population=list(y_route.cases())
    for i,clock,esr in product((0,24,48,72),(490.,775.),(.001,.080)):
        q=population[i]
        for extra in (0.,.0005,.001):
            yield dict(q,group='Y'+str(i),changes=dict(q['changes'],pwm_kHz=clock),
                 network=dict(q['network'],ye=esr,backupExtra=.000004+extra))


def run(dest,folder):
    original=recorder.harness
    def patch():
        text=y_route.harness(original)
        anchor='w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);'
        require(text.count(anchor)==1,'charger load')
        return text.replace(anchor,'w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad+.00047*norm(w.Y),h,imax,imin);')
    try:
        recorder.harness=patch
        data=physical.solve(folder,list(jobs()))
        for q in data:
            q['additional_uA']=(q['backupExtra']-.000004)*1e6
            q['bound_R_ohm']=1/(1/171.+q['additional_uA']*1e-6/3.83)
            q['include_C162_uA']=470
            q['include_poly_uA']=600
        write(dest/'pwm-charger-HOLD.csv',data)
    finally:
        recorder.harness=original


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
