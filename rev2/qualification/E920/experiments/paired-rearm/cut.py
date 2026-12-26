"""Time limits around true loss of source and a fresh U405 start."""
from dataclasses import dataclass,asdict,replace
from itertools import product
from pathlib import Path
import csv,sys,os
from contextlib import contextmanager
from overlay import (HERE,sim,require,read,write,sweep,seed)
from roll import cascade,sha
import starts,tap

@dataclass(frozen=True)
class Check:
    arm:str='pair'
    tag:str='life'
    dose:float=27.72
    amp:float=.500
    lag:float=0.
    R415:int=370
    phase:float=.5
    chatter:int=0
    late:int=0
    C:float=266.2
    style:str='hot'
    bulk:float=210.56
    reverse:float=.100
    count:int=1
    firmware:bool=False
    deadline:float=5.
    threshold:float=0.

def jobs():
    for arm,dose in product(('pair','base','solo','old'),(27.72,3.78*5.148)):
        for late in (0,1):
            yield Check(arm=arm,dose=dose,late=late,style='cold' if late else 'hot')
    for arm,delay,dose in product(('pair','upper','resist'),(425.,1000.),(27.72,3.78*5.148)):
        yield Check(arm=arm,dose=dose,lag=delay,amp=.525)
    for arm,r,bulk in product(('pair','upper'),(300,370),(376.,564.)):
        yield Check(arm=arm,R415=r,bulk=bulk,reverse=0.)
    for tag,late in product(('life','critical','aged','both'),(0,1)):
        yield Check(tag=tag,chatter=1,late=late,phase=0.,count=3,firmware=True,style='cold' if late else 'hot')
    for arm,limit in product(('pair','resist','esl','single'),(235.,266.2)):
        yield Check(arm=arm,C=limit,count=3,firmware=True,dose=4.1745*3.78)
    for v in (210.56,564.):
        for label,value in [('pair',.100),('stress',.100),('pair',0.),('stress2',.100)]:
            yield Check(arm=label,bulk=v,reverse=value,late=1,tag='both',R415=300)
    for label,lag in product(('pair','upper'),(0.,425.)):
        yield Check(arm=label,dose=5.148*3.78,lag=lag,R415=300,tag='life',C=264.592)

    for arm,lag,dose in product(('pair','upper'),(1300.,1499.),(27.72,3.78*5.148)):
        yield Check(arm=arm,dose=dose,lag=lag,amp=.525)
    for arm,late,tag in product(('pair','stress','solo'),(0,1),('life','both')):
        yield Check(arm=arm,tag=tag,dose=3.78*5.148,deadline=50.,threshold=4.125,
                    style='cold' if late else 'hot',late=late)
    for arm,late in product(('pair','stress'),(0,1)):
        yield Check(arm=arm,tag='both',dose=3.78*5.148,deadline=50.,threshold=4.125,
                    style='cold' if late else 'hot',late=late,reverse=0.)

PREVIOUS=starts.full

def observe(p,s):
    src=PREVIOUS(p,s)
    def add(a,b):
        nonlocal src
        require(src.count(a)==1,'instrument '+a)
        src=src.replace(a,b)
    add('static double holdOff,dumpPath,freewheel,backfeed;',
        'static double holdOff,dumpPath,freewheel,backfeed,gpsBudget,gpsMax,gpsLag;')
    add('after>>holdOff>>dumpPath>>freewheel>>backfeed','after>>holdOff>>dumpPath>>freewheel>>backfeed>>gpsBudget>>gpsMax>>gpsLag')
    add('double startupPeak=0.', '''double offY=99.,offX=99.,offRC=99.,offCharge=0.,retainedY=99.;
    double maxGPS=0.,post500=99.,current151=0.,gpsFull=0.,maxExcess=0.,rawDuty=0.;
    double loadMax=0.,postFull=99.,recharge=0.,lastCharge=0.,pinActive=99.;
    double startupPeak=0.''')
    add('double backup=gpsAge>0?.022606+c.backupExtra+(gpsAge<=gpsRamp?27.72/gpsRamp:0.):0;', '''
        const double standby=.022606+c.backupExtra;
        const double last=gpsLag+gpsBudget/(gpsMax-standby);
        const double dose=(gpsMax-standby)*max(0.,min(gpsAge,last)-max(gpsAge-T,gpsLag));
        if(!gpsAge)recharge=lastCharge=0.;
        recharge+=dose;
        if(dose>0.)lastCharge=gpsAge;
        double backup=gpsAge>0.?standby+dose/T:0.;
        maxGPS=max(maxGPS,backup);maxExcess=max(maxExcess,recharge);rawDuty=max(rawDuty,lastCharge);
    ''')
    add('if(gpsAge>=1500. && core && cpu)cAfter=min(cAfter,w.pin408);','''
        if(gpsAge>=1500. && core && cpu)cAfter=min(cAfter,w.pin408);
        if(gpsAge>=500. && core && cpu)post500=min(post500,w.pin408);
        if(gpsAge>last+2000. && core && cpu)postFull=min(postFull,w.pin408);
        if(core && cpu && gpsAge>0.) {
            pinActive=min(pinActive,w.pin408);
            if(gpsAge<3000.) {
                current151=max(current151,abs(w.ycurrent));
                gpsFull=max(gpsFull,measured);
                loadMax=max(loadMax,load+.0006*norm(w.X));
            }
        }
        if(!run && reset && idle3<=4200.+T+1.e-8) {
            offY=min(offY,w.Y);
            offX=min(offX,w.X);
            offRC=min(offRC,w.vy);
            offCharge+=h*pos(-w.ycurrent);
            if(idle3>=4190.)retainedY=min(retainedY,w.Y);
        }''')
    add('startload_A,startRaw_A,','offY,offX,offRC,offCharge,retainedY,maxGPS,post500,current151,gpsFull,maxExcess,rawDuty,loadMax,postFull,pinActive,startload_A,startRaw_A,')
    add("<<startupPeak<<','",'''<<offY<<','<<offX<<','<<offRC<<','<<offCharge<<','<<retainedY<<','<<maxGPS<<','<<post500<<','<<current151<<','<<gpsFull<<','<<maxExcess<<','<<rawDuty<<','<<loadMax<<','<<postFull<<','<<pinActive<<','<<startupPeak<<','''+"'")
    tap.instrument(add)
    add('static double holdOff,','static double runDelay,runTrip,holdOff,')
    add('>>gpsLag','>>gpsLag>>runDelay>>runTrip')
    add('run?runWait<5:', 'run?runWait<runDelay:')
    add('w.X<(c.late?4.50:4.38)', 'w.X<(runTrip>0.?runTrip:c.late?4.50:4.38)')
    return src

@contextmanager
def panel(t):
    original=starts.sweep
    starts.sweep=lambda *args:replace(original(*args),bulkY=t.bulk)
    starts.full=observe
    try:yield
    finally:
        starts.sweep=original
        starts.full=PREVIOUS

def stage(root,i,t,run):
    a=starts.Start(C=t.C,arm=t.arm,phase=t.phase,dip=.10 if t.late else 5.,
            style=t.style,loss=t.tag,r=t.R415,hold=t.reverse,late=t.late,load=.0043,
            attempts=t.count,fw=t.firmware)
    with panel(t):
        pre,d,q=starts.stage(root,i,a,run)
    row,=read(d/'test.csv')
    if t.chatter:
        row.update(chatter=1,glitch=1)
        q['changes'].update(chatter=1,glitch=1)
        write(d/'test.csv',[row])
    (d/'after').write_text(f'30 3.41 295 {t.reverse} {t.dose} {t.amp} {t.lag} {t.deadline} {t.threshold}')
    (d/'taps').write_text(tap.text(t.arm))
    return pre,d,q,a

def execute(root,i,t):
    pre,d,q,a=stage(root,i,t,True)
    before=seed(pre,d),sha(d/'after'),sha(d/'taps')
    r,=starts.recorder.solve(d.parent,pre/'recorder',[q])
    require((seed(pre,d),sha(d/'after'),sha(d/'taps'))==before,'cut inputs changed')
    raw,=starts.recorder.table('runs',d)
    rec=cascade(i,d,r,a)
    item=dict(index=i,**{'test_'+k:v for k,v in asdict(t).items()},
          **{k:raw[k]for k in tap.COLS},
          **{k:raw[k]for k in ('offY','offX','offRC','offCharge','retainedY','maxGPS','post500',
                  'current151','gpsFull','maxExcess','rawDuty','loadMax','postFull','pinActive',
                  'gps15_V','peak415_A','A2us415','minRegX','serviceFloor','activeFloor',
                  'GPS_peak','Three_at_RUN_return_V','max_shutdown3V3_V','maxKCL',
                  'reverse152_A','pre_CORE_violations','return_valid_us','return_fault_us','maxSense')},
          **{k:r[k]for k in ('demand_minX','demand_minY','startup_Y','inclusive128_A','peak151_A',
                 'strict_misses','electrical_screen','qualified_us','recovered','CPU_ms')},
          **{k:rec[k]for k in ('rises','timer_min_us','timer_max_us','latest_after_core_us')},
          conditional=starts.physical.decision(dict(r,**q['network'])))
    write(d.parent/'edge.csv',[item])
    print(i,t.tag,t.arm,t.dose,t.lag,item['offY'],item['gps15_V'],item['max_shutdown3V3_V'],
          item['inclusive128_A'],item['conditional'],flush=True)

def run(root,slot=0,workers=1,limit=None):
    os.environ['SD_JOBS']='1'
    for i,t in enumerate(jobs()):
        if limit is not None and i>=limit:break
        if i%workers==slot:execute(root/str(slot),i,t)

def collect(dest,root=None,workers=1):
    src='restores-HOLD.csv'
    seeds=[]
    summary=[]
    rows=read(HERE/src) if root is None else []
    for i,t in enumerate(jobs()):
        if root is None:
            pre,d,q,a=stage(dest/'cut',i,t,False)
            rec=rows[i]
        else:
            parent=root/str(i%workers)
            d=parent/str(i)/'0'
            with panel(t):
                _,pre,_=starts.setup(parent,starts.Start(arm=t.arm,loss=t.tag,r=t.R415,fw=t.firmware),False)
            rec,=read(d.parent/'edge.csv')
            extra,=starts.recorder.table('runs',d)
            for name in ['corrected_A','peak128_A','all128_A','write_probe_A','cycle_probe_A',
                         'startload_A','beforeShunt','startRail_V','GPS_valid_min','gps15_V']:
                rec[name]=extra[name]
            rows.append(rec)
        seeds.append(dict(index=i,**seed(pre,d),after_sha256=sha(d/'after'),taps_sha256=sha(d/'taps')))
        f=lambda k:float(rec[k])
        require(f('index')==i and f('maxKCL')<10. and f('rises')>=2 and
            abs(f('maxExcess')-t.dose)<1e-6 and abs(f('maxGPS')-t.amp)<1e-7 and
            f('retainedY')<10 and .1<f('rawDuty')-t.lag<100 and
            f('timer_min_us')>=11999.999 and f('timer_max_us')<=28002.274,'restore sample')
        for k,v in asdict(t).items():
            value=rec['test_'+k]
            require(value==str(v) if isinstance(v,(str,bool)) else abs(float(value)-v)<1.e-6,'cut '+k)
        net_gap=930.-1000.*max(f('inclusive128_A'),f('corrected_A'),f('gpsFull'),f('loadMax'))
        gps_gap=1000.*min(f('gps15_V')-4.62,f('postFull')-4.62,f('pinActive')-2.72)
        require(abs(f('inclusive128_A')-f('all128_A'))<1e-6,'shunt readback')
        summary.append(dict(index=i,arm=t.arm,tag=t.tag,C_uF=t.C,bulk=t.bulk,lag_us=t.lag,dose_uC=t.dose,
                run_delay_us=t.deadline,x_trip_V=t.threshold,installed_ohm=t.R415*.01,upper_A=t.amp,history=t.chatter,reverse_A=t.reverse,
                hold_ms=.001*f('rawDuty'),standby_mA=24.106,ideal_last_us=t.lag+t.dose/(t.amp-.024106),
                overall_mA=net_gap,gps_margin_mV=gps_gap,prior=rec['conditional'],
                guard=(rec['conditional']=='True' and gps_gap>0. and net_gap>=0.
                       and f('offY')>=2.738 and f('max_shutdown3V3_V')<=.10 and f('Three_at_RUN_return_V')<=.10),
                recharge_mA=930.-1000.*max(f('gpsFull'),f('loadMax')),
                raw_V=f('offY'),Y_4200_mV=1000.*(f('retainedY')-2.738),
                Y_margin_mV=1000.*(f('offY')-2.738),V3_margin_mV=1000.*(.1-f('max_shutdown3V3_V')),
                gps_after_V=f('gps15_V'),min_gps_V=f('pinActive'),late_after_V=f('postFull'),
                last_run_V=f('Three_at_RUN_return_V'),reverse_uC=f('offCharge')))
    require(len(rows)==len(summary),'cut count')
    write(dest/src,rows)
    write(dest/'restore-witness-HOLD.csv',seeds)
    write(dest/'shutoff-HOLD.csv',summary)
    tap.projected(rows,dest)
    return summary

if __name__=='__main__':run(Path(sys.argv[1]),*map(int,sys.argv[2:]))
