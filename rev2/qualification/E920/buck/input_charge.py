"""Capacity and minimum output slope when extending the U151 local bank."""
from itertools import product
from pathlib import Path
import sys

import recorder
import physical
import input_sync as sync
from input_watch import alarm,LEGS
from input_coupled import kernel,read_stats
from input_network import ports
from input_launch import overlay
from inlet import require,write


def instrument(p,base):
    s=sync.prelock(overlay(p,base))
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,a)
        s=s.replace(a,b)
    edit('1/18000.+.001/h','1/18700.+.001/h')
    edit('static double earlyK','static double rampTest;\nstatic double earlyK')
    edit('>>widthK>>startupWave','>>widthK>>startupWave>>rampTest')
    edit('double ramp3=c.late?2200.:1000.;','double ramp3=rampTest;')
    return s


def trials(pilot=False):
    for line,f,phase in product((16.,)if pilot else (8.,16.),(490.,775.),(.5,)if pilot else (0.,.5)):
        for ramp in ((1000.,1500.,3000.,5000.) if pilot else (1000.,1100.,1200.,1250.,1300.,
                 1350.,1400.,1500.,1800.,2200.,3000.,5000.)):
            for c in (173.362,198.136,206.362,224.842,249.616):
                if not pilot and c in (173.362,198.136,206.362) and ramp not in (1000.,1250.,1500.,3000.):continue
                yield (line,f,sync.LOCK,phase,'series',0,11000.,11000.,1,25.,0),c,ramp


def simulate(dest,scratch,pilot):
    p=ports(dest,'hot')
    base=recorder.harness
    jobs=[]
    out=[]
    with alarm(LEGS):
        kernel.cache_clear()
        for i,(test,c,ramp)in enumerate(trials(pilot)):
            d=scratch/str(i)
            q,r=sync.build_case(p,d,test)
            q['changes']['cap3_uF']=c
            with (d/'pre').open('a')as f:f.write(' '+str(ramp))
            jobs.append(q)
            out.append(dict(ramp_us=ramp,C3_high_uF=c,R125_ohm=18700,R812_ohm=LEGS[0][0],**r))
        kernel.cache_clear()
    try:
        recorder.harness=lambda:instrument(p,base)
        results=physical.solve(scratch,jobs)
    finally:
        recorder.harness=base
    for i,(meta,row)in enumerate(zip(out,results,strict=True)):
        d=scratch/str(i)
        trace=recorder.table('runs',d)[0]
        meta.update({k:trace[k]for k in ('vclock','clockMax','beforeShunt','beforePeak','chargingShunt',
                                         'chargingFloor','idleShunt','idleFloor','oilWait_us','oilPeak_A')})
        meta.update(read_stats(d))
        meta.update(row)
    write(dest/'watch-charge-HOLD.csv',out)
    for ramp in sorted({r['ramp_us']for r in out}):
        for cap in sorted({r['C3_high_uF']for r in out if r['ramp_us']==ramp}):
            q=[r for r in out if r['ramp_us']==ramp and r['C3_high_uF']==cap]
            print('charge',ramp,cap,len(q),sum(not a['conditional_screen']for a in q),
                  min(r['shunt_spare_mA']for r in q),min(float(r['minimum_guard_mV'])for r in q))


if __name__=='__main__':simulate(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
