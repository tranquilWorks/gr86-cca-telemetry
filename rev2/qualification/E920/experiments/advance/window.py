"""Opposed timing, startup, monitoring and discharge windows beyond the pilot."""
from dataclasses import dataclass,replace
from pathlib import Path
import sys
import controller
from controller import require,monitor,run

@dataclass(frozen=True)
class Test(controller.Trial):
    envelope:int=0
    bilateral:int=0
    sd:float=0.
    por_x:float=300.
    t_uv:float=9.9
    rx7:float=0.
    restore:float=0.
    widen:int=0
    op_low:float=0.
    op_high:float=0.
    offset_us:float=0.
    unit_late:int=0
    def node(self):
        z=super().node()
        z.update(corner=self.envelope,tailForward=self.bilateral,
                 shedA=self.sd,primaryPOR=self.por_x,warnLag=self.t_uv,
                 startLine=self.rx7,returnLine=self.restore,lateTick=self.widen,
                 xLow=self.op_low,xHi=self.op_high,lagSub=self.offset_us,
                 rawEdge=self.unit_late)
        return z

def setup(path='tap',ref=35):
    p=Test(**vars(controller.base(path,ref)))
    if path=='hv':
        # A lighter steady burden and a higher MR pickup margin.
        p=replace(p,mr_top=1500.,mr_mid=2000.,mr_bottom=2000.)
    return replace(p,mode=3,widen=1,t_uv=20.,depth=12500.,hit=100.,floor=5.,
                   dv=.011,dr=.020)

def jobs():
    for kind in ('tap','hv','38k'):
        p=setup(kind)
        yield p
        yield replace(p,label='tail50',bilateral=1)
        s=replace(p,unit=1,sign=1,boardhot=-1,ct='late_wet',leg_ohm=12700.,
                     hold_us=10.,internal_k=200.,load_pF=100.,por_x=600.)
        yield replace(s,label='restore7',restore=7.)
        yield replace(s,label='cold7',rx7=7.,dv=.002,dr=.002)
        yield replace(s,label='fast7',rx7=7.,dv=.25,dr=.020,floor=.10,bilateral=1)
        yield replace(s,label='unpowered',por_x=1800.,bypass_min=True,restore=7.)
        yield replace(p,label='slowest',floor=6.30,dr=.00095,dv=.00095,depth=2000.)
        yield replace(p,label='plateau',floor=6.30,dv=.020,depth=2200.,bilateral=1)
        yield replace(p,label='precharged',floor=6.30,dv=.25,dr=.020,depth=200.,gap=200.)
        yield replace(p,label='barely',floor=6.30,dv=.1,dr=.020,depth=30.,gap=50.)
        yield replace(p,label='chatter',floor=.1,dv=.25,dr=.020,depth=25.,gap=50.)
        for x in (.020,.10,.20225,.250):
            yield replace(p,label='phase',dv=x,floor=.1,t_uv=25.,unit_late=1,
                          offset_us=.95,envelope=1,down_us=100.,hold_us=10.)
        for lag in (5.,17.,25.,50.,100.,150.,200.,300.):
            yield replace(p,label='late',down_us=lag,hold_us=10.,t_uv=.01,envelope=-1)
        for lag in (2.,35.,100.):
            yield replace(p,label='tail',down_us=lag,hold_us=5.,bilateral=1)
        for i in (0.,.18,.42,.585):
            yield replace(p,label='alert',down_us=100.,hold_us=10.,
                          warning_V=6.73210997951,shed_us=25.,sd=i)
        for n in (.1,25.,100.):
            yield replace(p,label='hotdip',mode=1 if n==.1 else 2,down_us=n,t_uv=25.)
        yield replace(p,label='separate',mode=1,down_us=100.,hold_us=10.,
                      unit_late=1,leg_ohm=12700.,deduct_uA=835.)
        yield replace(p,label='retained',mode=2,down_us=100.,hold_us=10.,depth=50.,
                      gap=30.,deduct_uA=835.)
        yield replace(p,label='brown',mode=2,down_us=100.,hold_us=10.,depth=180.,
                      gap=220.,deduct_uA=835.)
        yield replace(p,label='burden',mode=3,delta_uA=1000.,bilateral=1,down_us=100.)
        yield replace(p,label='sensitive',mode=3,deduct_uA=835.,bilateral=1,
                      current_nA=500.,error_V=.010,pF=50.,ground_V=.04,
                      down_us=100.,hold_us=10.)
        for idx in (1,72,83):
            r=setup(kind,idx)
            yield replace(r,label='shed',warning_V=6.73210997951,shed_us=25.,sd=.180)
            yield replace(r,label='spare',t_uv=.01,unit=1,od_fraction=0.,down_us=.05,
                          hold_us=.025,sign=1,ct='late_wet',widen=0)
            yield replace(r,label='residual',ct='residual',t_uv=25.,mode=1,
                          od=.10,age=1200.,adverseDelay=70.,deduct_uA=835.)
            yield replace(r,label='voltage',floor=6.30,dv=.020,t_uv=25.,leg_ohm=12700.)
            yield replace(r,label='up',floor=5.,dv=.011,unit=-1,restore=7.,
                          sign=1,ct='late_wet',ground_V=.020,down_us=100.)

def version(p,s):
    src=controller.version(p,s)
    def put(a,b):
        nonlocal src
        require(src.count(a)==1,'continuation '+a[:45])
        src=src.replace(a,b)
    put('int circuit=0,request=0;','''int circuit=0,request=0,corner=0,tailForward=0,lateTick=0,rawEdge=0;
    double shedA=0.,primaryPOR=300.,warnLag=9.9,startLine=0.,returnLine=0.,xLow=0.,xHi=0.,lagSub=0.;''')
    put('>>refLoad>>mrDelay)', '''>>refLoad>>mrDelay>>corner>>tailForward>>shedA>>primaryPOR
            >>warnLag>>startLine>>returnLine>>lateTick>>xLow>>xHi>>lagSub>>rawEdge)''')
    put('ahead.load(extraGate);','''ahead.load(extraGate);
    if(ahead.startLine>0.)c.line=ahead.startLine;''')
    put('const double rec=min(start,deep+back*max(0.,p-z1));',
        'const double rec=min(returnLine>0.?returnLine:start,deep+back*max(0.,p-z1));')
    put('elapsed-10000.,v,c.line,xforced','elapsed-10000.-T*ahead.lagSub,v,c.line,xforced')
    put('uv.step(v,step,c.late);','''double input=v;bool localThermal=false;
            if(ahead.request==3&&elapsed>=10000.)
                input=ahead.command(elapsed-10000.+at-t-T*(1.+ahead.lagSub),v,c.line,localThermal);
            uv.step(input,step,c.late);''')
    put('ahead.tick(step,at,v,','ahead.tick(step,at-T,input,')
    put('filter>=9.9','filter>=a.warnLag')
    put('double high=late?.413:.400, low=late?.401:.397;',
        '''double high=late?.413:.400, low=late?.401:.397;
        if(a.corner<0){high=.400;low=.397;}
        if(a.corner>0){high=.413;low=.403;}
        if(a.rawEdge){high=.413;low=.397;}''')
    put('xSeen>=safeUp&&porAge>=300.', 'xSeen>=safeUp&&porAge>=ahead.primaryPOR')
    put('if(!clamping&&(lowAge>=tAssert||mrAge>=waitMR||porAge==0.))',
        'if(!clamping&&(lowAge>=tAssert+T*ahead.lateTick||mrAge>=waitMR+T*ahead.lateTick||porAge==0.))')
    put('snswait>=5.||triggered','snswait>=5.+T*ahead.lateTick||triggered')
    put('double take=(cutCard&&!reset&&run)?.180:0.;',
        'double take=(cutCard&&!reset&&run)?ahead.shedA:0.;')
    put('        w.rXY=initialR;','''        w.rXY=initialR;
        if(ahead.tailForward&&!iso&&offage<=r.tBlock&&!tailFree)imax=1e6;''')
    return src

def stage(folder,i,p,solve=True):
    try:
        monitor.version=version
        return monitor.stage(folder,i,p,solve)
    finally:monitor.version=run.original

def worker(task):
    path,k,n=task
    for i,p in enumerate(jobs()):
        if i%n==k:stage(path/str(k),i,p)

if __name__=='__main__':worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

