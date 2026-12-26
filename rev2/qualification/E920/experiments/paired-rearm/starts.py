"""Clean starts and reapplication using the same load and discharge controllers."""
from overlay import sim,Path,require,read,write,deck,seed,instrument,sweep,replace,product,sys,os
from dataclasses import dataclass,asdict
import input_recovery
import input_samples
import input_tps
import physical
import recorder

@dataclass(frozen=True)
class Start:
    C:float=266.20
    style:str='hot'
    f:float=570.
    fp:float=.44
    line:float=16.
    arm:str='pair'
    loss:str='life'
    r:int=300
    phase:float=.5
    dip:float=0.
    late:int=0
    hold:float=.0
    attempts:int=1
    load:float=.0043
    ns:float=25.
    fw:bool=False

def jobs():
    for style,c in product(('hot','fast','quarter','flat'),(266.2,235.,264.592)):
        yield Start(c,style)
    for style,c in product(('hot','fast','cold'),(266.2,235.,264.592)):
        yield Start(c,style,f=1090.,fp=.56,line=8.,phase=0.,late=int(style=='cold'))
    for style,dip,f in product(('hot','flat','cold'),(.10,5.),(570.,1090.)):
        yield Start(style=style,f=f,dip=dip,late=int(style=='cold'),hold=.100,r=370)
    for style,variant in product(('hot','fast'),('old','solo','base','pair','fine','single','esl','resist','upper')):
        yield Start(style=style,arm=variant,attempts=3,fw=True,load=.003)
    for style,tag in product(('hot','fast','quarter'),('critical','aged','both')):
        yield Start(style=style,loss=tag)
    for style,step in product(('hot','fast'),(15.,7.5)):
        yield Start(style=style,ns=step)

    # The fitted passive and current range are kept separate from the slope
    # pressure. In particular, do not use a forced slope to claim IC ratings.
    for style,t in product(('flat','hot','quarter'),(1.50,1.55,1.575,1.60,1.65,1.75)):
        if (style,t)!=('flat',1.5):
            yield Start(style=style+'@'+str(t))
    for n in (10.33,10.47,11.,12.):
        for temp in ('hot','cold'):
            yield Start(style=temp+'+'+str(n),late=int(temp=='cold'))
    for tag,f,step in product(('life','critical','aged'),(570.,1090.),(1.50,1.65)):
        for phase in (.0,.75):
            yield Start(style='flat@'+str(step),phase=phase,f=f,loss=tag)
    for p in (9.8,9.9,10.):
        for tag in ('life','critical'):
            yield Start(style='flat@'+str(1.5*p/9.4),loss=tag)
    for tag in ('life','critical','aged'):
        for slope in ('fast','flat@1.6','flat@1.65'):
            yield Start(style=slope,loss=tag,load=.003,attempts=3,fw=True)
    for step in (15.,7.5):
        for slope in ('flat@1.575','flat@1.6','flat@1.65'):
            yield Start(style=slope,ns=step)
    for fit in ('hot','flat','quarter'):
        for arm in ('base','pair','old','solo'):
            yield Start(C=266.2 if arm in ('base','pair') else 235.,style=fit,
                        dip=5.,arm=arm,hold=.100,r=370,attempts=3,fw=True)
    for fit in ('excess','aggressive'):
        for cap in (235.,266.2):
            yield Start(C=cap,style=fit)

def profile(style):
    return ('flat' if style=='fast' else style.split('@')[0].split('+')[0])

def timing(n,high):
    # A 330/470 pF part here is an additional separately toleranced capacitor.
    if n in (10.33,10.47):
        return (10.6 if high else 9.4)+(n-10.)*(1.02 if high else .98)
    return n*(1.06 if high else .94)

def full(p,s):
    # The junction solver remains installed at all steps. No forced PG gap
    # during this separate uninterrupted startup or commanded source cut.
    before=input_recovery.instrument
    try:
        input_recovery.instrument=lambda p,_:instrument(p,s)
        program=input_recovery.harness(p,None)
    finally:input_recovery.instrument=before
    def change(a,b):
        nonlocal program
        require(program.count(a)==1,'start instrumentation '+a)
        program=program.replace(a,b)
    change('ripple.read(argv[2]); branch.read(argv[2]);','ripple.read(argv[2]); branch.read(argv[2]); branch.at=branch.stimuli.size();')
    change('if(child || attempt<0)return;', 'if(at==stimuli.size() || child || attempt<0)return;')
    change('double peakCharge=0,','''double startupPeak=0.,startupRaw=0.,startupX=1e3, startupSpare=1e3, corrected=0., cAfter=1.e3;
    double peakCharge=0,''')
    change('beforeShunt=max(beforeShunt,measured);','''beforeShunt=max(beforeShunt,measured);
                    startupRaw=max(startupRaw,abs(shunt));
                    startupPeak=max(startupPeak,load+.0006*norm(w.X));
                    startupX=min(startupX,w.X);
                    startupSpare=min(startupSpare,min(min({w.P,w.A,w.S,w.T})-4.9005,5.0995-max({w.P,w.A,w.S,w.T})));''')
    change('if(gpsAge>2000. && core && cpu){','''if(gpsAge>=1500. && core && cpu)cAfter=min(cAfter,w.pin408);
                if(settling || resumed || writing || sequence)
                    corrected=max(corrected,load+.0006*norm(w.X));
                if(gpsAge>2000. && core && cpu){''')
    change('gateExit,pgAge,doneAge,peakCharge3,','gateExit,pgAge,doneAge,startload_A,startRaw_A,startX_V,startRail_V,corrected_A,gps15_V,peakCharge3,')
    change("<<peakCharge3<<','","<<startupPeak<<','<<startupRaw<<','<<startupX<<','<<startupSpare<<','<<corrected<<','<<cAfter<<','<<peakCharge3<<','")
    return program

def setup(root,a,cpp):
    s=replace(sweep(a.arm,a.loss,a.r),timing='firmware' if a.fw else 'legacy',logic=a.load)
    pre=root/s.timing
    old=sim.instrument
    try:
        sim.instrument=full
        prefix=sim.prepare(s,pre,cpp)
    finally:sim.instrument=old
    return s,prefix,sim.input_tps.ports(prefix,s.foil)

def stage(root,i,a,cpp=True):
    s,prefix,p=setup(root,a,cpp)
    parent=root/str(i)
    parent.mkdir(exist_ok=False)
    d=parent/'0'
    case=('1V8',True,a.phase,a.line,a.f,'resonant',3.,a.ns,'none')
    with input_tps.alarm(input_tps.LEGS):
        q,w=input_tps.build(p,d,case,profile(a.style),a.C,a.late,a.fp)
    (d/'after').write_text(f'30 3.41 295 {a.hold}')
    # 1.50 ms is a slope challenge, not an inferred C153 value.
    if a.style=='fast' or '@' in a.style or '+' in a.style:
        t=(d/'tps').read_text().split()
        if '+' in a.style:
            t[0]=str(timing(float(a.style.split('+')[1]),profile(a.style)=='cold'))
        else:
            duration=1.50 if a.style=='fast' else float(a.style.split('@')[1])
            t[0]=str(duration*float(t[1])/float(t[2]))
        (d/'tps').write_text(' '.join(t))
    if a.fw:
        q['wait']=112
        x,y,_,z=(d/'charge').read_text().split()
        (d/'charge').write_text(f'{x} {y} 636000 {z}')
    controls=(d/'feed').read_text().split()
    controls[-1]=str(s.leakage)
    (d/'feed').write_text(' '.join(controls))
    q['changes'].update(dip_V=a.dip,digital_duty=s.duty,loop_factor=s.gain,L_uH=s.L121)
    q['network'].update(yu=s.bulkY,yy=s.ycer,cap175=s.c175,ye=s.esrY,logicExtra=s.logic,
                         backupExtra=s.quiescent-.022606)
    q['attempts']=a.attempts
    q['branch409']=True
    totals,text=deck(s,p)
    (d/'paths').write_text(text)
    for key,val in [('rxy','dx_mOhm'),('gpsR','gps_mOhm'),('xe','um_mOhm'),('anaR','ana_mOhm')]:
        q['network'][key]+=totals[val]*.001
    with (d/'plan').open('w') as f:
        print(s.R415,s.C408,s.C411,s.ESR408,s.ESR411,s.L411,s.quiescent,s.triangle,file=f)
        print('0 0 0 0 0 0 0 0 0',file=f)
    with (sim.BUCK/'stimuli.csv').open()as f:
        row=next(v for v in sim.csv.DictReader(f) if v['case']==q['source'])
    row.update(q['changes'],study=str(q['attempts'])+q['mode'],sd_edge=q['edge']*q['ct']*(1-q['tol']*.01),
              settle=q['wait']*1000,defer=q['defer']*.001,fast=q['fast'],card=q['card'])
    row.update(q['network'])
    write(d/'test.csv',[row])
    return prefix,d,q

def simulate(root,i,a):
    pre,d,q=stage(root,i,a)
    before=seed(pre,d)
    r,=recorder.solve(d.parent,pre/'recorder',[q])
    require(seed(pre,d)==before,'start witness changed')
    info=recorder.table('runs',d)[0]
    additional=input_samples.measurements(d,r)
    extra={k:float(info[k]) for k in ['startload_A','startRaw_A','startX_V','startRail_V','corrected_A','gps15_V']}
    result=dict(index=i,**{'setup_'+k:v for k,v in asdict(a).items()},**additional,**r,**extra,
                conditional=physical.decision(dict(r,**q['network'])))
    result.update(loaded_spare_mA=930.-1000.*max(float(r['inclusive128_A']),extra['corrected_A']),
                  start_spare_mA=930.-1000.*max(additional['beforeShunt'],extra['startload_A']))
    write(d.parent/'launch.csv',[result])
    print('start',i,a.style,a.C,a.arm,a.loss,a.f,result['start_spare_mA'],
          result['loaded_spare_mA'],result['startup_Y'],result['conditional'],flush=True)

def run(root,start=0,end=None):
    os.environ['SD_JOBS']='1'
    for i,a in enumerate(jobs()):
        if i>=start and (end is None or i<end):simulate(root,i,a)

if __name__=='__main__':run(Path(sys.argv[1]),*map(int,sys.argv[2:]))
