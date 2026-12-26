"""Check prebiased closures and possible passive changes, all unpopulated."""
from dataclasses import dataclass,replace,asdict
from itertools import product
from simulate_reverse import Route,require,instrument,CHECKS,read,write,cut,sha,seed,HERE
from pathlib import Path
import subprocess,os,sys

@dataclass(frozen=True)
class Probe:
    label:str='base'
    ref:int=72
    resistor:int=4990
    capacitor_nF:int=2200
    scale:float=1.56
    sign:int=0
    # selector 0 replays the old unilateral CT model. 1 retains the
    # last permitted state on loss, 2 varies resistance as f(CT), 3
    # reopens fully, 4 bounds negative input to 0.10 A on rejoin.
    sel:int=1
    lostBias:int=0
    restart:float=2000.
    age:float=14000.
    extra:float=0.
    offDelay:float=10.
    ground:float=0.
    maxdrop:float=0.
    tracking:int=0

    def choice(self):
        hotref=self.ref
        a=0.0065 if self.resistor==4990 else 0.0125
        # sign -1 discharges slowest as a function of X, sign +1 picks up latest.
        upper=self.resistor*(1.+self.sign*a)
        lower=1000.*(1.-self.sign*.0065)
        scale=1.+upper/lower
        cs=self.capacitor_nF*self.scale*lower/1000.
        later=self.sign>0
        highEn=.75 if later else .65
        lowEn=.64 if later else .56
        fall,rise=(3.164,3.58798) if self.lostBias else (3.953,4.46642)
        return Route('test',hotref,ground=self.ground,scale=scale,en_nF=cs,
            low=lowEn,high=highEn,fall=fall,rise=rise,trigger=4.125,delay=50.,
            restart=self.restart,block=self.offDelay,x_A=self.extra,cp=1)

def jobs():
    for ref in (72,83,35):
        for k in range(5):yield Probe('behaviour',ref=ref,sel=k)
    for ref in (72,83):
        for cap in (2200,1000,470,220):
            for sign in (-1,1):
                for lost in (0,1):
                    yield Probe('edge',ref=ref,capacitor_nF=cap,sign=sign,sel=2,lostBias=lost)
    for ref,cap in product((72,83),(2200,470,220)):
        for term in (500.,1000.,4000.):
            yield Probe('restart',ref=ref,capacitor_nF=cap,sign=-1,sel=2,restart=term)
    for ref,cap in product((72,83),(2200,470,220)):
        for age in (1200.,2500.,4200.):
            yield Probe('early_return',ref=ref,capacitor_nF=cap,sign=-1,sel=2,age=age)
    for ref in (72,83):
        for cap in (2200,470,220):
            for scale in (.20,1.56):
                yield Probe('pickup',ref=ref,capacitor_nF=cap,scale=scale,sel=2,sign=1,resistor=5230)
            yield Probe('opposed',ref=ref,capacitor_nF=cap,sign=-1,sel=2,resistor=5230)
            yield Probe('opposed',ref=ref,capacitor_nF=cap,sign=-1,sel=2,resistor=5230,restart=1000.)
    for ref in (72,83):
        for cap in (2200,470,220):
            for scale in (.20,.35):
                yield Probe('early_enable',ref=ref,capacitor_nF=cap,scale=scale,sel=2,sign=-1)
            for shift in (-.020,.020):
                yield Probe('shift',ref=ref,capacitor_nF=cap,sign=-1,sel=2,ground=shift)
    for ref,cap in product((72,83),(2200,470,220)):
        # Upper X envelope with a GPS receiver down to 1.8 V and a
        # simultaneous 100 mA extra unidirectional burden until 80 us.
        yield Probe('receiver',ref=ref,capacitor_nF=cap,sign=-1,sel=2,tracking=1)
        yield Probe('receiver',ref=ref,capacitor_nF=cap,sign=-1,sel=2,tracking=1,lostBias=1)
        yield Probe('withstand',ref=ref,capacitor_nF=cap,sign=-1,sel=3,tracking=1,
                    restart=1000.,offDelay=50.,ground=.020,extra=.050)
        yield Probe('withstand',ref=ref,capacitor_nF=cap,sign=-1,sel=3,tracking=1,
                    restart=1000.,offDelay=50.,ground=.020,extra=.050,lostBias=1)
    for ref in (72,83):
        for cap in (2200,470,220):
            for tr in (1,2):
                yield Probe('join',ref=ref,capacitor_nF=cap,sign=-1,sel=tr,
                            restart=1000.,age=1200.,ground=.020,tracking=1,maxdrop=1.)
    for ref in (72,83):
        for scale in (.20,.35,1.56):
            for sign in (-1,1):yield Probe('single',ref=ref,scale=scale,sign=sign,sel=2)

    for ref,cap,sign in product((72,83),(470,220),(-1,1)):
        yield Probe('middle',ref=ref,capacitor_nF=cap,sign=sign,resistor=5100,sel=2)
        yield Probe('middle',ref=ref,capacitor_nF=cap,sign=sign,resistor=5100,sel=2,restart=1000.)
    for ref,cap in product((72,83),(2200,470,220)):
        yield Probe('minimum',ref=ref,capacitor_nF=cap,sign=-1,restart=500.,sel=3,ground=.02)
        yield Probe('minimum',ref=ref,capacitor_nF=cap,sign=-1,restart=500.,sel=4,ground=.02)
        yield Probe('early_mix',ref=ref,capacitor_nF=cap,sign=-1,restart=500.,sel=3,ground=.02,age=2500.,maxdrop=1.)

def version(p,s):
    src=instrument(p,s)
    def insert(a,b):
        nonlocal src
        require(src.count(a)==1,'location '+a)
        src=src.replace(a,b)
    insert('bool lastSlew=false;','''bool lastSlew=false;
    int sel=0,tracking=0; double ageEnd=0.,worstDrop=0.;
    ifstream chosen(branch.directory+"/variations");
    if(!(chosen>>sel>>ageEnd>>tracking>>worstDrop)) throw runtime_error("variant");
    bool tailFree=false;double lastSeries=0.;
    const double initialR=w.rXY;
    double peakReverse=0.,peakPositive=0.,lastLow=0.,startIso=-1.,deepBias=0.,partialBias=0.;
    double pre_X=0.,pre_Y=0.,preEN=0.,fired=-1.,startHead=0.,offAfter=-1.,hotEN=0.,hotDiff=0.;
    double firstNeg=0.,lastLag=0.,biasFrom=0.,gateSeen=0.;
    ''')
    insert('norm((15000-z)/1000.)','norm((ageEnd+1000.-z)/1000.)')
    insert('iso=false;offage=xage=0;','''tailFree=lastSlew;
            iso=false;offage=xage=0;''')
    insert('if(r.join<0.){r.join=t;r.cold=w.Y-w.X;}','''if(r.join<0.){
                    r.join=t;r.cold=w.Y-w.X;hotEN=isoin;
                }''')
    insert('if(iso)xage+=T;else offage+=T;', '''if(iso)xage+=T;else offage+=T;
        if(iso&&startIso<0.){startIso=t;startHead=w.X;}
        if(recovering){
            if(bias<2.5&&r.RUN>=0.) {
                if(offAfter<0.){offAfter=t;preEN=isoin;}
                deepBias=max(deepBias,isoin);
                if(!lowIso)partialBias+=T;
                if(highIso)biasFrom+=T;
            }
            if(!on&&r.RUN>=0.&&r.join>=0.&&iso){
                hotDiff=max(hotDiff,w.Y-w.X);
                lastLag=max(lastLag,isoin);
            }
            if(r.RUN>=0.&&on&&fired<0.){fired=t;pre_X=w.X;pre_Y=w.Y;}
            if(!on&&r.RUN>=0.&&r.join<0.&&r.disable>=0.)gateSeen=max(gateSeen,isoin);
        }''')
    insert('if(!run&&reset&&r.iGps>0.)','''if(tracking>0 && !run && reset) {
            double missing=.055*max(0.,norm(w.X/1.8)-norm(w.X/4.5));
            w.iGPS+=missing;ix+=missing;
            if(idle3<=80.)ix+=.100*norm(w.X/.1);
        }
        if(!run&&reset&&r.iGps>0.)''')
    insert('if(r.mode==2&&recovering)imin=0.;','''if(r.mode==2&&recovering)imin=0.;
        w.rXY=initialR;
        if(iso&&r.rejoinCount&&slew){
            lastSeries=0.;
            if(xage>=500.&&sel>=2) {
                double fraction=norm((xage-500.)/(stretch*max(.100,w.Y)));
                if(fraction>0.){
                    lastSeries=sel==2?.024*(1./fraction-1.):0.;
                    w.rXY+=lastSeries;
                    imin=sel==4?-.100:-1.e6;
                }
            }
            // Lost CT at restoration is a separate adverse control.
            if(worstDrop>0.&&on&&fired>=0.&&r.join<fired&&isoin>r.enLo){
                imax=1e6;imin=-1e6;w.rXY=initialR;
            }
        }
        if(!iso&&offage<=r.tBlock&&tailFree&&sel){
            // Preserve the channel availability present before the edge.
            if(sel==1)imin=0.;
            if(sel==2){
                if(lastSeries>0.)w.rXY+=lastSeries;
                else imin=0.;
            }
            if(sel==4)imin=-.100;
        }''')
    insert('if(recovering&&w.ycurrent<0){','''if(recovering) {
                    peakReverse=max(peakReverse,-w.physical128);
                    peakPositive=max(peakPositive,w.physical128);
                    if(iso&&r.rejoinCount)firstNeg=max(firstNeg,-w.ycurrent);
                    if(!iso)lastLow=max(lastLow,-w.ycurrent);
                }
                if(recovering&&w.ycurrent<0){''')
    insert('r.report(branch.directory);','''{
        ofstream extraRecord(branch.directory+"/prebias.csv");
        extraRecord<<setprecision(15)<<"max_negative128_A,max_positive128_A,max_neg_low_A,first_ISO_us,first_X_V,VBIAS_bad_peak_EN,in_hysteresis_us,guaranteed_high_us,exposure_rejoin_A,rejoin_EN,rejoin_max_delta,rejoin_peak_EN,first_lowBIAS_us,then_EN,start_again_us,then_X,then_Y,pending_peak_EN\\n"
            <<peakReverse<<','<<peakPositive<<','<<lastLow<<','<<startIso<<','<<startHead<<','<<deepBias
            <<','<<partialBias<<','<<biasFrom<<','<<firstNeg<<','<<hotEN<<','<<hotDiff<<','<<lastLag<<','
            <<offAfter<<','<<preEN<<','<<fired<<','<<pre_X<<','<<pre_Y<<','<<gateSeen<<'\\n';
        if(!extraRecord)throw runtime_error("prebias write");
    }
    r.report(branch.directory);''')
    return src

def stage(folder,i,test,execute=True):
    choice=test.choice()
    p=CHECKS[choice.ref]
    backup=cut.observe
    try:
        cut.observe=version
        prefix,d,q,a=cut.stage(folder,i,replace(p,deadline=choice.delay,threshold=choice.trigger),execute)
    finally:cut.observe=backup
    (d/'study').write_text(' '.join(str(v) for v in list(asdict(choice).values())[2:])+'\n')
    (d/'variations').write_text(f'{test.sel} {test.age} {test.tracking} {test.maxdrop}\n')
    def inputs():
        return dict(**seed(prefix,d),study=sha(d/'study'),picks=sha(d/'variations'),after=sha(d/'after'),taps=sha(d/'taps'))
    digest=inputs()
    if execute:
        subprocess.run([prefix/'recorder',d/'test.csv',d],check=True,timeout=900)
        require(inputs()==digest,'stale prebias inputs')
        f,=read(d/'limits.csv');g,=read(d/'prebias.csv')
        print(i,test.label,test.ref,test.capacitor_nF,test.sel,f['rejoin_initial_delta_V'],g['max_negative128_A'],g['max_positive128_A'],f['min_Y'],flush=True)
    return d,digest

def worker(task):
    root,slot,workers=task
    os.environ['SD_JOBS']='1'
    for i,item in enumerate(jobs()):
        if i%workers==slot:stage(root/str(slot),i,item)

if __name__=='__main__':worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))
