"""Separate SS/TRK detector and open-drain OR experiments."""
from dataclasses import dataclass,replace
import controller,isolated
from controller import require,monitor,run

@dataclass(frozen=True)
class Trial(isolated.Version):
    parallel:int=0
    feed:float=1000000.
    css_nF:float=24.2
    i_uA:float=1.80
    iss_off_uA:float=2.2
    rdSS:float=2000.
    finite:float=1.e9
    vsMax:float=1.23
    negative_clamp:float=-.020 # ≥1 means no clamp
    pin_nA:float=-50.
    housing_nA:float=0.
    view_pF:float=25.
    oversample:int=0
    def node(self):
        row=super().node()
        if self.parallel:
            row['monitor_cap_uF']+=.035 if self.bypass_min else .156
            row['added_uA']+=14.
            row['mrLeak_A']=self.boardhot*.70e-6
            row['mr_uF']=max(60.,self.load_pF)*1.e-6
        else:
            row['advanceType']=4
            row['rtop']=0.
            row['rbot']=19100.
            row['cSense_uF']=self.view_pF*1.e-6
            row['isense_A']=self.pin_nA*1.e-9
        row.update(double_OD=self.parallel,ss_cap=self.css_nF*.001,ss_clip=self.vsMax,
           ss_bleeder=self.rdSS,ss_feed=self.feed,ss_view=self.view_pF*1.e-6,
           ss_bias=self.pin_nA*1.e-9,ss_source=self.i_uA*1.e-6,ss_inhibit=self.iss_off_uA*1.e-6,
           ss_recog=self.down_us,ss_set=self.up_us,
           ss_high=row['lead_Rise_V'],ss_low=row['lead_Fall_V'],ss_clamp=self.negative_clamp,
           fet_time=self.finite,fet_power=1.80,fet_bias=self.housing_nA*1.e-9,tstep=self.oversample)
        return row

def setup():
    p=Trial(**vars(isolated.main()))
    return replace(p,mode=1,label='nom',ground_V=.020,depth=15000.,hit=250.)

def jobs():
    p=setup()
    yield p
    yield replace(p,label='fine',oversample=1)
    for both in (0,1):
        q=replace(p,parallel=both)
        if both:yield q
        yield replace(q,label='seven',rx7=7.,i_uA=2.2,css_nF=19.8,feed=987500.,
            unit=1,pin_nA=50.,negative_clamp=2.,boardhot=-1,sign=1,leg_ohm=12700.,
            ct='late_wet',por_x=600.,internal_k=200.,iss_off_uA=0.)
        yield replace(q,label='sevenHard',rx7=7.,pin_nA=50.,feed=987500.,view_pF=50.,
            housing_nA=25.,off_clamp=1,load_pF=100.,unit=1,boardhot=-1,sign=1,
            ct='late_wet',por_x=600.,leg_ohm=12700.,internal_k=200.)
        for speed in (.020,.100):
            yield replace(q,mode=3,label='source',floor=6.30,dv=speed)
        yield replace(q,label='drop',mode=3,floor=.1,offset_us=.5,dv=.020,depth=200.,gap=600.)
        for cmd in (1,2):
            for d in (25.,50.,100.,150.):
                yield replace(q,label='pulsed',mode=cmd,depth=d,deduct_uA=835.)
        yield replace(q,label='finite',finite=25.,iss_off_uA=0.)
        yield replace(q,label='open',finite=0.,iss_off_uA=0.)
        yield replace(q,label='late',down_us=100.,hold_us=10.,feed=1012500.,
                      view_pF=50.,deduct_uA=835.,bilateral=1)
        yield replace(q,label='direct',mode=2,rdSS=4000.,vsMax=3.27,down_us=100.,hold_us=10.,feed=1012500.)
    for rd,sat in ((1000.,1.20),(2000.,3.27),(2000.,4.95),(4000.,1.23),(4000.,3.27),(8000.,3.27)):
        yield replace(p,label='hot',rdSS=rd,vsMax=sat,feed=1012500.)
    for shelf in (1,72,83):
        w=Trial(**vars(isolated.main(idx=shelf)))
        yield replace(w,label='wall',mode=1,down_us=100.,hold_us=10.,feed=1012500.,rdSS=4000.)
    for voltage in (1.23,3.27):
        for load in (.18,.585):
            yield replace(p,label='earlyShed',mode=3,vsMax=voltage,
                        warning_V=6.73210997951,sd=load,shed_us=25.,down_us=100.,hold_us=10.)
    yield replace(p,label='bias',feed=470000.,i_uA=2.20,negative_clamp=2.,unit=1,
                  housing_nA=-25.,pin_nA=-50.,css_nF=19.8)
    yield replace(p,label='bias',feed=2200000.,i_uA=1.80,pin_nA=25.)

def version(p,s):
    src=isolated.version(p,s)
    def put(a,b):
        nonlocal src
        require(src.count(a)==1,'SS placement '+a[:53])
        src=src.replace(a,b)
    put('struct Lead {',(controller.HERE/'soft.hpp').read_text()+'\nstruct Lead {\n    SoftInput css; int oversample=0;')
    put('f>>ws;if(!f.eof())throw runtime_error("extra monitor parameters");',
        '''css.load(f);
        if(!(f>>oversample))throw runtime_error("SS refinement");
        f>>ws;if(!f.eof())throw runtime_error("extra monitor parameters");''')
    put('else sense=gate;', '''else if(circuit==4){
            nodeMid=css.burstMax;sense=css.pin;
            maxSense=max(maxSense,sense);minSense=min(minSense,sense);
            maxMid=css.burstMax;minMid=css.ssMin;
            maxSink=max(css.iCharge,-css.maxTransfer);maxOff=css.iOff;
        }else sense=gate;''')
    put('const bool drive=sink&&x>=valid;', 'const bool drive=(sink||(css.parallel&&css.sink))&&x>=valid;')
    put('ahead.tick(step,at-T,input,','''ahead.css.step(step,at-T,on,ss,w.X,tracing,w.X>=ahead.valid&&ahead.vsAge+step>=ahead.por);
            ahead.tick(step,at-T,input,''')
    put('if(t<5000 || (elapsed>=9900 && elapsed<30000)) {',
        'if(t<(ahead.oversample?25000.:5000.) || (elapsed>=9900 && elapsed<30000)) {')
    put('int n=int(ceil(T/.1));', 'int n=int(ceil(T/(ahead.oversample?.025:.1)));')
    put('''if(on) {ss=min(1.23,ss+T/c.tr);internal=min(1.23,internal+T/(c.late?6300:3500));}
        else ss*=exp(-T/44.);''','''if(on)internal=min(1.23,internal+T/(c.late?6300:3500));''')
    put('ahead.report(branch.directory);','ahead.css.report(branch.directory);ahead.report(branch.directory);')
    return src

def stage(folder,i,p,solve=True):
    try:
        monitor.version=version
        return monitor.stage(folder,i,p,solve)
    finally:monitor.version=run.original

def worker(data):
    root,slot,total=data
    for i,p in enumerate(jobs()):
        if i%total==slot:stage(root/str(slot),i,p)

