"""Challenge finite U121 load transitions in the resolved inlet network."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import os
from pathlib import Path
import sys
import vin_route
from inlet import write,require


def transition(case,scale,cold,shape):
    # Current at the converter pins is an averaged model. Challenge fast
    # and finite load transitions without touching VIN/EN, the supervisor
    # or the warning tap. The original instantaneous and watts-only
    # load controls remain in vin-route-HOLD.csv, including slew violations.
    code=_build(case,scale,cold,0)
    name='Bbuck VIN5 0 I={v(active)'
    require(code.count(name)==1,'load endpoint')
    return code.replace(name,'''Bbuck VIN5 0 I={v(delivery)*clip(v(VIN5)/.3,0,1)}
Rrate demand delivery 1k
Crate delivery 0 '''+str(shape)+'''p
Bcommand demand 0 V={v(active)''')


_build=vin_route.build


def execute(job):
    vin_route.build=transition
    try:
        return vin_route.single(job)
    finally:
        vin_route.build=_build


def run(dest,folder):
    folder.mkdir(parents=True,exist_ok=True)
    vin_route.deviation()
    cases=product((.5,1.,1.1),(False,True),(
            (12.6,'cold',6.3,.35,1,.125),(12.6,'cold',7.3,1.56,1,.125),
            (12.6,'cold',6.3,.35,0,.125),(15.9,'low',6.3,.35,0,.125)),(95,500))
    with ProcessPoolExecutor(max_workers=int(os.environ.get('EN_JOBS','1'))) as pool:
        data=list(pool.map(execute,[(i,q,folder) for i,q in enumerate(cases)]))
    write(dest/'vin-transition-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
