"""Challenge Y clock current, startup pulse transients and warning race."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import csv
import os
import subprocess
from pathlib import Path
import sys

from inlet import HERE,require,write
import physical
import recorder
import collapse
from input_launch import build,overlay
from input_network import ports
from input_coupled import put,read_stats,timing
from input_check import read

LOCK=620.34739454


def prelock(program,falling=False):
    def edit(a,b):
        nonlocal program
        require(program.count(a)==1,'prelock anchor '+a)
        program=program.replace(a,b)
    edit('static int tracker;', '''static int tracker;
static double earlyK,lateK,widthK,clockStart,peakY,firstYExit,firstClockExit;
static int startupWave;''')
    edit('    ifstream config(string(argv[2])+"/feed");', '''    ifstream config(string(argv[2])+"/feed");
    ifstream pre(string(argv[2])+"/pre");
    if(!(pre>>earlyK>>lateK>>widthK>>startupWave))throw runtime_error("prelock");''')
    edit('double worker=-1;', '''clockStart=-1;peakY=0.;firstYExit=-1;firstClockExit=-1;
    double enableClock=0.,powerAge=0.,firstCross=-1.,clockMax=0.;
    double beforeShunt=0.,beforePeak=0.,beforeFloor=100.;
    double chargingShunt=0.,chargingFloor=100.,idleShunt=0.,idleFloor=100.,postMax=0.;
    double worker=-1;''')
    edit('        if(core)clockFloor=min(clockFloor,vclock);', '''        if(vclock<2.25)powerAge=0.;else powerAge+=T;
        if(vclock>=2.25&&firstCross<0)firstCross=t;
        if(run){
            clockFloor=min(clockFloor,vclock);
            if(clockStart<0){clockStart=t;enableClock=powerAge;}
            clockMax=max(clockMax,vclock);
        }
        peakY=max(w.Y,peakY);
        const bool sequence=run && runtime3>delay3 && runtime3<=delay3+lateK;
        const double pulseFreq=runtime3<widthK?earlyK:c.pwm;
        const double startupDuty=clamp(three/max(3.5,w.Y),.12,.90);
        const double startOut=.250+c.logicExtra+charge;
        const double Fstart=pulseFreq*.001;
        // Exact mean of an unfiltered rectangular pulse train in each
        // substep, excluding the DC current already present in iy.
        auto startIntegral=[&](double u){
            double i=floor(u);
            return min(startupDuty,u-i)+i*startupDuty;
        };''')
    edit('                w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad,h,imax,imin);',
          '''                if(sequence&&startupWave){
                    const double a=fmod((t+subtime)*Fstart+c.phase,1.);
                    digitalLoad+=startOut*((startIntegral(a+Fstart*h)-startIntegral(a))/(Fstart*h)
                        -startupDuty);
                }
                w.step((il+next)/2,sensorLoad+.0006*norm(w.X),digitalLoad,h,imax,imin);''')
    edit('                measuredHigh=max(measuredHigh,measured);', '''                if(sequence){
                    beforeShunt=max(beforeShunt,measured);
                    beforePeak=max(beforePeak,abs(il));
                    beforeFloor=min(beforeFloor,w.Y);
                    if(charge>0.){
                        chargingShunt=max(chargingShunt,measured);
                        chargingFloor=min(chargingFloor,w.Y);
                    }else{
                        idleShunt=max(idleShunt,measured);
                        idleFloor=min(idleFloor,w.Y);
                        postMax=max(postMax,w.Y);
                    }
                }
                measuredHigh=max(measuredHigh,measured);''')
    edit('gateExit,termination','gateExit,enableClock,firstCross,clockStart,clockMax,beforeShunt,beforePeak,beforeFloor,chargingShunt,chargingFloor,idleShunt,idleFloor,postMax,termination')
    edit("<<gateExit<<','<<","<<gateExit<<','<<enableClock<<','<<firstCross<<','<<clockStart<<','<<clockMax<<','<<beforeShunt<<','<<beforePeak<<','<<beforeFloor<<','<<chargingShunt<<','<<chargingFloor<<','<<idleShunt<<','<<idleFloor<<','<<postMax<<','<<")
    if falling:
        program=collapse.instrument(program)
        edit('        if(ageLoss>=0&&!core&&firstCore<0)firstCore=ageLoss;', '''        if(ageLoss>=0&&!core&&firstCore<0)firstCore=ageLoss;
        if(ageLoss>=0&&w.Y<4.70&&firstYExit<0)firstYExit=ageLoss;
        if(ageLoss>=0&&vclock<2.25&&firstClockExit<0)firstClockExit=ageLoss;''')
        edit("<<firstX<<'\\n';", "<<firstX<<' '<<firstYExit<<' '<<firstClockExit<<' '<<clockFloor<<' '<<peakY<<'\\n';")
    return program


def sequences(deep=False):
    # Check 560 / 560 alignment and free-running starts, with the
    # external clock model in use on every row after the handoff.
    for line,initial,late,phase in product((8.,16.),(490.,775.),(0,1),(0.,.5)):
        feed='series'if late else'thin'
        final=690. if phase else 560.
        yield line,initial,final,phase,feed,late,11000.,11000.,1,25.,0
        if not late:
            yield line,initial,LOCK,phase,feed,late,11000.,5000.,1,25.,0
            yield line,initial,LOCK,phase,feed,late,11000.,5000.,0,25.,0
    if not deep:return
    for start,late,phase in product((490.,775.),(0,1),(0.,.25,.5,.75)):
        yield 16.,start,560.,phase,'lowR'if late else'highR',late,11000.,5000.,1,10.,0
    for vin,freq,late in product((8.,16.),(490.,775.),(0,1)):
        yield vin,freq,LOCK,.5,'series',late,11000.,11000.,1,25.,1


def build_case(p,folder,test):
    line,f0,f,phase,feed,late,t1,tr,pulse,dt,maximum=test
    case=('1V8',True,phase,line,f,'resonant',3.,dt,feed)
    q,meta,load,charge=build(p,case)
    if maximum:q['network'].update(yu=564.,yy=34.6632,cap175=34.32)
    q['changes']['late']=late
    meta.update(initial_kHz=f0,target_kHz=f,phase_init=phase,late=late,
                pulse_until_us=t1,lock_us=tr,added_ripple=pulse,max_storage=maximum)
    put(folder,meta['AC'],.35,round(q['changes']['fs_MHz']*1000),meta['edge_ns'],0.,1,16384)
    for name,vals in [('feed',load),('charge',charge),('pre',(f0,t1,tr,pulse))]:
        (folder/name).write_text(' '.join(map(str,vals)))
    return q,meta


def startup(dest,folder,deep):
    p=ports(dest,'hot')
    base=recorder.harness
    jobs=[];out=[]
    for i,test in enumerate(sequences(deep)):
        q,r=build_case(p,folder/str(i),test)
        jobs.append(q)
        out.append(r)
    try:
        recorder.harness=lambda:prelock(overlay(p,base))
        results=physical.solve(folder,jobs)
    finally:
        recorder.harness=base
    for i,(r,row) in enumerate(zip(out,results,strict=True)):
        d=folder/str(i)
        raw=recorder.table('runs',d)[0]
        for k in ('vclock','feedPeak','gateExit','enableClock','firstCross','clockStart',
                  'clockMax','beforeShunt','beforePeak','beforeFloor','oilWait_us','oilPeak_A',
                  'chargingShunt','chargingFloor','idleShunt','idleFloor','postMax'):
            r[k]=raw[k]
        r['age_over_typical_us']=float(r['enableClock'])-500.e3/r['target_kHz']
        r.update(read_stats(d))
        r.update(row)
    write(dest/'pwm-sync-HOLD.csv',out)
    print(len(out),'pre-lock',sum(not r['conditional_screen']for r in out),'misses')


def drops(deep):
    for line,rate,phase,feed,f in product((8.,16.),(.02,.25),(0.,.5),('thin','series'),(490.,775.)):
        yield (line,f,f,phase,feed,0,11000.,11000.,1,25.,0),rate
    if not deep:return
    for rate,f,offset in product((.10,.20225,.25),(560.,LOCK,690.),(0.,.5)):
        yield (16.,490.,f,offset,'series',0,11000.,5000.,1,25.,1),rate


def drop(dest,folder,deep):
    p=ports(dest,'hot')
    base=recorder.harness
    try:
        recorder.harness=lambda:prelock(overlay(p,base),True)
        sim=recorder.compile_sim(folder)
    finally:
        recorder.harness=base
    source={q['case']:q for q in read(HERE/'stimuli.csv')}
    jobs=[]
    for i,(case,rate)in enumerate(drops(deep)):
        d=folder/str(i)
        q,m=build_case(p,d,case)
        q['changes'].update(glitch=int(case[3]*2),dip_V=rate)
        entry=dict(source[q['source']],**q['changes'])
        entry.update(study='1X',sd_edge=q['edge']*q['ct']*(1-q['tol']*.01),
                settle=q['wait']*1000,defer=0,fast=1,card=q['card'],**q['network'])
        write(d/'test.csv',[entry])
        m.update(test='sync',profile=m['AC'],bank=.35,n=16384,fall_V_us=rate,
                offset_us=case[3]*1.50,clock_kHz=case[2])
        jobs.append((d,m))
    def run(job):
        d,r=job
        result=subprocess.run([sim,d/'test.csv',d],check=True,capture_output=True,text=True,timeout=300)
        v=list(map(float,result.stdout.split()))
        require(len(v)==9 and min(v[:3])>0,'sync interruption')
        for name,value in zip(('PAST_us','XY_us','CORE_us','overcurrent_us','guardedXY_us',
                   'Yfall_us','clock_below225_us','run_min_clock_V','peak_Y_V'),v,strict=True):
            r[name]=value
        r.update(read_stats(d))
        first,label=min((v[i],k)for i,k in enumerate(('PAST','XY','CORE','overcurrent','guardedXY'))
                         if v[i]>0)
        require(v[6]<0 or v[6]>=first,'clock lost before initial departure')
        r.update(first_us=first,cause=label)
        return r
    with ThreadPoolExecutor(max_workers=min(int(os.environ.get('SD_JOBS','2')),4))as pool:
        rows=list(pool.map(run,jobs))
    write(dest/'pwm-sync-loss-HOLD.csv',rows)
    warning=list(timing(rows,read(HERE/'pwm-low-HOLD.csv')+read(HERE/'pwm-drive-low-HOLD.csv'),48))
    write(dest/'pwm-sync-warning-HOLD.csv',warning)
    print(len(rows),'collapse',len(warning),'warning')


if __name__=='__main__':
    target,scratch=map(Path,sys.argv[1:3])
    deep=sys.argv[3:]!=['quick']
    startup(target,scratch/'startup',deep)
    drop(target,scratch/'collapse',deep)
