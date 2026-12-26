"""Explicit protected-reservoir boundary and loss-of-PWM alternatives."""
from dataclasses import dataclass,replace
from pathlib import Path
import sys
import controller,window,isolated
from controller import require,monitor,run

@dataclass(frozen=True)
class Test(isolated.Version):
    source:int=1
    rule:int=1
    bank:float=1.
    r110:float=.05
    r_fwd:float=.12
    aux_A:float=.002
    vf:float=.35
    rd:float=.06
    limit:float=0.
    step_us:float=.025
    def node(self):
        z=super().node()
        z.update(source_mode=self.source,coil_model=self.rule,line_C=self.bank,link_R=self.r110,
                 source_R=self.r_fwd,supply_draw=self.aux_A,diode_V=self.vf,diode_R=self.rd,
                 cap_source=self.limit,tracking_step=self.step_us)
        return z

def main(kind='tap',idx=35):
    r=window.setup(kind,idx)
    p=Test(**vars(r))
    return replace(p,mode=3,dv=.25,dr=.0159,floor=.10,depth=15000.,hit=250.,t_uv=20.,
        down_us=20.,hold_us=2.,unit_late=1,rx7=16.)

def jobs():
    # Electrical boundary series. Keep the two C103 / C121 sign choices
    # coherent first, then oppose other elements and the withdrawal command.
    for kind in ('x','tap','38k','hv'):
        p=main(kind)
        for b in (.35,1.,1.56):
            yield replace(p,label='open',bank=b)
            yield replace(p,label='offload',bank=b,warning_V=6.73210997951,
                          shed_us=25.,sd=.585,down_us=100.,hold_us=10.)
            yield replace(p,label='thin',bank=b,warning_V=6.73210997951,
                          shed_us=25.,sd=.18,down_us=100.,hold_us=10.,rx7=12.,dv=1.2,
                          aux_A=.010,r110=.08,offDelay=50.,t_uv=25.,deduct_uA=835.)
    p=main()
    for u in (7.10,10.,16.):
        for b in (.35,1.56):
            for slope in (.020,.100):
                yield replace(p,label='command',dv=slope,rx7=u,bank=b,
                              vf=.65,rd=.10,r110=.033)
            yield replace(p,label='shelf630',floor=6.30,rx7=u,bank=b)
            yield replace(p,label='shortKey',depth=30.,gap=100.,rx7=u,bank=b)
            yield replace(p,label='twoKey',depth=350.,gap=320.,rx7=u,bank=b)
    for b in (.35,1.56):
        for delay in (20.,100.):
            for cut in (0.,.18,.585):
                yield replace(p,label='bounded',bank=b,down_us=delay,warning_V=6.73210997951,
                             shed_us=25.,sd=cut,hold_us=10.,rx7=12.,t_uv=25.,
                             aux_A=.010,r110=.08,dv=1.2,limit=.79)
    for idx in (1,72,83):
        for b in (.35,1.56):
            yield replace(main('tap',idx),label='covered',bank=b,down_us=100.,hold_us=10.,
                          rx7=12.,aux_A=.010,warning_V=6.73210997951,shed_us=25.,sd=.18)
    for mode in (0,1):
        for hi in (.100,.250):
            for bank in (.35,1.56):
                yield replace(p,label='sunk',source=2,rule=mode,bank=bank,dv=hi,
                              down_us=100.,hold_us=10.,t_uv=25.,offset_us=.95)
    for rd in (.060,.30):
        for vf in (.35,.70):
            yield replace(p,label='sunkVF',source=2,bank=.35,dv=.1,rd=rd,vf=vf,
                          down_us=20.,hold_us=2.,t_uv=25.,offset_us=.95)
    for step in (.100,.050,.0125):
        yield replace(p,label='refine',bank=.35,step_us=step)
        yield replace(p,label='refine',bank=1.56,step_us=step)

def version(p,s):
    src=isolated.version(p,s)
    def put(a,b):
        nonlocal src
        require(src.count(a)==1,'reservoir placement '+a[:49])
        src=src.replace(a,b)
    put('struct Lead {',(controller.HERE/'island.hpp').read_text()+'\nstruct Lead {\n    Island inletBank;')
    put('>>glitch)','''>>glitch>>inletBank.source>>inletBank.rule>>inletBank.bank
            >>inletBank.r>>inletBank.rs>>inletBank.isl>>inletBank.vf>>inletBank.slope
            >>inletBank.fault>>inletBank.sampleStep)''')
    put('if(ahead.startLine>0.)c.line=ahead.startLine;', '''if(ahead.startLine>0.)c.line=ahead.startLine;
    Island &store=ahead.inletBank;
    store.arm=ahead.drop+T*ahead.lagSub;
    store.floor=ahead.deep;store.dv=ahead.slope;store.dr=ahead.back;
    store.depth=ahead.width;store.recgap=ahead.retry;store.reference=c.line;''')
    put('auto observe=[&](double step,double at){','''const double zbank=elapsed-10000.;
        store.tick(zbank,v,T);
        if(store.powered)v=store.b;
        auto observe=[&](double step,double at){''')
    put('if(ahead.request==3&&elapsed>=10000.)','''if(store.powered)
                input=store.oldView+(at-t)/T*(store.lastView-store.oldView);
            else if(ahead.request==3&&elapsed>=10000.)''')
    put('double requestedStep=slewEdge?min(maxstep,c.edge/10):maxstep;',
        '''double requestedStep=slewEdge?min(maxstep,c.edge/10):maxstep;
            if(store.powered&&zbank<30000.)requestedStep=min(store.sampleStep,requestedStep);''')
    put('if(!on)gate=il<0?v+.35:-.35;', '''if(!on)gate=il<0?v+.35:-.35;
                const bool activeStore=store.powered&&store.rule;
                const bool diode=activeStore&&!on&&(il<0.||(il<=1e-13&&w.P>store.b+store.vf));
                if(activeStore){
                    if(hs)gate=store.b;
                    if(diode)gate=store.b+store.vf+(rl-store.slope)*il;
                }''')
    put('if(il>=0)next=pos(next);','''if(diode)next=min(0.,next);
                    else if(il>=0)next=pos(next);''')
    put('double before=activity;', '''if(store.powered){
                    const bool path=diode||(!store.rule&&!on&&il<0.);
                    store.step(h,zbank+subtime,hs||path?.5*(il+next):0.,hs,!on,path,next,w.X);
                }
                double before=activity;''')
    put('ahead.report(branch.directory);','store.report(branch.directory);ahead.report(branch.directory);')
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

if __name__=='__main__':worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

