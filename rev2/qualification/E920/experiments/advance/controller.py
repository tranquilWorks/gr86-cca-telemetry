"""Independent protected-input warning. Unfitted, paired and solo reference banks."""
from pathlib import Path
from dataclasses import dataclass,replace
import os,sys,subprocess
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'rejoin'
sys.dont_write_bytecode=True
sys.path.insert(0,str(PRIOR))
import por_trial,monitor,run
from simulate_reverse import require,read,write,sha,CHECKS

# p controls the opposed resistor errors. p=+1 has higher input
# thresholds, p=-1 the lower thresholds. All uncertainties are installed.
def divider(kind,p):
    if kind=='38k':
        return 33200*(1+.003125*p)+4990*(1+.00235*p)+.2*p,2490*(1-.00235*p)-.05*p
    if kind=='100k':
        return 100000*(1+.00235*p)+.05*p,6490*(1-.003125*p)-.15*p
    if kind=='6k49':
        return 100000*(1+.00235*p)+.05*p,6340*(1-.0065*p)+150*(1-.05*p)-.1*p
    if kind in ('tap','tap3'):
        return 16000*(1+.00235*p)+.05*p,(3090 if kind=='tap' else 3100)*(1-.0125*p)-.05*p
    return 1.,1.

@dataclass(frozen=True)
class Trial(por_trial.Revised):
    # The propagation and threshold signs can be combined independently.
    path:str='38k'
    unit:int=-1
    boardhot:int=1
    down_us:float=20.
    up_us:float=35.
    hold_us:float=2.
    start_us:float=150.
    error_V:float=.005
    ground_V:float=.020
    current_nA:float=50.
    od_fraction:float=1.
    pF:float=25.
    internal_k:float=45.
    load_pF:float=50.
    mrmiss_V:float=.0
    mr_top:float=1130.
    mr_mid:float=1000.
    mr_bottom:float=1050.
    bypass_min:bool=False
    delta_uA:float=0.
    deduct_uA:float=0.
    mode:int=0
    hit:float=0.
    floor:float=5.
    dv:float=.011
    dr:float=.011
    depth:float=14000.
    gap:float=0.
    def node(self):
        a=super().node()
        lead=0 if self.path=='x' else 2 if self.path.startswith('tap') else 3 if self.path=='hv' else 1
        hot=self.boardhot
        p=self.unit
        low=.400 if p>0 else .387
        high=.404 if p>0 else .396
        margin=.010*self.od_fraction
        high+=margin
        low-=margin
        rt,rb=divider(self.path,p)
        cap=self.pF
        if lead==1:cap+=150*(1-p*.02)
        # TPS3760A012, 800mV nominal, 1% threshold rating and 20% OD.
        if lead==3:
            low=.8*(1+p*.01)*(1.-.2*self.od_fraction)
            high=.8*(1+p*.01)*(1.+(.035 if p>0 else .005))*(1.+.2*self.od_fraction)
        edges=p*self.error_V+(self.ground_V*p/((1.+rt/rb) if lead==1 else 1.))
        # The reference burden is retained as a default. Subtraction is a
        # control for a lighter rail. The two supervisor bypasses are on X.
        a.update(monitor_cap_uF=(1+int(lead>0))*(.035 if self.bypass_min else .156)+.00155,
                 added_uA=10. if not lead else 14. if lead==3 else 24.,
                 advanceType=lead,rtop=rt,rbot=rb,isense_A=p*self.current_nA*1.e-9,
                 cSense_uF=cap*1.e-6,fallDelay=self.down_us,riseDelay=self.up_us,
                 lead_Fall_V=low+edges,lead_Rise_V=high+edges,por_us=self.start_us,
                 powered=2.70 if lead==3 else 1.80,
                 lowOutput=(.300 if lead==3 else .250)+self.mrmiss_V,
                 mrlow=.30,mrhigh=1.40,mrOhm=1000.*self.internal_k,
                 mr_uF=self.load_pF*1.e-6,mrLeak_A=hot*.4e-6,
                 rp=self.mr_top*(1-.0125*hot),rs=self.mr_mid*(1-.0125*hot),
                 rd=self.mr_bottom*(1+.0125*hot),deltaV=hot*self.ground_V,
                 bV=hot*self.ground_V,impose=self.mode,init_us=self.hit,val=self.floor,
                 fallRate=self.dv,riseRate=self.dr,lowTime=self.depth,returnGap=self.gap,
                 xAdded=self.delta_uA*1.e-6,xCredit=self.deduct_uA*1.e-6,
                 mrduration=self.hold_us)
        return a

def version(p,s):
    src=por_trial.version(p,s)
    def put(a,b):
        nonlocal src
        require(src.count(a)==1,'advance placement '+a[:49])
        src=src.replace(a,b)
    put('struct Supervisor {',(HERE/'lead.hpp').read_text()+'\nstruct Supervisor {\n    Lead a;')
    put('q.g+=1/19100.0+','a.path(h,q.g,q.b);\n        q.g+=')
    put('sense=b.node(release,1/g);','sense=b.node(release,1/g);')
    put('bool clamping=true;', '''Lead &ahead=uv.a;
    ahead.load(extraGate);
    bool clamping=true;''')
    put('>>budget>>refLoad)', '>>budget>>refLoad>>mrDelay)')
    put('if(!out && vdd>=.8)q.g+=1/50.;','if(!out && !a.local && vdd>=.8)q.g+=1/50.;')
    put('// Resolve the new sub-nF network separately during supply movement.', '''bool xforced=false;
        const bool tracing=elapsed>=10000.;
        v=ahead.command(elapsed-10000.,v,c.line,xforced);
        auto observe=[&](double step,double at){
            uv.step(v,step,c.late);
            ahead.tick(step,at,v,uv.release,uv.out&&!ahead.local,w.X,tracing);
        };
        // Resolve the new sub-nF network separately during supply movement.''')
    put('for(int i=0;i<n;++i)uv.step(v,T/n,c.late);','for(int i=0;i<n;++i)observe(T/n,t+(i+1.)*T/n);')
    put('} else uv.step(v,T,c.late);','} else observe(T,t+T);')
    put('if(forced)allowed=false;','if(forced||xforced)allowed=false;')
    put('const bool diffTrip=burdenY>0. && w.Y-w.X>=kMR*w.X+vMR && porAge>=30.;',
        '''const bool diffTrip=ahead.hold;
        waitMR=.001;''')
    put('const double extraDraw=allowance*1.e-6*norm(w.X/1.5);','''const double extraDraw=ahead.burden(w.X,resetOn,ra-rg,rg,rb,12054.,allowance*1.e-6);''')
    put('const bool lowIso=', '''ahead.inlet(recovering,t,v,w.X,w.Y,isoin,three,pg,core,iso,ahead.hold,clamping,reset!=0);
        const bool lowIso=''')
    put('r.rejoinCount++;','''r.rejoinCount++;
                ahead.nWave++;
                ahead.lastDelta=w.Y-w.X;
                ahead.worstDelta=max(ahead.worstDelta,ahead.lastDelta);''')
    put('if(recovering&&w.ycurrent<0){','''if(recovering)ahead.save(h,t+subtime+h,w.X,w.Y,w.ycurrent,iso,offage<=r.tBlock,reset!=0);
                if(recovering&&w.ycurrent<0){''')
    put('r.report(branch.directory);','ahead.report(branch.directory);r.report(branch.directory);')
    return src

def stage(folder,i,p,solve=True):
    try:
        monitor.version=version
        src,pins=monitor.stage(folder,i,p,solve)
    finally:
        monitor.version=run.original
    return src,pins

def base(kind='38k',idx=35):
    p=Trial(model='E4080_120',label='real',path=kind,ref=idx,sign=-1,sel=3,tracking=1,
           lostBias=int(idx==35),offDelay=50.,restart=500.,age=14000.,maxdrop=1.,
           capacitor_nF=.050,scale=1.,ct='early_wet',xload=0.,load_uA=0.,
           valid_us=30.,pickup=0.,bleed_V=.25,adverseDelay=70.)
    if kind=='hv':
        return replace(p,down_us=17.,up_us=40.,start_us=2000.,
                       current_nA=150.,error_V=.020,pF=25.)
    if kind in ('tap','tap3'):
        return replace(p,ground_V=.020,error_V=.005,pF=25.)
    return p

def pilot():
    for k in ('x','38k','tap','hv'):
        p=base(k)
        yield p
        yield replace(p,label='heavy',down_us=100.,up_us=150.,hold_us=10.,mrmiss_V=.025)
        yield replace(p,label='powered7',mode=3,dv=.0159,dr=.0159,floor=7.)
        yield replace(p,label='cut',mode=3,floor=.10,dv=.25,dr=.02)
        yield replace(p,label='stall',mode=3,floor=6.30,dv=.0159,dr=.0159)
        yield replace(p,label='localPWM',mode=1)
        yield replace(p,label='localGate',mode=2)
        yield replace(p,label='earliest',ref=72,unit=1,od_fraction=0.,down_us=.10,
                      hold_us=.1,ct='late_wet',sign=1,lostBias=0,dr=.02,dv=.02)
        yield replace(p,label='warm',ref=72,mode=3,floor=.1,dv=.0159,dr=.0159,
                      depth=200.,gap=600.,lostBias=0)
        yield replace(p,label='solo',ref=83,lostBias=0)

def worker(data):
    path,slot,count=data
    for i,p in enumerate(pilot()):
        if i%count==slot:stage(path/str(slot),i,p)

if __name__=='__main__':worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

