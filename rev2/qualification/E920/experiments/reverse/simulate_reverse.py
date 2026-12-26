"""Observe both signs of current and track the charge in two storage domains."""
import sys,os,subprocess
from pathlib import Path
from dataclasses import asdict,dataclass,replace
from itertools import product
from contextlib import contextmanager
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'paired-rearm'))
import cut,tap
from overlay import require,read,write,seed
from roll import sha
inherited=cut.observe

def instrument(p,s):
    src=inherited(p,s)
    def add(a,b):
        nonlocal src
        require(src.count(a)==1,'instrument '+a)
        src=src.replace(a,b)
    def change(a,b,replacement):
        require(src.count(b)==1,'end '+b)
        add(src[src.index(a):src.index(b)],replacement)
    add('Bridge bridge{};', 'double dividerCurrent=0.;Bridge bridge{};')
    add('double residual=il-ix-iy-u/(dividerR+rBrake);',
         'dividerCurrent=u/(dividerR+rBrake); double residual=il-ix-iy-u/(dividerR+rBrake);')
    add('struct Supervisor {',(HERE/'probe.hpp').read_text()+'\nstruct Supervisor {')
    add('Probe taps;','Exposure r;r.load(branch.directory);Probe taps;')
    change('        double dt168=', '        bool nextRun=',(HERE/'logic.hpp').read_text())
    add('if(!run)++reset;', '''if(!run)++reset;
            if(recovering && !run && r.RUN<0)r.RUN=t;
            if(recovering && run && r.RUN>=0 && !r.runrise)r.runrise=t;''')
    add('iy+=extra;','''iy+=extra;
        if(!run && reset && idle3 <= r.duration){
            ix+=r.dx*norm(w.X/.100);
            iy+=r.dy*norm(w.Y/.100);
        }
        if(!run&&reset&&r.iGps>0.){
            iy+=r.iGps*norm(w.Y/.100);
            w.i408+=r.iGps*norm(w.Y/.100);
        }
        if(!run&&reset&&r.tExtra>0.&&idle3<=r.tExtra)
            iy+=(.6586+c.logicExtra)*3.46/(.8*4.55)*
                (r.capRatio>0. ? 4.55/max(2.50,w.Y):1.)*norm(w.Y/.1);
        if(!run&&reset&&r.capRatio>0.&&idle3<=holdOff)
            iy+=(.6586+c.logicExtra)*3.46/(.8*4.55)*(4.55/max(2.50,w.Y)-1.)*norm(w.Y/3.5);''')
    add('double imin=(iso&&!slew)||(!iso&&offage<=10)?-1e6:0.;','''double imin=(iso&&!slew)||(!iso&&offage<=r.tBlock)?-1e6:0.;
        if(r.reclose>0&&r.rejoinCount&&iso&&slew&&xage>=r.reclose)imin=-1e6;
        if(r.mode==2&&recovering)imin=0.;''')
    old='w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad,h,imax,imin);'
    add(old,'''const bool exposure=!run && reset && idle3<=4200.+T+1.e-8;
                const double xSupply=sensorLoad+.0006*norm(w.X);
                if(exposure)r.start(w,isoin);
                '''+old+'''
                if(exposure)r.save(w,(il+next)*.5,xSupply,digitalLoad,isoin,h,iso,on);
                if(recovering&&w.ycurrent<0){
                    r.qfull-=h*w.ycurrent;
                    if(!reset){r.qpg-=h*w.ycurrent;r.qpgmax=max(r.qpgmax,-w.ycurrent);}
                    if(!run&&reset&&!exposure)r.code-=h*w.ycurrent;
                    if(r.rejoinCount&&iso&&slew)r.rise=max(r.rise,-w.ycurrent);
                }''')
    add('cycle128=max(cycle128,linkSum/T);','''cycle128=max(cycle128,linkSum/T);
        if(recovering&&reset&&!run&&idle3<=4200.+T+1.e-8){
            r.aX_r=w.X;r.aY_r=w.Y;
            if(r.act<=150.||floor((r.act-T)/100.)<floor(r.act/100.)||r.act>=4199.)
                r.state(w,taps,isoin,iso,offage,gpsAge,linkSum/T,three,ix,iy);
        }
        if(recovering&&reset&&!run&&idle3>4203.&&r.mode==3)break;''')
    marker='file.results<<\',\'<<disables'
    add(marker,'r.report(branch.directory);'+marker)
    return src

@dataclass(frozen=True)
class Route:
    name:str='pin'
    ref:int=0
    mode:int=1
    rSense:float=.187245768
    ground:float=0.
    scale:float=0.
    en_nF:float=0.
    low:float=0.
    high:float=0.
    fall:float=0.
    rise:float=0.
    trigger:float=0.
    delay:float=0.
    qualify:float=5.
    block:float=10.
    restart:float=2000.
    latch:int=0
    reclose:float=0.
    hold:float=0.
    x_A:float=0.
    y_A:float=0.
    length:float=4203.
    gps_A:float=0.
    inhibit_us:float=-1.
    fast_us:float=0.
    cp:int=0

@contextmanager
def patch():
    cut.observe=instrument
    try:yield
    finally:cut.observe=inherited

CHECKS=list(cut.jobs())

def run(root,i,trial,solve=True):
    case=CHECKS[trial.ref]
    if trial.trigger>0:case=replace(case,threshold=trial.trigger,deadline=trial.delay)
    with patch():
        pre,d,_,_=cut.stage(root,i,case,solve)
    (d/'study').write_text(' '.join(str(t)for t in list(asdict(trial).values())[2:])+'\n')
    frozen=lambda:dict(**seed(pre,d),after=sha(d/'after'),taps=sha(d/'taps'),study=sha(d/'study'))
    ident=frozen()
    if solve:
        subprocess.run([pre/'recorder',d/'test.csv',d],check=True,timeout=900)
        require(frozen()==ident,'altered simulation inputs')
        row,=read(d/'limits.csv')
        print(i,trial.ref,trial.name,*[format(float(row[k]),'.6g')for k in ['run_us','first_off','joined_uC','blocked_uC','min_Y','errX','errY']],flush=True)
    return d,ident

if __name__=='__main__':
    run(Path(sys.argv[1]),0,Route(name='legacy',ref=0,mode=0,rSense=0.))
