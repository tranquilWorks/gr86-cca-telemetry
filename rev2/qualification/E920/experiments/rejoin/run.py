"""Replay independent X monitoring and optional Y - X veto at U152."""
import os,sys
from dataclasses import dataclass,replace
from itertools import product
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'reverse'
sys.path.insert(0,str(PREV))
import monitor,variants,map_cases
from simulate_reverse import require,sha,read,write
from circuit import delay,sense,diff,resistor

@dataclass(frozen=True)
class Trial(monitor.Arm):
    model:str='E4080'
    od:float=.05
    adverseDelay:float=0.
    ct:str='early'
    xload:float=.0
    diff_mV:float=-1.
    cop_delay:float=2.
    noise:float=.005
    line:float=.020

    def node(self):
        x=self.sign
        e=sense(self.model,x,self.od,self.line,self.noise)
        high=self.ct in ('late','late_wet')
        short=self.ct=='residual'
        eg=self.model=='EG01'
        pair=self.diff_mV>=0.
        if eg: wait=(750.,3000.)[high]
        else: wait=delay(leak_nA=25. if self.ct in ('late_wet','early_wet') else 0.)[high]
        a,b=resistor(self.model,x)
        k,d=diff(-x,max(0.,self.diff_mV)/1e3,self.line)
        # The base network already charges X for the old divider.
        # Keep this debit and impose a separate conservative fixed load.
        return dict(trip_V=e['trip_V'],rise_V=e['rise_V'],
            tAssert_us=e['spec_delay_us']+self.adverseDelay,tReturn_us=0.1 if short else wait,
            net_nF=self.capacitor_nF*self.scale,R162=a,R163=b,
            Rgate=0.,Vgate=e['holdLow_V'],off_sourcing_uA=-x*.40,
            added_uA=self.xload+(200. if pair else 0.),OD_fitted=1,
            marker_V=self.warning_V,stop_load_us=self.shed_us,
            monitor_cap_uF=.156*(1+int(pair))+.00155,
            tFilt_us=e['tauSense_us'],yExtra_uA=125. if pair else 0.,
            rat=k,bias=d,assertMR_us=self.cop_delay,ODpF=self.capacitor_nF*self.scale*1000.)

def jobs():
    # Match the original pathological monitor case including lost CT,
    # 100 mA early draw, full reverse conductance and a 0.5 ms lockout.
    for ref in (72,35,83,1):
        for sign in (-1,1):
            p=Trial(label='fast' if sign<0 else 'slow',ref=ref,sign=sign,sel=3,tracking=1,
                lostBias=0,offDelay=50.,restart=500.,age=14000.,maxdrop=1.,
                capacitor_nF=.050,scale=1.,ct='early' if sign<0 else 'late',
                xload=150.,load_uA=0.,valid_us=30.,pickup=0.,bleed_V=.25)
            yield p
            yield replace(p,diff_mV=10.,label='hybrid')
        p=replace(p,sign=-1,ct='early_wet')
        yield replace(p,lostBias=1,label='lowSNS')
        yield replace(p,lostBias=1,label='losslate',adverseDelay=70.)
        if ref not in (72,35):continue
        yield replace(p,label='later',adverseDelay=70.,ct='late_wet')
        yield replace(p,label='all_load',xload=1050.,capacitor_nF=.010)
        yield replace(p,label='rapid',age=1200.,ct='residual')
        yield replace(p,label='urge',age=2500.,ct='residual',diff_mV=100.)
        yield replace(p,label='shed',warning_V=6.73210997951,shed_us=25.,adverseDelay=70.)
        yield replace(p,label='long',model='EG01',adverseDelay=50.,ct='late')
        yield replace(p,label='shift',model='E4080_wide',adverseDelay=70.,noise=.020,line=.040)
        yield replace(p,label='under',od=.10,adverseDelay=70.,ct='residual')
        yield replace(p,label='under10',od=.10,adverseDelay=70.,ct='residual',diff_mV=10.)
        yield replace(p,label='under100',od=.10,adverseDelay=70.,ct='residual',diff_mV=100.)
        yield replace(p,label='no_delay',od=0.,scale=.20,adverseDelay=-29.9)
        yield replace(p,label='early_return',adverseDelay=70.,age=1200.,extra=.05)

original=monitor.version

def version(p,s):
    src=original(p,s)
    def change(a,b,r):
        nonlocal src
        require(src.count(a)==1 and src.count(b)==1,'monitor source boundary')
        src=src[:src.index(a)]+r+src[src.index(b):]
    change('bool clamping=true;', 'double lowAge=0.', '''
    double tauSense,burdenY,kMR,vMR,waitMR,loadPF;
    if(!(extraGate>>tauSense>>burdenY>>kMR>>vMR>>waitMR>>loadPF))
        throw runtime_error("monitor timing");
    if(!attachedOD||rg!=0||fabs(c168*1e3-loadPF)>.001)
        throw runtime_error("OD or load mismatch");
    bool clamping=true;
    double xSeen=0.,mrAge=0.,porAge=0.,mrCount=0.,firstMR=-1.;
    ''')
    change('lowAge=w.X<trip?', 'if(vMarker>0.', '''
        // Lump offsets into the X threshold. Relax each sense-filter step
        // exactly with X frozen. Timers begin only on qualified samples.
        xSeen+=(w.X-xSeen)*(-expm1(-T/tauSense));
        porAge=w.X>=1.7?porAge+T:0.;
        const bool diffTrip=burdenY>0. && w.Y-w.X>=kMR*w.X+vMR && porAge>=30.;
        mrAge=diffTrip?mrAge+T:0.;
        if(mrAge>=waitMR&&mrAge-T<waitMR&&recovering){
            mrCount++;if(firstMR<0.)firstMR=t;
        }
        lowAge=xSeen<trip?lowAge+T:0.;
        highAge=xSeen>=safeUp&&porAge>=300.&&mrAge<waitMR?highAge+T:0.;
        if(!clamping&&(lowAge>=tAssert||mrAge>=waitMR||porAge==0.)){
            clamping=true;
            if(recovering&&lastFall<0.)lastFall=t;
        }
        if(clamping&&highAge>=guardUp){
            clamping=false;
            if(recovering&&lastFall>=0.&&lastRise<0.)lastRise=t;
        }
        const double openG=1./ra+1./rb;
        const double openEq=(w.X/ra+inj*1.e-6)/openG;
        isoin=openEq+(isoin-openEq)*exp(-openG*T*1000./c168);
        // Collapse complete after the assigned loaded delay, retaining
        // the direct clamp at its adverse VOL. Report steady sink only.
        if(clamping && w.X>=1.7){
            isoin=min(isoin,vlow);
            peakOD=max(peakOD,(w.X-isoin)/ra-isoin/rb+inj*1.e-6);
        }
        const double extraDraw=allowance*1.e-6*norm(w.X/1.5);
        peakBias=max(peakBias,extraDraw);
        ''')
    def swap(a,b):
        nonlocal src
        require(src.count(a)==1,a)
        src=src.replace(a,b)
    swap('iy+=extra;ix+=extraDraw;', 'iy+=extra+burdenY*1.e-6*norm(w.Y/5.1);ix+=extraDraw;')
    swap('hold_end_us\\n"', 'hold_end_us,MR_assertions,firstMR_us\\n"')
    swap("<<tCard<<'\\n';","<<tCard<<','<<mrCount<<','<<firstMR<<'\\n';")
    return src

def stage(folder,i,test,execute=True):
    try:
        monitor.version=version
        return monitor.stage(folder,i,test,execute)
    finally:
        monitor.version=original

def worker(task):
    h,k,n=task
    for i,p in enumerate(jobs()):
        if i%n==k:stage(h/str(k),i,p)

if __name__=='__main__':
    worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

