"""Unissued X monitor at R162.1, active-low open drain to R162.2 via 499 ohm."""
from dataclasses import dataclass,replace
from itertools import product
from pathlib import Path
import os,sys
import variants
from simulate_reverse import require,sha,read,write

@dataclass(frozen=True)
class Arm(variants.Probe):
    label:str='reset'
    # Additional voltage guard, downward detection latency and recovery delay.
    fraction:float=1.
    pickup:float=50.
    valid_us:float=30.
    load_uA:float=10.
    grade:float=1.
    bleed_V:float=.200
    bottom:int=1000
    installed:int=1
    warning_V:float=0.
    shed_us:float=0.

    def node(self):
        x=self.sign
        return dict(trip_V=4.2*(1.+.015*x)*self.fraction+.020*x,
                    rise_V=4.2*(1.+.015*x)+.200+.025*x+.020*x,
                    tAssert_us=self.valid_us,tReturn_us=self.pickup,net_nF=self.capacitor_nF*self.scale+.020,
                    R162=4990.*(1.+.0065*x),R163=self.bottom*(1.-(.0065 if self.bottom==1000 else .0125)*x),
                    Rgate=499.*(1.+.035*self.grade),Vgate=self.bleed_V+.020,
                    off_sourcing_uA=-x*(.190 if self.installed else .100),
                    added_uA=self.load_uA,OD_fitted=self.installed,marker_V=self.warning_V,
                    stop_load_us=self.shed_us,monitor_cap_uF=(.035 if self.grade<0 else .156)*self.installed)
    def choice(self):
        data=self.node()
        return replace(super().choice(),name='reset',scale=1.+data['R162']/data['R163'],
                en_nF=data['net_nF']*data['R163']/1000.)

def jobs():
    # Include the previous C168 and a conditional 4.7 nF or 220 nF.
    for ref,cap,pol in product((72,83,1,35),(4.7,220,2200),(-1,1)):
        yield Arm(ref=ref,sign=pol,sel=3,capacitor_nF=cap,scale=1.02 if cap==4.7 else 1.56)
    # The 10% underdrive is an adverse trigger assumption, not a promised
    # propagation delay at a slow edge or with the proposed load network.
    for ref,cap in product((72,83,35),(4.7,220)):
        p=Arm(ref=ref,sign=-1,sel=3,capacitor_nF=cap,scale=1.02 if cap==4.7 else 1.56)
        yield replace(p,label='underdrive',fraction=.90,tracking=1)
        yield replace(p,label='slow',valid_us=100.,pickup=350.,fraction=.90,tracking=1,extra=.050)
        yield replace(p,label='highblank',lostBias=1,tracking=1,offDelay=50.,restart=500.)
        yield replace(p,label='minimal',scale=.98 if cap==4.7 else .20,grade=-1.,bleed_V=0.)
    for ref,age,pol in product((72,35),(1200.,2500.),(-1,1)):
        p=Arm(label='bounce',ref=ref,sign=pol,sel=3,capacitor_nF=4.7,scale=1.02,
              tracking=1,offDelay=50.,restart=500.,age=age,maxdrop=1.)
        yield p
        yield replace(p,label='bounce200',capacitor_nF=220,scale=1.56)
    for ref in (72,35):
        for cap in (4.7,220):
            yield Arm(
                  label='coincident',ref=ref,sign=-1,sel=3,capacitor_nF=cap,
                  scale=1.02 if cap==4.7 else 1.56,extra=.200,tracking=1,load_uA=300.,lostBias=1)
    for ref in (72,35):
        for cap in (4.7,220):
            yield Arm(label='disarmed',ref=ref,sign=-1,sel=1,capacitor_nF=cap,
                  scale=1.02 if cap==4.7 else 1.56,extra=.200,tracking=1,load_uA=300.,lostBias=1)

    # Changing R163 alone in addition to the clamp provides DC room for
    # the 20 mV receiver displacement. Challenge both total pickup limits.
    for ref,cap,pol in product((72,83),(4.7,220),(-1,1)):
        yield Arm(label='lower',ref=ref,sign=pol,sel=3,capacitor_nF=cap,bottom=1050,
                  scale=1.02 if cap==4.7 else 1.56)
    for cap,age in product((4.7,220),(1200.,14000.)):
        yield Arm(label='lower_late',ref=72,sign=-1,sel=3,capacitor_nF=cap,bottom=1050,
                  scale=1.02 if cap==4.7 else 1.56,fraction=.90,valid_us=100.,tracking=1,
                  offDelay=50.,age=age,maxdrop=1.,restart=500.)
    # Compare the earlier rising interlock and 25 us card current tail
    # with the full retained loads. Keep the host and oil regulator active.
    for fitted,ref,lost in product((0,1),(72,1,35),(0,1)):
        p=Arm(label='raw',ref=ref,sign=-1,sel=2,installed=fitted,bottom=(1050 if fitted else 1000),
              capacitor_nF=(4.7 if fitted else 2200),scale=(1.02 if fitted else 1.56),
              load_uA=10.*fitted,lostBias=lost)
        yield p
        yield replace(p,label='stop',warning_V=6.78010997951-.048,shed_us=25.)
        yield replace(p,label='low3',warning_V=6.520934657162-.048,shed_us=25.)
ordinary=variants.version

def version(p,s):
    src=ordinary(p,s)
    def add(k,v):
        nonlocal src
        require(src.count(k)==1,'OD location '+k)
        src=src.replace(k,v)
    add('double ycurrent=0,err=0;', 'double ycurrent=0,err=0,creset=0.,vreset=0.;')
    add('x.b-=ix;', 'x.b-=ix; if(creset>0.)x.cap(vreset,creset,.010,h);')
    add('physical128=(T-X)/rTX;', 'physical128=(T-X)/rTX;const double resetTap=X;')
    add('advance(vp,P,c1401,rP);', 'if(creset>0.){advance(vreset,resetTap,creset,.010);} advance(vp,P,c1401,rP);')
    add('+w.vAna*w.cAna;', '+w.vAna*w.cAna+w.vreset*w.creset;')
    add('double peakReverse=0.', '''ifstream extraGate(branch.directory+"/variations");
    double discard[4];for(double& value:discard)extraGate>>value;
    double trip,safeUp,tAssert,guardUp,c168,ra,rb,rg,vlow,inj,allowance,attachedOD,vMarker,stopLag;
    double forecast=-1.,markCut=-1.,tDrop=-1.,tCard=-1.;bool cutCard=false;
    if(!(extraGate>>trip>>safeUp>>tAssert>>guardUp>>c168>>ra>>rb>>rg>>vlow>>inj>>allowance>>attachedOD>>vMarker>>stopLag>>w.creset))
        throw runtime_error("bad OD data");
    bool clamping=true;
    double lowAge=0.,highAge=0.,peakOD=0.,peakBias=0.,lastFall=-1.,lastRise=-1.;
    double peakReverse=0.''')
    add('isoin+=T/dt168*(targetIso-isoin);','''
        (void)targetIso; (void)dt168;
        lowAge=w.X<trip?lowAge+T:0.;
        highAge=w.X>=safeUp?highAge+T:0.;
        if(!clamping&&lowAge>=tAssert){
            clamping=true;
            if(recovering&&lastFall<0.)lastFall=t;
        }
        if(clamping&&highAge>=guardUp){
            clamping=false;
            if(recovering&&lastFall>=0.&&lastRise<0.)lastRise=t;
        }
        // Exact RC update for frozen X. An open drain can only sink.
        const double openG=1./ra+1./rb;
        const double openEq=(w.X/ra+inj*1.e-6)/openG;
        const double heldG=openG+1./rg;
        const double heldEq=(w.X/ra+inj*1.e-6+vlow/rg)/heldG;
        const double cStep=T*1000./c168;
        auto gateStep=[&](double &u,double eq,double g,double dt){
            u=eq+(u-eq)*exp(-g*dt);
        };
        if(!attachedOD||!clamping||w.X<1.5)gateStep(isoin,openEq,openG,cStep);
        else {
            peakOD=max(peakOD,(isoin-vlow)/rg);
            const bool held=isoin>vlow;
            const auto g=held?heldG:openG;
            const auto eq=held?heldEq:openEq;
            const double prior=isoin;
            gateStep(isoin,eq,g,cStep);
            if((held&&isoin<vlow)||(!held&&isoin>vlow)){
                const double hit=log((prior-eq)/(vlow-eq))/g;
                isoin=vlow;
                if(held)gateStep(isoin,openEq,openG,cStep-hit);
                else gateStep(isoin,heldEq,heldG,cStep-hit);
            }
            peakOD=max(peakOD,(isoin-vlow)/rg);
        }
        double extraDraw=max(0.,(w.X-isoin)/ra-w.X/5990.)+allowance*1.e-6*norm(w.X/1.5);
        if(!attachedOD)extraDraw=0.;
        peakBias=max(peakBias,extraDraw);
        if(vMarker>0. && recovering){
            if(v<vMarker&&forecast<0.)forecast=t;
            if(forecast>=0.&&markCut<0.&&t>=forecast+2.2)markCut=t;
            if(markCut>=0.&&t>=markCut+stopLag&&!cutCard){
                cutCard=true;
                tCard=t;
            }
        }''')
    add('iy+=extra;','iy+=extra;ix+=extraDraw;')
    add('bool nextCore=run &&', '''bool alerts=(markCut>=0.&&v<7.973);
        if(alerts&&tDrop<0.)tDrop=t;
        bool nextCore=!alerts&&run &&''')
    add('double digitalLoad=iy+dc*(digital+(c.pwm&&dc?c.rpulse(t+subtime,h):0));','''double take=(cutCard&&!reset&&run)?.180:0.;
                double digitalLoad=iy+dc*(digital-take*3.46/(c.eff*max(3.50,min(4.55,w.Y-.030)))+
                      (c.pwm&&dc?c.rpulse(t+subtime,h)*(1.-take/.655):0.));''')
    add('pending_peak_EN\\n"', 'pending_peak_EN,OD_A,extra_monitor_A,assert_us,unclamp_us,marker_us,cleared_us,hold_end_us\\n"')
    add("<<gateSeen<<'\\n';","<<gateSeen<<','<<peakOD<<','<<peakBias<<','<<lastFall<<','<<lastRise<<','<<forecast<<','<<tDrop<<','<<tCard<<'\\n';")
    return src

def stage(folder,i,test,execute=True):
    original=variants.version
    try:
        variants.version=version
        d,witness=variants.stage(folder,i,test,False)
    finally:
        variants.version=original
    extra=d/'variations'
    with extra.open('a')as file:file.write(' '.join(map(str,test.node().values()))+'\n')
    witness.update(picks=sha(extra))
    if execute:
        # Use the same isolated C++ generator as variants.stage, extending
        # only the command file and the added clamp block.
        import subprocess
        code,=list((folder/'legacy').glob('*/test.cpp'))
        require(sha(code)==witness['cpp_sha256'],'monitor source drift')
        exe=code.parent/'recorder'
        if not exe.exists():
            subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',str(code),'-o',str(exe)],check=True,timeout=300)
        subprocess.run([exe,d/'test.csv',d],check=True,timeout=900)
        a,=read(d/'limits.csv');b,=read(d/'prebias.csv')
        print(i,test.label,test.ref,test.capacitor_nF,a['reverse_uC'],a['min_Y'],b['max_negative128_A'],b['OD_A'],flush=True)
    return d,witness

def worker(task):
    home,slot,n=task
    os.environ['SD_JOBS']='1'
    for i,test in enumerate(jobs()):
        if i%n==slot:stage(home/str(slot),i,test)

if __name__=='__main__':worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))
