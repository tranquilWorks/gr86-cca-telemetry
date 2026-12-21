"""Pair R413 end-of-life overcurrent with the installed TPS and socket."""
from pathlib import Path
from itertools import product
import sys
from inlet import write,require
import input_tps
import input_launch
import input_socket
import input_ft


def series(label):
    for tag,kHz,phase in product(('ft1V8','ftRetry'),(570.,1090.),(0.,.5)):
        case=tag,True,phase,16.,kHz,'resonant',3.,25.,'none'
        yield case,'hot',232.456,0,.56 if not phase else .44,376.,.08,0.
        yield case,'hot',207.682,0,.56 if not phase else .44,376.,.08,.001


def run(dest,scratch):
    rows=[]
    profiles=input_launch.PROFILES
    saved=input_socket.build
    try:
        input_launch.PROFILES=dict(profiles,**input_ft.TESTS)
        for charge in (.001,.0015):
            def build(*args):
                q,r=input_tps.build(*args)
                require(q['network']['backupExtra']==.000604 and r['extra_uA']==2070.,
                        'base Y budget')
                q['network']['backupExtra']=.000004+charge
                r.update(R413_extra_uA=charge*1e6,R413_floor=1./(1./171.+charge/3.83),
                         extra_uA=1470.+charge*1e6)
                return q,r
            input_socket.build=build
            for label in ('hot','cold'):
                rows+=input_socket.solve(dest,scratch/str(charge)/label,label,series,False)
    finally:
        input_socket.build=saved
        input_launch.PROFILES=profiles
    require(len(rows)==64,'R413 wear coverage')
    write(dest/'pwm-wear-HOLD.csv',rows)
    for charge in (1000.,1500.):
        q=[r for r in rows if r['R413_extra_uA']==charge]
        print(charge,len(q),min(float(r['shunt_spare_mA'])for r in q),
              min(float(r['minimum_guard_mV'])for r in q),sum(not r['conditional_screen']for r in q))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
