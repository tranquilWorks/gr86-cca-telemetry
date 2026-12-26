"""Shorter programmable hold and lower passive EN for the POR challenge."""
from dataclasses import dataclass,replace
from pathlib import Path
import sys
import split,run,monitor
from circuit import delay
from simulate_reverse import require

@dataclass(frozen=True)
class Revised(split.Split):
    leg_ohm:float=16000.
    def node(self):
        v=super().node()
        late=self.ct=='late_wet'
        v['R163']=self.leg_ohm*(1.-self.sign*.005)
        if self.ct!='residual':v['tReturn_us']=delay(.270,leak_nA=25.)[late]
        return v

def jobs():
    for sign in (-1,1):
        p=Revised(model='E4080_120',label='tight',ref=72,sign=sign,sel=3,tracking=1,
           offDelay=50.,restart=500.,age=14000.,maxdrop=1.,capacitor_nF=.050,scale=1.,
           ct='early_wet' if sign<0 else 'late_wet',xload=1850.,load_uA=0.,valid_us=30.,
           pickup=0.,bleed_V=.25)
        yield p
        yield replace(p,label='tightWide',model='E4080_120W',adverseDelay=70.)
        yield replace(p,label='lower12',leg_ohm=12700.,adverseDelay=70.)
        if sign<0:
            yield replace(p,label='residual',offDelay=50.,age=1200.,adverseDelay=70.,ct='residual')
            yield replace(p,label='open',od=.10,adverseDelay=70.,ct='residual')
            yield replace(p,label='MR10',od=.10,adverseDelay=70.,ct='residual',diff_mV=10.)
            yield replace(p,label='MR100',od=.10,adverseDelay=70.,ct='residual',diff_mV=100.)
            yield replace(p,label='reverse',ref=35,lostBias=1,adverseDelay=70.)

def version(p,s):
    src=split.version(p,s)
    def change(a,b):
        nonlocal src
        require(src.count(a)==1,'rise guards')
        src=src.replace(a,b)
    change('double coldPOR=-1.','double windowAge=0.,gapOn=-1.,gapOff=-1.,gapOld=-1.;double coldPOR=-1.')
    change('if(w.X<1.70)ascending=1.;','''
        // Include 20mV adverse VDD bias independently of previously
        // signed EN receiver and pull-up ground shifts. Sense the first
        // crossing since each rise. Keep the shortest dwell over both.
        if(w.X<1.72)windowAge=0.;
        else {
            auto record=[&](double start,double& gap){
                if(w.X>=start && (gap<0.||gap>windowAge))gap=windowAge;
            };
            record(2.83,gapOn);
            record(2.42,gapOff);
            record(3.41,gapOld);
            windowAge+=T;
        }
        if(w.X<1.70)ascending=1.;''')
    change('lastGap_us\\n"', 'lastGap_us,min_X2V83_us,min_X2V42_us,min_X3V41_us\\n"')
    change("<<latestGap<<'\\n';","<<latestGap<<','<<gapOn<<','<<gapOff<<','<<gapOld<<'\\n';")
    return src

def stage(folder,i,test,execute=True):
    try:
        monitor.version=version
        return monitor.stage(folder,i,test,execute)
    finally:
        monitor.version=run.original

def worker(task):
    h,k,n=task
    for i,p in enumerate(jobs()):
        if i%n==k:stage(h/str(k),i,p)
if __name__=='__main__':
    worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

