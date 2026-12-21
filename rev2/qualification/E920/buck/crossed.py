"""Retain independent sign, charge, phase, prebias, Cff and storage crosses."""
from itertools import product
from pathlib import Path
import sys
from inlet import write
from physical import case,solve


def tests():
    for f,err,name,(cp,r),phase,pre,ff in product(
             (360,460,700),(.010,-.010),('hot16','upperLowC16','crankLow'),
             ((15.4,.03201),(15.4,.065),(28,.098),(15.4,.098),(28,.04418)),
             (0.,.5),(0.,.30),(36.66,41.34)):
        fraction=1-pre/3.46
        q=case('matched' if cp>=28 and f>=450 else 'stress',name,3,'X',
               cp,r,pwm=f,phase=phase,duty=.55,currentError=err,powerModel=6,xv=4.65,
               gpsC=15.6,anaC=9.516,xu=31.2,gpsR=.1055,xe=.020,
               opts=dict(Cff_pF=ff,cap3_uF=173.206))
        q.update(card=34.632*fraction,edge=.8*fraction)
        yield q


def run(dest,folder):
    jobs=list(tests())
    rows=solve(folder,jobs)
    for q,r in zip(jobs,rows,strict=True):
        r.update(X_error_mA=r['currentError']*1000,lead_pF=q['changes']['Cff_pF'],
                 card_prebias_V=.30 if q['card']<34.632 else 0.)
    write(dest/'crossed-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
