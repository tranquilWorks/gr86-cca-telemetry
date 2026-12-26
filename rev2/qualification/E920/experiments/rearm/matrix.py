"""Fit-only PG interruptions and prospective U405 limits. No hardware edits."""
from pathlib import Path
from dataclasses import replace
from itertools import product
import os,sys,csv
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rebound'))
import simulate as sim
import assess
from inlet import require,write

def selections():
    with (HERE.parent/'reservoir/sense-HOLD.csv').open() as f:
        src=[r for r in csv.DictReader(f) if r['V']=='5.1']
    def minimum(key):
        return min(float(r[key]) for r in src)
    fitted=7.70
    for tag,old,new,x,esr,logic,triangle,leak in (
        ('corner',fitted,minimum('at10_age15_uF'),6.65,.04,.003,.38,.0047),
        ('life',minimum('prior_age15_uF'),minimum('at10_age15_uF'),6.65,.08,.003,.38,.0047),
        ('loss',minimum('prior_age30_uF'),minimum('at10_age30_uF'),6.65,.08,.003,.38,.0047),
        ('plus',fitted,minimum('at10_age15_uF'),6.65,.04,.0043,.49,.0047),
        ('hot',minimum('prior_age15_uF'),minimum('at10_age15_uF'),10.35,.08,.003,.38,.0094),
        ('aged',minimum('prior_age15_uF'),minimum('at10_age15_uF'),10.35,.20,.003,.38,.0047)):
        for bits,r in product((0,7),(3.,3.30,3.70)):
            a,b,c=(new if bits&(1<<k) else old for k in range(3))
            s=sim.Sweep(name=tag+'_'+str(bits)+'_'+str(round(100*r)),
                width=80,foil='hot',step_ns=15.,style='guard',logic=logic,triangle=triangle,
                duration=sim.FAST,rms=True,duty=.742,amplitude=.021682,esrY=esr,R415=r,
                C408=a,C411=b,c175=old,ycer=c+.077,xcap=x,bulkY=210.56,leakage=leak)
            yield s

def trials(s):
    rows=[]
    def add(age,delay,gap,lag,cap,kind,mode='integral',peak=.500,tail=86.,attempt=0):
        pre=3.42
        hold=25.
        gap+=delay
        excess=peak-s.quiescent
        q=min(27.72,cap*(3.78-pre+.4*3.83/163.8)+(pre/163.8+.000010)*(lag+gap))
        if mode=='empty':q=min(27.72,cap*3.78)
        if mode=='full':q=27.72
        duration=max(hold,gap+lag+q/excess)+tail
        rows.append((attempt,age,hold,gap,lag,q,excess,duration,cap,pre,kind))
    for ph in range(8):
        age=16100.+ph/s.primary+(ph%4)*.08
        for lag,cap in product((0.,4.,8.,10.,12.,13.,14.,15.,16.,18.,20.,25.),(7.332,5.148,3.432)):
            add(age,0.,.4,lag,cap,'normal')
        for delay in (25.,65.,150.):
            for cap in (7.332,5.148):
                add(age,delay,.4,0.,cap,'delayed')
                add(age,delay,.4,0.,cap,'delay_empty','empty')
        for cap in (7.332,5.148):
            add(age,0.,.4,13.,cap,'early_empty','empty')
    if s.name in ('corner_0_300','corner_7_300','plus_0_300','plus_7_300','life_0_370','life_7_370'):
        for cap in (7.332,5.148):
            for delay,lag in ((25.,0.),(70.,300.),(100.,550.),(1000.,0.)):
                add(16100.,delay,.4,lag,cap,'suffix','empty',tail=2010.)
    for i,row in enumerate(sorted(rows)):yield i,*row

sim.trials=assess.trials=trials

def execute(root,sl):
    for i,s in enumerate(selections()):
        if i%2==sl:sim.simulate(s,root/str(sl))

if __name__=='__main__':
    execute(Path(sys.argv[1]),int(sys.argv[2]))
