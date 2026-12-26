"""Move both U1401 and U121 stress trajectories to the fitted W/10 trim."""
import sys
from types import FunctionType
from pathlib import Path
from itertools import product

BASE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE/'buck'))
import sensor_rectifier as drive
from inlet import require


def model(history):
    # The auxiliary direct bound includes the full 50 milliohm
    # contact and an opposed 50 milliohm virtual trace. Re-derive
    # the numerical value independently, including the 2-ohm
    # R1403 pressure and the same 150 nA pin plus board challenge.
    bottom=998.+14.3*(1.-.0005-125.e-5)-history*(.005*14.3+.05)-.05-.05
    require(abs(bottom-{2:1011.931975,3:1011.810475}[history])<1.e-10,
            'WRB endpoints')
    env=dict(vars(drive),LO=bottom)
    for key in ('envelope','exposure','simulate'):
        f=getattr(drive,key)
        env[key]=FunctionType(f.__code__,env,key,f.__defaults__,f.__closure__)
    return env


def points():
    # Hold all other terms of the earlier diode screen fixed.
    for h in (2,3):
        run=model(h)
        for k,t in enumerate(drive.trials('hot')):
            x=run['exposure'](t[0][0])
            legacy=drive.exposure(t[0][0])
            yield dict(index=k,tests=h,bottom_ohm=run['LO'],
                    legacy_ohm=drive.LO,legacy_A=legacy['early_sliding_A'],**x)


def shunt(width):
    for count in (2,3):
        run=model(count)
        for row in run['simulate'](''if width=='90'else width):
            yield dict(width=width,history=count,bottom_ohm=run['LO'],**row)
