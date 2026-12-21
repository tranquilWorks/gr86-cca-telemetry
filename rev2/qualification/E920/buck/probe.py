"""Directed and independent physical-current tests of the installed 5 V circuit."""
from itertools import product
from pathlib import Path
import random
import sys
from inlet import write
from physical import case,solve


def trial(tag,*,sid='hot16',line=16.,sgn=-1,ref=.987,fs=.44,coil=14.08,ss=13444.,gain=.8,
          pair=13.2,poly=128.,arm=.098,local=28.,x=31.2,y=376.,z=8.127,
          xf=.010,gf=.010,leg=.03666,xy=.141,storage=7.7,remote=16.,damp=.065,pe=.010,
          gps=15.6,analog=9.516,ratio=1.10,ye=.040,by=.003,ff=36.66,charge=173.206,
          n=1,mode='X',clock=460.,duty=.55,phase=.5,eff=.80,sense=1.,off=.010,
          dt=100,wire=1.,preload=0.,power=6,ct=9400,tol=6):
    opts=dict(local_V=line,divider_extreme=sgn,reference_V=ref,fs_MHz=fs,L_uH=coil,SS_us=ss,
              loop_factor=gain,TDK_uF=pair,poly_uF=poly,Cff_pF=ff,cap3_uF=charge,route_scale=wire)
    job=case(tag,sid,n,mode,local,arm,ns=dt,pwm=clock,phase=phase,duty=duty,
             opts=opts,powerModel=power,xv=4.65,rtx=leg,rxy=xy,xu=x,yu=y,yy=z,xe=xf,
             ye=ye,by=by,pe=pe,cap175=storage,nH175=remote,ohm175=damp,gpsC=gps,anaC=analog,
             gpsR=gf,anaR=ratio,eff=eff,sensorFactor=sense,currentError=off)
    factor=1-preload/3.46
    job.update(ct=ct,tol=tol,card=34.632*factor,edge=.8*factor)
    return job


def cases():
    # Reapply the exact independent line, phase, bypass, resistance and
    # integration studies after the correction. Low clock is a control.
    for vin,x,local,dt,f in product((15.713,16.),(6.65,16.44),(28.,35.),(10,5),(360.,460.)):
        yield trial('replay' if f==460 else 'old clock',line=vin,x=x,local=local,dt=dt,clock=f,n=3)
    # Bracket both AC extrema with actual downstream storage and media.
    for sign,leg,xy,pair,p,x,poly,n in product((-1,1),(.03666,.04534),(.141,.230),
              (13.2,102.96),(28.,68.64),(6.65,31.2),(128.,288.),(1,2,3)):
        yield trial('corners',sgn=sign,ref=.987 if sign<0 else 1.017,leg=leg,xy=xy,
                pair=pair,local=p,x=x,poly=poly,n=n)
    rng=random.Random(920121)
    q=rng.choice
    for _ in range(384):
        # No equality constraints between input, clock, FB, charge, media,
        # loop gain, capacitor ages, winding, conversion, temperature or duty.
        yield trial('independent',line=q((8.,10.,12.,14.,15.713,16.)),sgn=q((-1,1)),
              ref=q((.987,1.006,1.017)),fs=q((.44,.50,.56)),coil=q((14.08,17.6,22.,26.4)),
              ss=q((9000.,11000.,13444.)),gain=q((.8,1.,1.2)),
              pair=q((13.2,16.5,39.6,97.02,102.96)),poly=q((128.,160.,200.,240.,288.)),
              arm=q((.04418,.071,.098)),local=q((28.,35.,44.,68.64)),x=q((6.65,16.44,31.2)),
              y=q((376.,470.,564.)),z=q((8.127,23.22,36.2232)),xf=q((.010,.035,.110)),
              gf=q((.010,.05,.1055)),leg=q((.03666,.041,.04534)),xy=q((.141,.206,.230)),
              storage=q((7.7,22.,34.32)),remote=q((2.,8.,16.)),damp=q((.035,.04,.065)),
              pe=q((.001,.005,.010)),gps=q((3.5,10.,15.6)),analog=q((2.135,6.1,9.516)),
              ratio=q((.96,1.10)),ye=q((.001,.040,.080)),by=q((.001,.003,.010)),
              ff=q((36.66,39.,41.34)),charge=q((162.58,172.32,173.206)),n=q((1,2,3)),
              mode=q('XHDN'),clock=q((460.,500.,560.,580.,600.,640.,700.)),duty=q((.55,.70,.85)),
              phase=q((0.,.25,.5,.75)),eff=q((.8,.85,.90)),sense=q((0.,.5,1.)),off=q((-.010,.010)),
              wire=q((.65,1.,1.5)),preload=q((0.,.30)))
    for vin,f,sgn,edge in product((8.,16.),(450.,575.55,700.),(-1,1),(1,3)):
        yield trial('clocks',line=vin,clock=f,sgn=sgn,n=edge)
    for e,m,l in product((.70,.75,.80,.85,.90),(1,4,6),(.03666,.04534)):
        yield trial('efficiency',eff=e,power=m,leg=l)
    for via,ff,pf in product((1.,1.5),(36.66,41.34),(.001,.010)):
        yield trial('route',wire=via,ff=ff,pe=pf,dt=25,n=3)


def run(dest,folder):
    jobs=list(cases())
    rows=solve(folder,jobs)
    write(dest/'shunt-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
