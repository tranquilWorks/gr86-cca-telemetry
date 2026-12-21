"""Non-production U151 frequency sensitivity using E9.20 physical Y and X paths."""
from pathlib import Path
import sys
from itertools import product
from common import E,compare,require
sys.path.insert(0,str(E/'buck'))
import recorder, y_route, physical, probe


def jobs(distributed):
    cases=list(y_route.cases()) if distributed else list(probe.cases())
    # Base rows include R128 current, X minimum, Y minimum and weakest
    # terminal voltage plus two switched phase alignments on the Y mesh.
    for i,f in product(((0,3,24,27,48,51,72,75) if distributed else (227,131,179,224)),
                    (490.,500.,15770./25.5,15770./24.9,750.,775.)):
        q=cases[i]
        require(q['network']['yv']==4.67 and q['network']['eff']==.8,'selected frequency base')
        yield dict(q,group=('Y' if distributed else 'X')+str(i),attempts=1,
                   changes=dict(q['changes'],pwm_kHz=f,maxstep_us=.05))


def run(folder,write):
    original=recorder.harness
    try:
        rows=physical.solve(folder/'est',list(jobs(False)))
        recorder.harness=lambda:y_route.harness(original)
        rows+=physical.solve(folder/'term',list(jobs(True)))
    finally:
        recorder.harness=original
    for row in rows:
        require(row["min_off_spare_ms"] is None,"single attempt")
        row["min_off_spare_ms"]="n/a"
    compare('frequency-HOLD.csv',rows,write)


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2:]==['--write'])
