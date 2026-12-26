"""Private, non-mutating 256 screens for a PG-only interruption in a card ramp."""
from __future__ import annotations

import csv, hashlib
from dataclasses import dataclass, asdict
from itertools import product
from math import exp
from pathlib import Path
import os, sys, subprocess, shutil
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUCK = ROOT/'buck'
sys.path.insert(0,str(BUCK))
import input_ft, input_tps, input_launch, recorder
from inlet import write, require

LABELS = ('idx start_us previous_V shunt_A peak_us winding_A min_A old_A corrected_A '
          'demand_us X_V Y_V Ymax_V band_V local_V recovered_V sensor_V gnss_V '
          'peak415_A peak151_A peak175_A e128_uJ e151_uJ e175_uJ e415_uJ '
          'delivered_uC SD_uC actual_hold_us error_A avg_A span_us pulses shorts unmatched analog_V raw_A off_us cuts floors blocks pre_X pre_Y PG415_V late_V done_V last_low_us').split()

def instrument(p,s):
    code = input_tps.instrument(p,recorder.harness)
    def edit(old, new):
        nonlocal code
        require(code.count(old)==1,'one insertion '+old)
        code = code.replace(old,new)
    # All trigger times are in microseconds. Keep the controller's internal
    # convergence and fast-forward tests before the selected trigger.
    # Integrate a zero-mean triangular component using the same exact
    # aperture coordinate as the inherited 2 ns high-side transitions.
    edit('return (.655+logicExtra)*((prim(a+h*F)-prim(a))/(h*F)-d);','''
        auto rippleP=[&](double u){
            double x=prim(u-floor(u)); return .5*branch.triangle*x*(x/d-1.);
        };
        return (.655+logicExtra)*((prim(a+h*F)-prim(a))/(h*F)-d)
               +(rippleP(a+h*F)-rippleP(a))/(h*F);''')
    edit('ripple.read(argv[2]);','ripple.read(argv[2]); branch.read(argv[2]);')
    edit('w.l411=c.late?.016:.002;', '''w.l411=branch.l411;
    w.r408=branch.r415; w.cap408=branch.c408;w.cap411=branch.c411;
    w.esr408=branch.e408; w.esr411=branch.e411;''')
    edit('bool settling=socket && (since<c.wait || loaded);','''bool settling=socket && (since<c.wait || loaded);
        if(settling && since>=0.)branch.open(attempt,lastOn,t,T,w.pin408,c.card,
                                            latency,c.edge_us,c.logicExtra,c.wait);''')
    edit('if(c.fast && tick%interval==0){','if(!branch.child && c.fast && tick%interval==0){')
    edit('double tag=boundary>0?t+boundary:-1;', '''if(settling && branch.at<branch.stimuli.size() &&
               attempt==branch.stimuli[branch.at].attempt)
                boundary=min(boundary,branch.stimuli[branch.at].age-since);
            double tag=boundary>0?t+boundary:-1;''')
    edit('                w.step((il+next)/2','''                if(branch.child){
                    if(!settling||!core||!pg||!run||!cpu||!on||!iso||!present||w.Y<3.50)
                        throw runtime_error("loss of qualified prehistory");
                    branch.demand_step(c,t+subtime,h,backup,digitalSocket,digitalLoad,w.i408);
                }
                w.step((il+next)/2''')
    edit('double measured=abs(shunt)+pos(w.S)/w.dividerR;','''double measured=abs(shunt)+pos(w.S)/w.dividerR;
                if(branch.child){
                    Events& a=branch;
                    a.cycle+=h*measured;
                    const double now=t+subtime,dt=clamp(now-a.start,0.,h);
                    if(dt>0.){
                        if(measured>a.high){a.high=measured;a.highTime=now-a.start;}
                        if(!a.startingX){a.startingX=w.X;a.startingY=w.Y;}
                        a.raw128=max(a.raw128,abs(shunt));a.analog=min(a.analog,w.va2);
                        a.winding=max(a.winding,abs(il));a.low=min(a.low,shunt);
                        a.oldLoad=max(a.oldLoad,load);
                        double all=load+.0006*norm(w.X);
                        if(all>a.demand){a.demand=all;a.demandTime=now-a.start;}
                        a.minX=min(a.minX,w.X);a.minY=min(a.minY,w.Y);a.maxY=max(a.maxY,w.Y);
                        a.guard=min(a.guard,min(min({w.P,w.A,w.S,w.T})-4.9005,
                                                5.0995-max({w.P,w.A,w.S,w.T})));
                        a.pin=min(a.pin,w.pin408);
                        if(now>=a.start+a.spec.gap){
                            a.pg415=min(a.pg415,w.pin408);
                            if(w.pin408<4.60)a.lastbelow=now-a.start-a.spec.gap;
                        }
                        if(now>=a.start+a.spec.gap+2000.)a.lateV=min(a.lateV,w.pin408);
                        if(now>=a.ending+2000.)a.doneV=min(a.doneV,w.pin408);
                        if(now>=a.start+a.spec.gap+1500.)a.restored=min(a.restored,w.pin408);
                        a.um=min(a.um,w.u1401);a.gnss=min(a.gnss,w.vg);
                        a.peak415=max(a.peak415,abs(w.actual415));
                        a.peak151=max(a.peak151,abs(w.ycurrent));a.peak175=max(a.peak175,abs(w.i175));
                        a.e128+=dt*shunt*shunt*.04324;
                        a.e151+=dt*w.ycurrent*w.ycurrent*.159;
                        a.e175+=dt*w.i175*w.i175*.035;
                        a.loss+=dt*w.actual415*w.actual415*a.r415;
                        a.residual=max(a.residual,w.err);
                    }
                }''')
    edit('        recent=T;','''        if(branch.child){
            branch.off=offSpare;branch.cuts=cuts;branch.floors=floors;branch.blocks=skips;
            branch.maxCycle=max(branch.maxCycle,branch.cycle/T);branch.cycle=0.;
            if(t+T>=branch.ceiling)branch.write(t+T,pulses,shorts,ripple.outliers);
        }
        recent=T;''')
    if s.timing=='firmware':
        edit('attempt==0?180000.:530000.', 'attempt==0?184000.:534000.')
    if s.amplitude:
        # Charge has the same unfiltered edge as paid digital demand.
        # The additional AC term stays present after cut as a stress.
        edit('return (.655+logicExtra)*((prim(a+h*F)',f'return (.655+logicExtra+{s.amplitude})*((prim(a+h*F)')
    code=(HERE/'branch.hpp').read_text()+'\n'+code
    if s.rms:
        edit('double injected=0,','double peak162=0, rms162=0, t162=0, injected=0,')
        edit('a.e128+=dt*shunt*shunt*.04324;', '''a.e128+=dt*shunt*shunt*.04324;
                        double i=w.currents[2];a.peak162=max(a.peak162,abs(i));
                        a.rms162+=i*i*dt; a.t162+=dt;''')
        edit('pg415,lateV,doneV,lastbelow}', 'pg415,lateV,doneV,lastbelow,peak162,sqrt(rms162/t162),t162}')
    return code

@dataclass(frozen=True)
class Sweep:
    name:str='service'
    width:int=80
    foil:str='hot'
    phase:float=.5
    source:float=16.
    primary:float=.44
    secondary:float=570.
    duty:float=.55
    logic:float=.003
    step_ns:float=10.
    quiescent:float=.024106
    R415:float=3.
    C408:float=7.70
    C411:float=7.70
    ESR408:float=.002
    ESR411:float=.002
    L411:float=.002
    duration:float=6909.
    esrY:float=.08
    bulkY:float=376.
    triangle:float=0.
    cold:bool=False
    hi:bool=True
    style:str='matrix'
    yref:float=4.67
    xref:float=4.65
    timing:str='legacy'
    gain:float=.8
    eff:float=.80
    xcap:float=6.65
    c175:float=7.7
    ycer:float=7.777
    L121:float=14.08
    amplitude:float=0.
    local_stack:int=0
    leakage:float=.00047
    rms:bool=False

def limit(gap,lag,cap,level):
    R=163.8
    low=(level-.4*3.83/R+.00001*R)*exp(-(gap+lag)/(R*cap))-.00001*R
    return min(27.72,cap*(3.78-max(0.,low)))

FAST=6656.852
CAPS=(7.332,5.148,4.992,3.432)

def trials(s):
    items=[]
    def add(age,hold,gap,lag,cap=7.332,pre=3.42,peak=.50,*,attempt=0,kind='ordinary',full=False,extra=0.,wide=False):
        amp=peak-s.quiescent
        charge=27.72 if full else limit(gap,lag,cap,pre)+extra
        inspect=max(hold,gap+lag+charge/amp)+(2010. if wide else 86.)
        items.append((attempt,age,hold,gap,lag,charge,amp,inspect,cap,pre,kind))
    if s.style=='guard':
        for ph in range(10):
            age=16100.+ph/s.primary+(ph%4)*.13
            for lag in (0.,6.,10.,13.,16.,20.,25.,40.):
                gap=.4
                for c in (7.332,5.148):
                    q=c*(3.78-3.42+.4*3.83/163.8)+(3.42/163.8+.000010)*(lag+gap)
                    add(age,25.,gap,lag,c,extra=q-limit(gap,lag,c,3.42),kind='integral')
                for pre in (3.58,3.68,3.74,3.78):
                    add(age,25.,gap,lag,pre=pre,kind='nearby')
            for hold in (5.,10.,15.,20.):
                add(age,hold,.4,max(0.,hold-12.),kind='early')
            for gap,lag in ((.4,25.),(25.,0.),(.4,10.)):
                add(age,25.,gap,lag,full=True,kind='empty')
    elif s.style=='matrix':
        for ph in range(12):
            age=16100.+ph/s.primary
            for hold,gap,lag in product((10.,15.,20.,25.),(.4,5.),(0.,5.,10.,15.)):
                add(age,hold,gap,lag)
            for cap,lag in product(CAPS[1:],(0.,5.,10.,15.)):
                add(age,25.,.4,lag,cap,kind='smaller')
            for pre in (3.58,3.68,3.78):
                add(age,25.,.4,10.,pre=pre,kind='voltage')
            for gap,lag in ((.40,25.),(.40,50.),(10.,0.),(10.,10.),(25.,0.),(50.,10.)):
                add(age,25.,gap,lag,kind='late')
        for age in (10401.,13600.,16100.,16980.,17268.,17390.,25000.):
            for jitter in (0.,.5,1.,1.5):
                add(age+jitter,25.,.4,10.,kind='position')
        for age in (16100.,16113.63636363636):
            for gap,lag in ((.4,10.),(.4,50.),(15.,5.),(100.,25.),(1000.,425.)):
                add(age,25.,gap,lag,kind='suffix',wide=True)
            for hold,lag in ((25.,0.),(35.,13.),(75.,20.),(2000.,0.)):
                add(age,hold,.4,lag,kind='empty',full=True,wide=True)
            for peak in (.124106,.301306,.524106,.525):
                add(age,25.,.4,10.,peak=peak,kind='amplitude')
    elif s.style in ('ratio','span','retry','corner'):
        count={'ratio':12,'span':44,'retry':6,'corner':8}[s.style]
        for ph in range(count):
            age=16100.+ph/s.primary+(ph%4)*.08
            if s.style=='retry':
                for attempt,lag in product((0,1,2),(0.,10.,15.,26.)):
                    add(age,25.,.4,lag,attempt=attempt,kind='retry')
                continue
            for hold,gap,lag in product((25.,),(.4,),(0.,4.,8.,11.,13.,15.,17.,20.,25.,30.)):
                add(age,hold,gap,lag,kind='timing')
            for hold,lag in ((2.2,0.),(5.,0.),(10.,0.),(10.,4.),(15.,5.),(20.,8.)):
                add(age,hold,.4,lag,kind='early')
            for cap,lag in product(CAPS[1:],(8.,13.,15.)):
                add(age,25.,.4,lag,cap,kind='smaller')
            for pre in (3.58,3.68,3.74,3.78):
                add(age,25.,.4,13.,pre=pre,kind='voltage')
            if s.style=='corner':continue
            for start in (.4,1.,2.,4.,6.,8.,10.,12.,14.,16.,18.,20.,23.,25.):
                add(age,25.,start,0.,kind='gap')
            for gap,lag in ((1.,10.),(3.,8.),(5.,6.),(.4,8.),(.4,12.)):
                add(age,25.,gap,lag,extra=limit(gap+1./s.primary,lag,7.332,3.42)-limit(gap,lag,7.332,3.42),kind='period')
            for peak,lag in product((.124106,.301306,.525),(0.,10.,15.,25.)):
                add(age,25.,.4,lag,peak=peak,kind='amplitude')
        if s.style=='ratio':
            for age in (10600.,14300.,16100.,16113.,17200.,25000.):
                for hold,lag in ((25.,25.),(25.,50.),(25.,250.),(25.,425.)):
                    add(age,hold,.4,lag,kind='delayed',wide=True)
    else:
        for ph in range(8):
            age=16100.+ph/s.primary
            for hold,gap,lag in product((10.,20.,25.),(.4,),(0.,6.,10.,13.)):
                add(age,hold,gap,lag)
            for cap,lag in product(CAPS[1:],(6.,10.)):
                add(age,25.,.4,lag,cap,kind='smaller')
    for i,item in enumerate(sorted(items)): yield (i,*item)

def prepare(s,scratch,compile_cpp=True):
    root=scratch/(f'{s.width}-{s.foil}-{s.timing}-{s.amplitude}' + ('-rms' if s.rms else ''))
    root.mkdir(exist_ok=True,parents=True)
    if not (root/'recorder' if compile_cpp else root/'test.cpp').exists():
        for key in ['native','terminals','returns']:
            shutil.copyfile(BUCK/(('pwm80' if s.width==80 else 'pwm')+f'-{key}-HOLD.csv'),root/f'pwm-{key}-HOLD.csv')
        p=input_tps.ports(root,s.foil)
        path=root/'test.cpp'
        path.write_text(instrument(p,s))
        if not compile_cpp:return root
        subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off',
                        '-Wall','-Wextra','-Werror',path,'-o',root/'recorder'],check=True)
    return root

def build(s,scratch,compile_cpp=True):
    prefix=prepare(s,scratch,compile_cpp)
    p=input_tps.ports(prefix,s.foil)
    d=scratch/s.name/'0'
    d.parent.mkdir(parents=True)
    input_launch.PROFILES.update(input_ft.TESTS)
    case=('ftRetry',s.hi,s.phase,s.source,s.secondary,'resonant',3.,10.,'none')
    with input_tps.alarm(input_tps.LEGS):
        q,_=input_tps.build(p,d,case,'hot',233.392,0,s.primary)
    controls=(d/'feed').read_text().split()
    require(controls==['2','0.0','0.0','0.001','0.00047'],'nominal leakage')
    controls[-1]=str(s.leakage)
    (d/'feed').write_text(' '.join(controls))
    q['changes'].update(maxstep_us=s.step_ns*.001,digital_duty=s.duty,loop_factor=s.gain,L_uH=s.L121)
    q['network'].update(xv=s.xref,yv=s.yref,eff=s.eff,xu=s.xcap,cap175=s.c175,yy=s.ycer)
    q['changes'].update(stacked_local=s.local_stack)
    if s.timing=='firmware':
        q['wait']=112
        a,b,_,z=(d/'charge').read_text().split()
        (d/'charge').write_text(f'{a} {b} 636000 {z}')
    q['network'].update(yu=s.bulkY,ye=s.esrY,logicExtra=s.logic,backupExtra=s.quiescent-.022606)
    if s.cold:
        q['changes'].update(divider_extreme=1,L_uH=26.4)
    with (BUCK/'stimuli.csv').open() as f:
        row=next(r for r in csv.DictReader(f) if r['case']==q['source'])
    row.update(q['changes'])
    row['study']=str(q['attempts'])+q['mode']
    row.update(sd_edge=s.duration,settle=q['wait']*1000,defer=q['defer']*.001,
               fast=q['fast'],card=q['card'])
    row.update(q['network'])
    write(d/'test.csv',[row])
    items=list(trials(s))
    with (d/'plan').open('w')as f:
        print(s.R415,s.C408,s.C411,s.ESR408,s.ESR411,s.L411,s.quiescent,s.triangle,file=f)
        for v in items:print(*v[:9],file=f)
    return prefix,d,items

def seed(prefix,d):
    def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
    data=dict(cpp_sha256=sha(prefix/'test.cpp'))
    for k in ('test.csv','plan','charge','feed','kernel.bin','pre','tps'):
        data[k.split('.')[0]+'_sha256']=sha(d/k)
    return data

def simulate(s,scratch):
    prefix,d,items=build(s,scratch)
    subprocess.run([prefix/'recorder',d/'test.csv',d],check=True,timeout=900)
    with (d/'measure').open() as f:
        labels=LABELS+(['peak162_A','rms162_A','t162_us'] if s.rms else [])
        out=[dict(zip(labels,map(float,v),strict=True))for v in csv.reader(f)]
    for i,(raw,r) in enumerate(zip(items,out,strict=True)):
        require(raw[0]==r['idx']==i,'sequence')
        require(abs(r['delivered_uC']-raw[6])<1e-6,'pulse')
        require(abs(r['actual_hold_us']-raw[3])<1e-6,'hold')
        require(r['error_A']<1e-8,'KCL')
        r.update(zip('attempt age_us hold_us gap_us lag_us injection_uC extra_A inspect_us C409_uF pre_ldo_V path'.split(),raw[1:],strict=True))
        r.update(physical_mA=1000*(.93-r['raw_A']),charge_mA=3.46*34.788*1000/s.duration)
        r.update(spare_mA=(.93-r['shunt_A'])*1000,name=s.name)
    write(d.parent/'out.csv',out)
    print(s.name,len(out),min(r['spare_mA'] for r in out),max(r['corrected_A']for r in out),
          min(r['X_V']for r in out),min(r['Y_V']for r in out),flush=True)
    return out
