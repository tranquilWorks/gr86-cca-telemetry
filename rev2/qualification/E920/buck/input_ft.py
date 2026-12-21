"""Issued KEMET 4.7 nF pair. Retain the full ±6% legacy pulse studies."""
from itertools import product
from pathlib import Path
import sys
import input_launch
import input_socket
from inlet import require,write

# A 1 ms post-charge stability delay counts against both host timing and dwell.
# It supplies no current relief during the explicitly simulated charge.
TESTS={
    'ft1V8':(9212.,.5,3.6,1.2,1.,630000.,1,0.),
    'ft3V6':(9212.,.5,3.8,1.6,1.,630000.,1,0.),
    'ftSlow':(9588.,2.,3.8,1.6,1.,630000.,1,0.),
    'ftTail':(9588.,2.,3.8,1.6,1.,630000.,1,1.),
    'ftRetry':(9212.,.5,3.6,1.2,1.,630000.,3,0.),
    'ftPeak':(9212.,.5,3.6,1.2,3.,630000.,1,0.),
}


def testcases(label):
    for name,secondary,primary in product(TESTS,(570.,1090.),(.44,.56)):
        p=0. if primary==.56 else .5
        case=name,True,p,16.,secondary,'resonant',3.,25.,'none'
        yield case,'hot',207.682,0,primary,None,None,0.


def run(dest,scratch):
    rows=[]
    original=input_launch.PROFILES
    try:
        input_launch.PROFILES=dict(original,**TESTS)
        for label in ('hot','cold'):
            rows+=input_socket.solve(dest,scratch/label,label,testcases,False)
    finally:
        input_launch.PROFILES=original
    require(len(rows)==48,'CT coverage')
    write(dest/'pwm-ft-HOLD.csv',rows)
    for name in TESTS:
        q=[r for r in rows if r['profile']==name]
        print(name,len(q),min(float(r['shunt_spare_mA'])for r in q),
              max(r['host_ms']for r in q),max(r['t90_ms']for r in q))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
