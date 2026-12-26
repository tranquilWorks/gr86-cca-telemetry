"""Separate RESET and EN. Exercise current, delay and residual controls."""
from dataclasses import dataclass,replace
from pathlib import Path
import sys
import run,monitor
from circuit import delay
from simulate_reverse import require

@dataclass(frozen=True)
class Split(run.Trial):
    spareground:float=.020
    def node(self):
        n=super().node()
        p=self.sign
        pull=4530.*(1.+p*.0125)
        a=53600.*(1.+p*.0125)
        b=19600.*(1.-p*.0125)
        # R162 reports the complete open path. Rgate reports the
        # resistor from the open drain to EN. Nominal X to RESET 4k53.
        n.update(R162=a+pull,R163=b,Rgate=a,Vgate=.25+self.spareground,
                 off_sourcing_uA=-p*.4)
        return n

def jobs():
    for sign in (-1,1):
        p=Split(model='E4080_120',label='split',ref=72,sign=sign,sel=3,tracking=1,offDelay=50.,restart=500.,age=14000.,
          maxdrop=1.,capacitor_nF=.050,scale=1.,ct='early_wet' if sign<0 else 'late_wet',
          xload=1850.,load_uA=0.,valid_us=30.,pickup=0.,bleed_V=.25)
        yield p
        yield replace(p,model='E4080',label='150ohm')
        yield replace(p,model='E4080_120W',label='wide',adverseDelay=70.)
        yield replace(p,label='late',adverseDelay=70.)
        yield replace(p,label='brief',adverseDelay=70.,ct='residual',age=1200.)
        yield replace(p,label='lost',adverseDelay=70.,lostBias=1)
        if sign<0:
            yield replace(p,label='eligible',xload=0.)
            yield replace(p,label='highY',ref=35,lostBias=1)
            yield replace(p,label='muted',warning_V=6.73210997951,shed_us=25.,adverseDelay=70.)
            yield replace(p,label='hard',od=.10,adverseDelay=70.,ct='residual')
            yield replace(p,label='veto10',od=.10,adverseDelay=70.,ct='residual',diff_mV=10.)
            yield replace(p,label='veto100',od=.10,adverseDelay=70.,ct='residual',diff_mV=100.)

def version(p,s):
    src=run.version(p,s)
    a='const double openG=1./ra+1./rb;'
    b='const double extraDraw=allowance'
    require(src.count(a)==1 and src.count(b)==1 and src.count('rg!=0')==1,'split boundaries')
    src=src.replace('rg!=0','!(rg>0.&&rg<ra)')
    def sub(x,y):
        nonlocal src
        require(src.count(x)==1,'POR markers')
        src=src.replace(x,y)
    sub('double xSeen=0.', 'double coldPOR=-1.,warmPOR=-1.,latestGap=-1.,ascending=1.;double xSeen=0.')
    sub('const bool diffTrip=', '''
        if(w.X<1.70)ascending=1.;
        if(ascending>0. && bias>=2.50 && w.X>=1.7){
            if(!recovering&&coldPOR<0.)coldPOR=porAge-T;
            if(recovering&&warmPOR<0.)warmPOR=porAge-T;
            ascending=0.;
        }
        if(porAge>=T&&porAge<2.*T&&recovering&&lastFall>0.)latestGap=t-lastFall;
        const bool diffTrip=''')
    sub('firstMR_us\\n"', 'firstMR_us,cold_BIAS_us,warm_BIAS_us,lastGap_us\\n"')
    sub("<<firstMR<<'\\n';", "<<firstMR<<','<<coldPOR<<','<<warmPOR<<','<<latestGap<<'\\n';")
    return src[:src.index(a)]+'''
        const bool resetOn=clamping&&w.X>=1.7;
        const double supplyR=resetOn?rg:ra;
        const double openG=1./supplyR+1./rb;
        const double openEq=((resetOn?vlow:w.X)/supplyR+inj*1.e-6)/openG;
        const double after=openEq+(isoin-openEq)*exp(-openG*T*1000./c168);
        if(resetOn){
            // VOL assumed at max. If the clamp solution would source current,
            // release it for this step. Peak sink excludes capacitive edge.
            const double external=(w.X-vlow)/(ra-rg)+(after-vlow)/rg;
            peakOD=max(peakOD,external);
            if(external<0.){
                const double g=1./ra+1./rb,eq=(w.X/ra+inj*1.e-6)/g;
                isoin=eq+(isoin-eq)*exp(-g*T*1000./c168);
            } else isoin=after;
        } else isoin=after;
        '''+src[src.index(b):]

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

