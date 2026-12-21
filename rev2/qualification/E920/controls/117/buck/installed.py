"""Actual X/Y population and independent AC challenges to the U121 return ratio.

The existing loop grids retain the historical small lumped bank. This overlay
also includes R401/C401 and R906/analog bypasses, all fitted at +5V, and the
separate C175 charging path. Compare with physically removed branches and
the former R131/R136 minimum, then challenge it at additional interior points.
"""
from itertools import product
from pathlib import Path
import random
import sys
from inlet import write,require
from loop import measure,plant,contour


def cases():
    for small in (False,True):
        # Challenge both sides of the original extrema, all downstream
        # capacitor signs and parasitics independent of the controller.
        front=(41.34,13.2,28,.098,1.2) if small else (36.66,102.96,68.64,.04418,.8)
        for p,x,g,a,r,t,pr,er,pe,te,xe,ge in product((128.,288.),(6.65,31.2),
                 (3.5,9.,15.6),(2.135,9.516),(.03666,.04534),(.96,1.10),
                 (.001,.010),(.001,.005),(.5,2.),(.3,1.),(.010,.110),(.010,.1055)):
            # A disconnected Y is the adverse PM/GM case. Connect Y
            # independently below, including both signs of active load.
            ff,ct,cp,leg,gain=front
            yield ('low C' if small else 'high C'),ff,(ct,p,cp,x,376,8.127,r,.141,
                  7.7,16,.065,xe,.08,g,a,ge,t,pr,er,pe,te,.003,
                  .004 if small else 0.,0. if small else 80.,0. if small else 80.,
                  0. if small else 80.,0.,2.),leg,None,440000,20,gain,1.
    for tag,leg,x,g,a in (('former links',.03201,31.2,15.6,9.516),
                          ('present links',.04418,31.2,15.6,2.135),
                          ('39m link stress',.03666,31.2,15.6,2.135),
                          ('removed GPS and analog',.098,6.65,0,0),
                          ('aged ESR stress',.10418,6.65,0,0),
                          ('small P stress',.098,6.65,3.5,2.135)):
        low=leg>.05
        for f in (33.,36.66,39.,41.34,47.,58.28,60.14,62.,63.86,63.92,65.72,68.,72.08,95.):
            b=(13.2,288,15.4 if tag=='small P stress' else 28,x,376,8.127) if low else (102.96,288,68.64,x,564,36.2232)
            yield tag,f,b+(.03666,.141,34.32,16,.065,.010,.08,g,a,.010,.96,.001,.001,
                  .5 if low else 2.,.3 if low else 1.,.003,.004 if low else 0.,0.,0.,0.,0.,2.),leg,None,440000,20,1.2 if low else .8,1.
    # A fixed local seed makes each selected interior point reproducible.
    rng=random.Random(920)
    q=rng.choice
    for _ in range(4096):
        b=(q((13.2,16.5,39.6,97.02,102.96)),q((128,160,200,240,288)),
           q((28,35,44,68.64)),q((6.65,10,16.44,24,31.2)),q((376,470,564)),
           q((8.127,23.22,36.2232)),q((.03666,.041,.04534)),q((.141,.206,.230,.259)),
           q((7.7,22,34.32)),q((2,8,16)),q((.035,.04,.065)),q((.010,.035,.110)),
           q((.001,.04,.08)),q((3.5,10,15.6)),q((2.135,6.1,9.516)),q((.010,.05,.1055)),
           q((.96,1.1)),q((.001,.0025,.005,.01)),q((.001,.002,.005)),
           q((.5,.7,2.)),q((.3,.4,1.)),q((.001,.003,.01)),
           q((0.,.004)),q((0.,10.,80.)),q((0.,10.,80.)),q((0.,10.,80.)),q((0.,10.,80.)),q((.5,2.,5.)))
        yield 'interior',q((36.66,39.,41.34)),b,q((.04418,.07382,.098)),q((None,-.15,0.,.15)),q(
            (440000,460000,500000,525000,560000)),q((20,20.5,21)),q((.8,1.,1.2)),q((.5,.75,1.))


def passes(r):
    return (int(r['closed_RHP'])==int(r['RHP_at_plus6dB'])==0 and int(r['crossings'])==1
            and r['PM_deg'] not in ('',None) and float(r['PM_deg'])>=45
            and (r['clockwise_dB'] in ('',None) or float(r['clockwise_dB'])>=6)
            and float(r['fc_over_fsw'])<=.10)


def run(dest):
    extra='rtx rxy C175_uF nH175 ohm175 X_ESR C162_ESR GPS_uF analog_uF GPS_R analog_R P_ESR TDK_ESR P_nH TDK_nH Y_ESR extra_leg X_nH GPS_nH analog_nH Y_nH polymer_nH'.split()
    groups={}
    for i,(tag,*args) in enumerate(cases()):
        if i%1024==0:
            print(i,tag,flush=True)
        r=measure(*args)
        r['RHP_at_plus6dB']=contour(plant(*args),args[4],scale=10**(6/20))[1]
        groups.setdefault(tag,[]).append(dict(index=i,**dict(zip(extra,args[1][6:],strict=True)),**r,within=passes(r)))
    rows=[]
    for tag,caseset in groups.items():
        desc=dict(study=tag,count=len(caseset),misses=sum(not r['within'] for r in caseset),
                  absent_GM=sum(r['clockwise_dB'] is None for r in caseset),
                  uncontrolled_count=sum(r['closed_RHP']>0 for r in caseset),
                  unstable_at_plus6dB=sum(r['RHP_at_plus6dB']>0 for r in caseset))
        if len(caseset)<=14:
            rows.extend(dict(**desc,extreme='all',**r) for r in caseset)
            continue
        for key,op in (('PM_deg',min),('clockwise_dB',min),('fc_over_fsw',max),('min_distance',min)):
            subset=[r for r in caseset if r[key] is not None]
            if subset:
                rows.append(dict(**desc,extreme=key,**op(subset,key=lambda r:r[key])))
        rows.extend(dict(**desc,extreme='miss',**r) for r in caseset if not r['within'])
    write(dest/'installed-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]))
