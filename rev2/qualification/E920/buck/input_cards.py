"""Additional SD card input capacitance, beyond the installed 34.788 µF test.

Use independent media plus environmental hypotheses, with and without
the 1.56x upper ceramic sensitivity. Do not credit active load relief
for internal card capacitance. Every full-charge retry starts from zero.
"""
from itertools import product
from pathlib import Path
import sys
import input_tps
import input_launch
import input_socket
from inlet import require,write

CASES={
    'reflow5':35.247,  # ceil(22×1.1×1.15×1.07 + 3×.156 + 5), nF
    'full5':39.788,
    'full10':44.788,
}
PROFILES={f'{key}-{ct}-{n}':(ct,.5,3.6,1.2,1.,630000.,n,0.)
          for key,ct,n in product(CASES,(8836,9212),(1,3))}


def cases(label):
    for name,secondary,primary in product(PROFILES,(570.,1090.),(.44,.56)):
        phase=0. if primary==.56 else .5
        case=name,True,phase,16.,secondary,'resonant',3.,25.,'none'
        yield case,'hot',208.618,0,primary,None,None,0.


def build(p,d,case,*args):
    q,r=input_tps.build(p,d,case,*args)
    name=case[0].split('-')[0]
    q['card']=CASES[name]
    r['expected_rush_mA']=q['card']*3.46*1000./r['full_us']
    r.update(medium=name)
    return q,r


def run(dest,scratch):
    rows=[]
    profiles=input_launch.PROFILES
    builder=input_socket.build
    try:
        input_launch.PROFILES=PROFILES
        input_socket.build=build
        for label in ('hot','cold'):
            rows.extend(input_socket.solve(dest,scratch/label,label,cases,False))
    finally:
        input_launch.PROFILES=profiles
        input_socket.build=builder
    require(len(rows)==96,'card coverage')
    write(dest/'pwm-cards-HOLD.csv',rows)
    for name in CASES:
        group=[r for r in rows if r['medium']==name]
        print(name,len(group),sum(r['profile_ok']for r in group),
              min(r['shunt_spare_mA']for r in group),min(r['minimum_guard_mV']for r in group))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
