"""E920 electrical load overlay. No inference of media persistence or F1 elapsed time."""
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import subprocess
import sys
from inlet import HERE,require,write
from comparison import table

SOURCE=HERE.parent/'firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp'
CT=9400
WAIT=110
TOL=6


def timing(source=SOURCE):
    worker=source.read_text()
    gate=source.with_name('media_gate.h').read_text()
    for item in ('socketDischargeMs = 150;', 'mediaRetryBackoffMs = 500;',
                 'waitThrough(deadline(socketDischargeMs))','waitThrough(deadline(450))',
                 'contactStaysClosed(30)','media::arm()', 'contactStaysClosed(media::readyMs)',
                 'backoff(mediaRetryBackoffMs)', 'backoff(socketDischargeMs)'):
        require(item in worker,'worker timing '+item)
    require(f'constexpr unsigned readyMs={WAIT};' in gate,'card readiness')
    require('media_gate.h' in worker and '#ifdef GR86_E9' in gate,'candidate firmware path')
    # Read the deadline before the fresh sample so a preemption
    # following an old sample cannot qualify a later deadline.
    for keys in (
            ('bool contactStaysClosed(unsigned durationMs)', 'const bool elapsed=esp_timer_get_time()>=until;',
             'if (!media::stable()) return false;', 'if (elapsed) return true;'),
            ('bool removalConfirmed()', 'if(digitalRead(board::sdDetectN)!=HIGH) return false;',
             'const auto epoch=media::contacts.load();', 'const auto until=deadline(30);',
             'const auto now=esp_timer_get_time();',
             'if(digitalRead(board::sdDetectN)!=HIGH) return false;',
             'if(media::contacts.load()!=epoch) return false;', 'if(now>=until) return true;')):
        ix=worker.find(keys[0])
        require(ix>=0,'dwell method '+keys[0])
        body=worker[ix:worker.index('\n}',ix)]
        pos=0
        for k in keys:
            at=body.find(k,pos)
            require(at>=0,'deadline then sample '+keys[0])
            pos=at+len(k)



def harness():
    timing()
    s=(HERE/'switched.cpp').read_text()
    def edit(anchor,new):
        nonlocal s
        require(s.count(anchor)==1,('harness',anchor))
        s=s.replace(anchor,new)
    require(s.count('t<2900000')==2,'time loop')
    s=s.replace('t<2900000','t<6700000')
    edit('double sd=.0036;','double sd=.0036, edge_us=760., wait=65000., defer=0, fast=1, card=34.476;')
    edit('>>c.sd))','>>c.sd>>c.edge_us>>c.wait>>c.defer>>c.fast>>c.card))')
    # Model both secondary branches, including load current on the correct
    # side of R401 and R906. KCL residual continues to include the full ix.
    edit('    double vGPS=0', '    double iGPS=0,iAna=0,vg=0,va2=0,pgps=0,pana=0;\n    double vGPS=0')
    edit('        if(cGPS>0)x.cap(vGPS,cGPS,rGPS,h);', """        Source gps,ana;
        if(cGPS>0){
            gps.cap(vGPS,cGPS,.003,h); gps.b-=iGPS;
            x.join(gps,rGPS);x.b+=iGPS;
        }""")
    edit('        if(cAna>0)x.cap(vAna,cAna,rAna,h);', """        if(cAna>0){
            ana.cap(vAna,cAna,.003,h);ana.b-=iAna;
            x.join(ana,rAna);x.b+=iAna;
        }""")
    edit('        if(cGPS>0)advance(vGPS,X,cGPS,rGPS);',"""        vg=cGPS>0?gps.node(X,rGPS):X;
        va2=cAna>0?ana.node(X,rAna):X;
        if(cGPS>0){
            advance(vGPS,vg,cGPS,.003);pgps=max(pgps,abs((X-vg)/rGPS));
        }""")
    edit('        if(cAna>0)advance(vAna,X,cAna,rAna);',"""        if(cAna>0){
            advance(vAna,va2,cAna,.003);pana=max(pana,abs((X-va2)/rAna));
        }""")
    edit('        // R809 budget',"""        w.iGPS=(.000005+.054995*gps)*norm(w.X/4.5);
        w.iAna=.026*norm(w.X/4.5);
        // R809 budget""")
    edit('    double minX=100','    double minRegX=100,minGps=100,minAnalog=100,minStartY=100;\n    double minX=100')
    edit('                if(run)yMinimum=',"""                if((idx>=1&&idx<=6)||resumed) {
                    minRegX=min(minRegX,w.X);minGps=min(minGps,w.vg);minAnalog=min(minAnalog,w.va2);
                }
                if(charge>0)minStartY=min(minStartY,w.Y);
                if(run)yMinimum=""")
    edit('peak175_A,SD_A','peak175_A,minRegX,minGps,minAnalog,minStartY,peak401,peak906,maxKCL,SD_A')
    edit("<<peak175<<','<<c.sd", "<<peak175<<','<<minRegX<<','<<minGps<<','<<minAnalog<<','<<minStartY<<','<<w.pgps<<','<<w.pana<<','<<w.err*1e9<<','<<c.sd")
    edit('    double iGPS=0','    double iSense=0,u1401=0,maxSense=0; bool remote=false;\n    double iGPS=0')
    edit('        x.cap(vx,cin,xESR,h); x.b-=ix;', """        Source oil;
        if(remote){
            oil.cap(vx,cin,.003,h);oil.b-=iSense;
            x.join(oil,xESR);x.b+=iSense;
        }else x.cap(vx,cin,xESR,h);
        x.b-=ix;""")
    edit('advance(vx,X,cin,xESR);',"""u1401=remote?oil.node(X,xESR):X;
        if(remote)maxSense=max(maxSense,abs((X-u1401)/xESR));
        advance(vx,u1401,cin,remote?.003:xESR);""")
    edit('    double minRegX=100','    double minU1401=100;\n    double minRegX=100')
    edit('                    minRegX=min(','''                    minU1401=min(minU1401,w.u1401);
                    minRegX=min(''')
    edit('peak906,maxKCL','peak906,minU1401,maxSense,maxKCL')
    edit("<<w.pana<<','<<w.err","<<w.pana<<','<<minU1401<<','<<w.maxSense<<','<<w.err")
    edit('    long misses=0,qualified=0;', '''    long misses=0,qualified=0;
    // Assume earliest CPU release, no extra debounce, I/O or scheduling time.
    double worker=-1;
    const int attempts=std::stoi(c.study.substr(0,1));
    const char timing=c.study.back();
    double lastOn=-1,earliest=630000.;
    int lastEnable=-1; bool wasActive=false;
    double sdpeak=-1,sdload=-1,sdrail=100,sdx=100,sdy=100;
    double steady=0,lastTarget=-1;
    long fastForward=0;
    std::array<double,17> saved{};
''')
    edit('        bool strict=rails && dwell>=20000;', '''        if(!cpu){worker=-1; lastEnable=-1; earliest=630000.;lastOn=-1;}
        if(cpu && worker<0)worker=t;
        double age=worker<0?-1:t-worker;
        if(cpu && !wasActive && lastEnable+1<attempts && age>=earliest && rails && dwell>=20000){
            ++lastEnable;
            lastOn=t;
            event("SD_POWER",true,v);
        }
        int attempt=lastEnable;
        double since=attempt>=0?t-lastOn:-1;
        bool socket=attempt>=0 && (attempt==attempts-1||since<c.wait);
        if(!socket && wasActive) {
            event("SD_POWER",false,v);
            // A failed mount retries after 150 ms off and 30 ms contact.
            // The seated retry uses 500 ms plus 30 ms, both from turn-off.
            if(cpu)earliest=age+(attempt==0?180000.:530000.);
        }
        wasActive=socket;
        // Also keep full paid-for loads from power-up through write, at speed.
        bool loaded=timing=='H' && (elapsed<8000 ||
            (elapsed>25000 && (recover<0 || t-recover<3000)));
        bool settling=socket && (since<c.wait || loaded);
        // X and H immediate, D after charge, N first media demand on access.
        bool present=(timing=='X'||timing=='H'||(timing=='D'&&since>=c.edge_us));
        double rush=settling&&since<c.edge_us?c.card*3.46/c.edge_us:0.;
        double digitalSocket=c.logicExtra+.240+.235+(present?.180:0.)+rush-
                                (since<20000?c.defer:0.);
        bool strict=rails && dwell>=20000 && socket && since>=c.wait
                    && attempt==attempts-1 && rush==0.;''')
    edit('            double prior=cpu?.068+c.logicExtra*3.46/(.8*4.55):digitalStart;', '''            double prior=cpu?.068+c.logicExtra*3.46/(.8*4.55):digitalStart;
            if(settling) {
                const double denom=c.powerModel!=0&&c.powerModel!=2?(core?c.yv:max(3.50,min(4.55,w.Y-.030))):
                      c.powerModel==2?max(3.5,filterY-.030):4.55;
                prior=digitalSocket*3.46/(c.eff*denom);
                ix+=c.powerModel?sensor:.085*5.10*c.sensorFactor/(.80*4.65);
            }''')
    edit('double sensorLoad=ix+active*sensor','double sensorLoad=ix+(!settling)*active*sensor')
    edit('double dc=active*run','double dc=(!settling)*active*run')
    edit('            if(c.pwm>0 && (idx==3','            if(c.pwm>0 && (settling||idx==3')
    edit('                w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);','''                w.remote=c.powerModel==6;
                w.iSense=oil*norm(w.X/4.5)+sensor*(settling?1.:active*core*norm(w.X/4.5));
                if(settling && c.pwm>0)
                    digitalLoad+=min(1.,digitalSocket/(.655+c.logicExtra))*c.rpulse(t+subtime,h);
                w.step((il+next)/2,sensorLoad,digitalLoad,h,imax,imin);''')
    edit('                bool inrange=spare>=0;', '''                bool inrange=spare>=0;
                if(settling){
                    aux128=max(aux128,measured);minX=min(minX,w.X);minY=min(minY,w.Y);
                    sdpeak=max(sdpeak,il);sdload=max(sdload,load);
                    sdrail=min(sdrail,spare);sdx=min(sdx,w.X);sdy=min(sdy,w.Y);
                }''')
    # Waiting states can last 630 ms. Skip only stationary sections at an
    # integer number of U121 and U151 periods. Keep the settled residual
    # and full steps for start, collapse, write, recovery and SD events.
    edit('        recent=T;', '''        recent=T;
        const long interval=std::lround(50/T); // 22, 25 or 28 switching cycles
        if(c.fast && tick%interval==0){
            double boundary=-1;
            if(iso && on && !run && !cpu && isoPG>30000 && w.Y>4.60 && xage>220000)
                boundary=(c.late?560000.:140000.)-isoPG;
            else if(core && run && !cpu && cpuage>30000)
                boundary=(c.late?420000.:180000.)-cpuage;
            else if(cpu && rails && worker>=0 && !ready && dwell>20000){
                if(!settling && attempt+1<attempts)boundary=earliest-age;
                if(settling){
                    boundary=c.wait-since;
                    if(since<c.edge_us)boundary=min(boundary,c.edge_us-since);
                    if(c.defer && since<20000.)boundary=min(boundary,20000.-since);
                }
            }
            double tag=boundary>0?t+boundary:-1;
            std::array<double,17> now={w.va,w.vb,w.vp,w.vr,w.vu,w.vx,w.vy,w.vyC,il,control,integral,lag,uv.en,w.v175,w.i175,w.vGPS,w.vAna};
            double residual=0.;
            for(unsigned j=0;j<now.size();j++)residual=max(residual,abs(now[j]-saved[j]));
            saved=now;
            steady=boundary>0 && abs(tag-lastTarget)<.01 && residual<=1e-9?steady+50.:0.;
            lastTarget=tag;
            if(steady>=500 && boundary>2200. && ((!settling && activity==0) || c.pwm==0 || abs(c.pwm/20-round(c.pwm/20))<1e-9)){
                long skip=long((boundary-2000.)/50)*interval;
                double jump=skip*T;
                tick+=skip;fastForward+=skip;
                // Match cumulative controller time exactly. Multiplying by
                // the skipped cycles can move floating-period reset edges.
                for(long k=0;k<skip;++k){
                    if(worker>=0)dwell+=T;
                    if(isoPG>0)isoPG+=T;
                    if(cpuage>0)cpuage+=T;
                    if(run)runtime3+=T;
                }
                xage+=jump;oilAge+=jump;gpsAge+=jump;uv.age+=jump;
                if(prevStart>=0){prevStart+=jump;lastEnd+=jump;}
                steady=0;
            }
        }''')
    edit('SD_A,termination','SD_A,sd_peak,sd_load_mA,sd_rail_mV,sd_X,sd_Y,skipped_cycles,termination')
    edit("<<c.sd<<','<<(t<6700000", "<<c.sd<<','<<sdpeak<<','<<sdload*1000<<','<<sdrail*1000<<','<<sdx<<','<<sdy<<','<<fastForward<<','<<(t<6700000")
    return s


def compile_sim(folder):
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'test.cpp'
    path.write_text(harness())
    binary=folder/'recorder'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                    path,'-o',binary],check=True)
    return binary


def case(name,attempts=1,mode='X',ct=CT,tol=TOL,wait=WAIT,fast=1,card=34.476,defer=0,edge=.8,**changes):
    return dict(source=name,attempts=attempts,mode=mode,ct=ct,tol=tol,wait=wait,fast=fast,card=card,
                defer=defer,edge=edge,changes=changes)


def solve(folder,binary,jobs,dest=None):
    with (HERE/'stimuli.csv').open() as f:
        cases={q['case']:q for q in csv.DictReader(f)}
    def trial(i):
        job=jobs[i]
        name=job['source']
        d=folder/str(i)
        d.mkdir(exist_ok=True)
        q=dict(cases[name],**job['changes'])
        q['study']=str(job['attempts'])+job['mode']
        q.update(sd_edge=job['edge']*job['ct']*(1-job['tol']*.01),settle=job['wait']*1000,
                 defer=job['defer']*.001,fast=job['fast'],card=job['card'])
        if 'network' in job:
            q.update(job['network'])
        write(d/'test.csv',[q])
        subprocess.run([binary,d/'test.csv',d],check=True,timeout=1200 if job.get('branch409',False) else 300,stderr=subprocess.PIPE)
        r=table('runs',d)[0]
        ph={x['phase']:x for x in table('phases',d)}
        events=table('transitions',d)
        def times(event,state='1'):
            return [float(x['us'])*.001 for x in events if x['event']==event and x['state']==state]
        applied=times('SD_POWER')
        cpus=times('CPU')
        traffic=times('TRAFFIC')
        a=job['attempts']
        if job.get('sensorTrip',False):
            # A forced U1402 SENSE trip resets the CPU midway through the
            # first powered attempt. Its replacement is the second attempt.
            oil=times('OIL')
            dark=times('SD_POWER','0')
            down=times('CPU','0')
            require(a==2 and len(applied)==len(oil)==len(cpus)==2 and
                    len(dark)==len(down)==len(traffic)==1 and
                    oil[0]<cpus[0]<applied[0]<down[0]==dark[0]<oil[1]<cpus[1]<applied[1]<traffic[0]and
                    applied[1]-cpus[1]>=630.-1.e-6 and
                    min(on-start for on,start in zip(cpus,oil,strict=True))>=180.-1.e-6,
                    ('reset across interrupted attempt',q,applied,cpus,traffic))
        else:
            require(len(applied)==a*len(cpus) and len(traffic)==len(cpus),('socket sequence',q,applied,cpus,traffic))
        wait=round(min(a-b for a,b in zip(traffic,applied[a-1::a])),9)
        offs=times('SD_POWER','0')
        retry=[after-before for after,before in zip(applied[1:],offs)]
        remaining=min(retry)-140 if retry else None
        w=ph['write']
        regs=[ph[k] for k in ('charge','idle','step','write','release','reload')]
        rmin=min(float(x['rail_spare_mV']) for x in regs)
        high=float(r['peak_A'])
        pmax=max(float(x['load_peak_mA']) for x in regs)
        rpm=float(r['core_spare_mV'])
        window=job['ct']*7.6*(1+abs(job['tol'])*.01)*.001
        result=dict(case=name,attempts=a,card=job['mode'],CT_pF=job['ct'],tol_pct=job['tol'],wait_ms=job['wait'],
                    rise_us=q['sd_edge'],slow_t90_ms=window,t90_spare_ms=job['wait']-window,card_uF=job['card'],
                    defer_mA=job['defer'],coast=job['fast'],skipped=r['skipped_cycles'],phase=q['phase_cycles'],
                    duty=q['digital_duty'],pwm=q['pwm_kHz'],ns=float(q['maxstep_us'])*1000,ESR=q['Rpoly_plus_link_ohm'],
                    CPU_ms=cpus[0],enable_ms=applied[0],last_enable_ms=applied[a-1],minimum_socket_wait_ms=wait,
                    min_off_spare_ms=remaining,traffic_ms=traffic[0],write_start_ms=traffic[0]+7,
                    remaining_ms=5000-traffic[0]-8,local_post_crank_ms=r['traffic_after_return_ms'],
                    request_us=r['write_us'],qualified_us=r['write_valid_us'],HS=w['HS'],IL_high_A=high,
                    cuts=r['limit_hits'],blocked=r['blocked'],reg_peak_mA=pmax,write_peak_mA=w['load_peak_mA'],
                    minimum_guard_mV=rmin,core_mV=rpm,sd_IL_A=r['sd_peak'],sd_peak_mA=r['sd_load_mA'],
                    sd_rail_mV=r['sd_rail_mV'],sd_X=r['sd_X'],sd_Y=r['sd_Y'],post_crank_us=r['return_valid_us'],
                    CPU_off_3V=r['max_shutdown3V3_V'],eligible=r['recording'],recovered=float(q['dip_V'])==0 or
                    (float(r['return_valid_us'])>=999.999 and float(r['return_fault_us'])==0 and 0<=float(r['traffic_after_return_ms'])<4997))
        result.update(raw128_A=r['peak128_A'],inclusive128_A=r['all128_A'],cycle128_A=r['cycle_probe_A'],
                      sd128_A=r['aux128_A'],write128_A=r['write_probe_A'],core128_A=r['core_probe_A'],
                      initial128_A=r['first128_A'],peak151_A=r['peak151_A'],peak175_A=r['peak175_A'],
                      demand_minX=r['minX'],demand_minY=r['minY'],
                      regulated_X=r['minRegX'],GPS_min=r['minGps'],analog_min=r['minAnalog'],
                      startup_Y=r['minStartY'],peak401_A=r['peak401'],peak906_A=r['peak906'],
                      KCL_nA=r['maxKCL'],U1401_min=r['minU1401'],peak_U1401_A=r['maxSense'])
        for k in ('HS_off_floor','minimum_effective_off_spare_ns','max_resid_nA',
                  'avg25_fall_mV','pre_CORE_violations','strict_misses','write_fault_us',
                  'min_off_ns','negative_A','short_pairs','min_pair_ns'):
            result[k]=r[k]
        result['electrical_screen']=good(result)
        print(i,name,a,job['mode'],high,pmax,result['sd_peak_mA'],rmin,rpm,result['electrical_screen'],flush=True)
        return result
    with ThreadPoolExecutor(max_workers=int(os.environ.get('SD_JOBS','2'))) as pool:
        queue=sorted(range(len(jobs)),key=lambda i:float(cases[jobs[i]['source']]['maxstep_us']))
        out=list(pool.map(trial,queue))
    rows=[r for _,r in sorted(zip(queue,out))]
    if dest:
        write(dest/'recorder-HOLD.csv',rows)
    return rows


def good(q):
    def n(k):
        return float(q[k])
    return (all(n(k)<=.930 for k in ('raw128_A','inclusive128_A','cycle128_A','sd128_A','write128_A','core128_A'))
            and n('minimum_socket_wait_ms')>=n('wait_ms') and n('t90_spare_ms')>0
            and n('HS_off_floor')==0 and n('minimum_effective_off_spare_ns')>=0
            and n('max_resid_nA')<10 and n('avg25_fall_mV')==0 and n('pre_CORE_violations')==0
            and n('strict_misses')==n('write_fault_us')==n('short_pairs')==0
            and n('negative_A')> -2.5 and n('min_pair_ns')>=1001+2*n('ns')
            and n('IL_high_A')<=1.25 and q['eligible']=='eligible' and n('qualified_us')>=999.999
            and n('reg_peak_mA')<=930 and n('minimum_guard_mV')>=0 and n('core_mV')>=0
            and n('sd_IL_A')<=1.25 and n('sd_peak_mA')<=930 and n('sd_rail_mV')>=0
            and n('sd_X')>=4.65 and n('sd_Y')>=4.60 and n('blocked')==n('cuts')==0
            and n('CPU_off_3V')<=.30 and n('remaining_ms')>0 and str(q['recovered'])=='True'
            and (q['min_off_spare_ms'] in (None,'') or n('min_off_spare_ms')>0))


def scenarios():
    with (HERE/'stimuli.csv').open() as f:
        service=[q['case'] for q in csv.DictReader(f) if q['study']=='service_study']
    require(len(service)==32,'service launches')
    rows=[('population',case(name,n,mode)) for name in service for n in (1,2,3) for mode in 'XDNH']
    for name in ('upperLowC16','hot16','lowerDuty','crankLow','service14'):
        rows+=[('phase',case(name,3,'X',phase_cycles=p,digital_duty=u,pwm_kHz=f))
             for p in (0,.25,.5,.75) for u in (.55,.85) for f in (460,700)]
    rows+=[('refinement',case('upperLowC16',3,m,maxstep_us=.010,Rpoly_plus_link_ohm=e))
        for e in (.071,.098) for m in 'XDN']
    rows+=[('slow',case(name,3,m,edge=edge,tol=-TOL))
        for name in ('upperLowC16','hot16','service14','crankLow')
        for m in 'XD' for edge in (1.6,3.2)]
    rows+=[('full',case(name,3,'X',fast=0))for name in ('upperLowC16','service14')]
    rows+=[('control',case(name,3,'X',ct=ct,tol=tol,wait=wait,defer=delay,maxstep_us=.01 if name=='upperLowC16' else .1))
        for name in ('upperLowC16','lowerDuty')for ct,tol,wait,delay in (
        (1000,5,20,0),(2200,6,20,0),(2500,2,20,0),(2500,2,20,30),(2500,2,WAIT,30),
        (4400,6,45,0),(6600,6,65,0),(9400,6,65,0))]
    rows+=[('sensitivity',case(name,3,'X',edge=r,card=c)) for name in ('upperLowC16','lowerDuty')
         for r,c in ((.4,34.476),(.8,54.476),(.4,54.476))]
    return rows


def run(folder,dest):
    binary=compile_sim(folder)
    labels,jobs=zip(*scenarios())
    data=solve(folder,binary,jobs)
    rows=[dict(group=tag,**r)for tag,r in zip(labels,data,strict=True)]
    write(dest/'recorder-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
