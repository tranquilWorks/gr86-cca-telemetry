"""Reassert the GPS charger against charged, discharged and partially filled C409."""
from itertools import product
from pathlib import Path
from math import exp
import csv
import sys
from inlet import write,require
import input_rearm as arm

# Each fork starts from exactly the same sub-cycle converter state. Only
# one child integrates at a time, and no child runs the parent recorders.
def snapshot(source):
    def edit(a,b):
        nonlocal source
        require(source.count(a)==1,('C409 source',a))
        source=source.replace(a,b)
    source='#include <unistd.h>\n#include <sys/wait.h>\n'+source
    edit('static double holdPG,','''static double gap,lat409,span409,amps409,begin409,z409,I409,y409,x409,l409,g409,t409,k409,r415,branchCap,e408,otherCap,otherR,otherL;
static double pin408,curr415,loss415,vstart408,tail409,late408,initialQ,initialSpan;
static bool probing=false;
static string replay409;
static int branch409,stage409,gate409,passed409=-1;
static double holdPG,''')
    edit('Files logs(argv[2]);','''replay409=string(argv[2])+"/409";
    Files logs(argv[2]);''')
    edit('if(lastEnable==0 && t-lastOn>=c.wait && forcedSensor<0.)forcedSensor=t;',r'''
        int hook409=oilArmed && !cpu && oilGate>=oilDelay-4000. && passed409<0?0:
                    oilArmed && !cpu && cpuage>=(c.late?420000.-oilDelay:180000.)-100. && passed409<1?1:
                    lastEnable==0 && t-lastOn>=c.wait && forcedSensor<0. && passed409<2?2:-1;
        if(!probing && hook409>=0){
            passed409=hook409;
            ifstream list(replay409);
            while(list>>branch409>>stage409>>gap>>lat409>>span409>>amps409>>r415>>branchCap>>e408
                      >>gate409>>tail409>>initialQ>>initialSpan>>otherCap>>otherR>>otherL){
                if(stage409!=hook409)continue;
                const auto pid=fork();
                if(pid<0)throw runtime_error("no fork");
                if(pid==0){
                    forcedSensor=t;
                    holdPG=gap;
                    probing=true;
                    z409=I409=l409=k409=t409=loss415=curr415=0.;
                    pin408=late408=y409=x409=g409=999.;
                    w.r408=r415;w.cap408=branchCap;w.esr408=e408;
                    w.cap411=otherCap;
                    w.esr411=otherR;
                    w.l411=otherL;
                    vstart408=w.v408;
                    begin409=-1.;
                    break;
                }
                int status=0;
                if(waitpid(pid,&status,0)!=pid || !WIFEXITED(status) || WEXITSTATUS(status)!=0)
                    throw runtime_error("replay failed");
            }
            if(!probing && hook409==2)forcedSensor=t;
        }''')
    edit('double backup=gpsAge>0?',r'''if(probing && core && (stage409!=1 || cpu) && begin409<0.)begin409=t+lat409;
        double backup=gpsAge>0?''')
    edit('        // 8 mA local',r'''        if(probing){
            // Hold 24.106 mA independently of the capacitor demand.
            // gate=0 is the pre-fix PG-direct case, 1 is RC only.
            backup=(core && (cpu || gate409!=2))?.024106:0.;
        }
        // 8 mA local''')
    edit('                w.step((il+next)/2',r'''                if(probing){
                    double dI=0.;
                    if(begin409>=0.){
                        const double d=t+subtime-begin409;
                        const double dt=max(0.,min(span409,d+h)-max(initialSpan,d));
                        const double front=max(0.,min(initialSpan,d+h)-max(0.,d));
                        dI=(amps409*dt+initialQ*front)/h;
                    }
                    digitalLoad+=dI;
                    z409+=dI*h;
                    w.i408=gate409==0?0.:backup+dI;
                }
                w.step((il+next)/2''')
    edit('                measuredHigh=max(measuredHigh,measured);',r'''                measuredHigh=max(measuredHigh,measured);
                if(probing){
                    if(measured>I409){I409=measured;t409=t+subtime-forcedSensor;}
                    l409=max(l409,il);
                    k409=max(k409,load);
                    x409=min(x409,w.X);
                    y409=min(y409,w.Y);
                    pin408=min(pin408,gate409==0?w.Y:w.pin408);
                    if(begin409>=0. && t+subtime>=begin409+2000.)
                        late408=min(late408,gate409==0?w.Y:w.pin408);
                    double through=abs(w.actual415);
                    curr415=max(curr415,through);
                    loss415+=through*through*h*r415;
                    g409=min(g409,min(min({w.P,w.A,w.S,w.T})-4.9005,
                                   5.0995-max({w.P,w.A,w.S,w.T})));
                }''')
    edit('        recent=T;',r'''        if(probing && begin409>=0. && t-begin409>max(span409+500.,tail409)){
            ofstream out(replay409+"-trace",ios::app);
            out<<setprecision(16)<<branch409<<","<<begin409-forcedSensor<<","
               <<I409<<","<<k409<<","<<t409<<","<<l409<<","<<x409<<","<<y409
               <<","<<g409<<","<<w.err<<","<<z409<<","<<vstart408<<","<<pin408<<","
               <<late408<<","<<curr415<<","<<loss415<<"\n";
            out.flush();
            _exit(out?0:1);
        }
        recent=T;''')
    return source


def commands(period):
    # Use the maximum drain and the largest possible initial capacitor.
    # Oppose the old and new regulation voltages. Charge into a 0 V C407
    # is worse than the actual decaying load. Include two 0.20 ohm ESR
    # kicks and 10 uA disabled drain. The 500 mA ceiling applies to TOTAL
    # TPS709 current at 90% nominal, not extra charging current at all V.
    cases=[]
    def item(stage,gap,lag,style,dose,amps,r,c,esr,gate,tail=0.,front=0.,other=None,extraR=None,L=None):
        first=.5-.024106
        span=front+(dose-first*front)/amps
        if stage==0 and gate==2:
            dose=0.;span=0.;front=0.
        if other is None:other=c
        if extraR is None:extraR=.180 if esr==.120 else .002
        if L is None:L=.016 if esr==.120 else .002
        if gate==0:
            c=1.56
            other=0.
        cases.append(dict(stage=stage,gap_us=gap,lag_us=lag,style=style,
                  charge_uC=dose,extra_A=amps,span_us=span,R415=r,C408=c,ESR408=esr,
                  gate=gate,tail_us=tail,initial_A=first,initial_us=front,
                  C411=other,ESR411=extraR,L411_uH=L,
                  design=gate==2 and min(c,other)>=7.7 and style not in ('extra500','impossible','short_cap')))
    # Try the first sensor enable against an entire recharge. Retain
    # original PG, original PG with passive RC and independent AND.
    for delta in (-100.,0.,100.,200.,290.,380.,420.,600.,800.,1000.,1500.,1850.,2050.,2300.):
        for (r,c,e),amps in product(((3.,7.7,.002),(3.7,34.32,.120)),(.475894,.2772,.185,.125,.100,.075894,.050)):
            item(0,4000.+delta,0.,'passive',27.72,amps,r,c,e,1)
        for gate in (0,2):
            item(0,4000.+delta,0.,'preCPU',27.72,.2772,3.,7.7,.002,gate)
        if delta in (0.,290.,800.,1500.):
            for delay in (2.,5.,10.):
                item(0,4000.+delta,0.,'limiter',27.72,.100-.024106,3.,7.7,.002,0,front=delay)
    # Initial CPU release. Delay axis is referenced to actual CPU rise.
    for lag in (0.,1.,5.,10.,20.,40.,70.,100.,125.,200.,250.,400.,600.,800.,1000.,1500.,2300.):
        for (r,c,e),amps in product(((3.,7.7,.002),(3.,7.7,.120),(3.7,34.32,.120)),(.475894,.2772,.5)):
            item(1,0.,lag,'extra500' if amps==.5 else 'CPU',27.72,amps,r,c,e,2,2100. if lag in (0.,1500.) else 0.)
    # Short sense pulses through switchover into radio + active storage.
    # Choose opposing ESR, capacitance and copper independently rather
    # than only testing the two correlated startup assignments.
    for gap,lag in ((.4,0.),(25.,0.),(75.,0.),(400.,0.),(1500.,0.),(1500.,1500.),(.4,1300.),(3000.,1500.)):
        dur=gap+period+lag
        v=(3.42-.4*3.83/163.8+.00001*163.8)*exp(-dur/(163.8*7.332))-.00001*163.8
        dose=min(27.72,7.332*(3.78-max(0.,v)))
        for r,c,esr,amps in product((3.,3.7),(7.7,34.32),(.002,.12),(.475894,.50,.2772)):
            item(2,gap,lag,'extra500' if amps==.50 else 'actual',dose,amps,r,c,esr,2,2100. if gap in (.4,3000.) else 0.)
        for name,amp,cap,g,q in (('adverse',.475894,7.7,0,dose),('impossible',.475894,7.7,2,27.72),
                                 ('short_cap',.475894,3.,2,dose),('ramp',dose*.01,7.7,2,dose)):
            item(2,gap,lag,name,q,amp,3.,cap,.002,g)
    # Cover additional timing edges on the low-impedance corner, with
    # arbitrary full charge at long delay and .4..1500us short lapses.
    for gap,lag in product((2.,5.,10.,15.,20.,30.,40.,50.,100.,150.,200.,250.,600.,1000.),(0.,25.,75.,150.,300.,650.,1300.,1500.)):
        dur=gap+period+lag
        v=(3.42-.4*3.83/163.8+.00001*163.8)*exp(-dur/(163.8*7.332))-.00001*163.8
        dose=min(27.72,7.332*(3.78-max(0.,v)))
        item(2,gap,lag,'intermediate',dose,.475894,3.,7.7,.002,2)
    for amp in (.475894,.2772,.32-.024106):
        item(2,10000.,1500.,'depleted',27.72,amp,3.,7.7,.002,2,2100.)
    # Keep a complete missing-C411 witness and the 0805 compromise.
    # On the fitted 1210 branch oppose local and far charge/ESR and
    # challenge minimum resistance again, including the 2.97 ohm control.
    for off,delay in ((0.,2300.),(.4,0.),(25.,0.),(10000.,1500.)):
        if off==0. or off>=10000.:q=27.72
        else:
            v=(3.42-.4*3.83/163.8+.00001*163.8)*exp(-(off+period+delay)/(163.8*7.332))-.00001*163.8
            q=min(27.72,7.332*(3.78-max(0.,v)))
        for c,e,c411,rr,ll in product((7.7,34.32),(.002,.120),(7.7,34.32),(.002,.180),(.002,.016)):
            item(1 if off==0. else 2,off,delay,'crossed',q,.475894,2.97,c,e,2,2100.,0.,c411,rr,ll)
        for c411 in (0.,3.5):
            item(1 if off==0. else 2,off,delay,'alternative',q,.475894,2.97,7.7,.002,2,2100.,0.,c411,.180,.016)
        item(1 if off==0. else 2,off,delay,'copper-limit',q,.475894,2.97,7.7,.000002,2,2100.,0.,7.7,.000002,.002)
    return sorted(cases,key=lambda q:q['stage'])


def selection(work,period):
    q=commands(period)
    if int(work.name)<3:return q
    # Independent line, X, L, ESR and phase overlay at 10 ns.
    return [a for a in q if a['style']in ('depleted','CPU','actual','extra500') and
            a['extra_A']>.440 and (a['stage']==1 and a['lag_us']in (0.,5.,25.,150.,1500.,2300.)
            or a['stage']==2 and a['lag_us']>=1300. and a['C408']==7.7)]


def launch(work,period):
    cases=selection(work,period)
    keys='stage gap_us lag_us span_us extra_A R415 C408 ESR408 gate tail_us initial_A initial_us C411 ESR411 L411_uH'.split()
    (work/'409').write_text(''.join(str(i)+' '+' '.join(str(q[k])for k in keys)+'\n'for i,q in enumerate(cases)))
    (work/'409-trace').unlink(missing_ok=True)
    return cases


def report(work,period):
    cases=selection(work,period)
    rows=list(csv.reader((work/'409-trace').open()))
    require(len(rows)==len(cases),('overlap coverage',len(rows),len(cases)))
    for i,(row,q)in enumerate(zip(rows,cases,strict=True)):
        k,start,trans,load,at,peak,x,y,guard,error,dose,initial,pin,tail,amps,loss=map(float,row)
        require(i==k and abs(dose-q['charge_uC'])<1.e-5 and error<1.e-8,('branch charge',i,k,dose,q,error))
        ref=start-q['gap_us']-q['lag_us']
        if q['stage']==1:
            require(95.<ref<106.,('CPU re-arm time',ref))
        else:require(-1e-6<=ref<=period+1.e-6,('actual re-arm time',ref,period))
        require((tail<10.)==(q['tail_us']>0.),'2 ms settled probe')
        yield dict(index=i,**q,start_us=start,inclusive128_A=trans,load_A=load,
            peak_at_us=at,IL_A=peak,x_V=x,y_V=y,guard_mV=guard*1000.,sampled_uC=dose,
            residual_nA=error*1.e9,spare_mA=930.-1000.*max(trans,load),initial_V=initial,
            pin_min_V=pin,settled_min_V=tail if tail<10. else '',peak415_A=amps,loss415_uJ=loss,
            within=max(trans,load)<=.930 and peak<=1.25 and
            min(x-4.870,y-4.70,guard,pin-2.72,tail-4.62)>0.)


def cases(label):
    for idx in (22,23,1):
        case,style,_,late,fs,bulk,esr,_=list(arm.cases(label))[idx]
        name,*config=case
        name='.4/.475/1/0/.48'
        yield (name,*config),style,233.392,late,fs,bulk,esr,.0013
    for phase,i in product((0.,.25,.5,.75),range(6)):
        v=(8.,16.,15.713)[i%3]
        k=1090. if i%2 else 570.
        case='.4/.475/1/0/.48',True,phase,v,k,'resonant',3.,10.,'none'
        yield case,'hot',233.392,0,.44 if i!=5 else .56,376.,.120 if i in (1,4) else .08,.0013


def build(p,d,case,style,charge,late,fs):
    q,r=arm.build(p,d,case,style,charge,late,fs)
    if int(d.name)>=3:
        idx=(int(d.name)-3)%6
        if idx in (2,3):
            q['network'].update(xu=16.44,pe=.010)
        if idx in (3,4):
            q['changes'].update(L_uH=26.4,Rpoly_plus_link_ohm=.098)
    launch(d,1./fs)
    q['branch409']=True
    return q,r


def run(dest,scratch):
    prior=arm.input_launch.PROFILES
    slot=arm.slot
    old=slot.build,slot.instrument
    try:
        arm.input_launch.PROFILES=dict(prior,**arm.input_ft.TESTS)
        slot.build=build
        slot.instrument=lambda p,base:snapshot(arm.instrument(p,base))
        records=slot.solve(dest,scratch,'hot',cases,False)
    finally:
        arm.input_launch.PROFILES=prior
        slot.build,slot.instrument=old
    rows=[]
    for i,(trial,r) in enumerate(zip(cases('hot'),records,strict=True)):
        q,_,_,late,fs,*_=trial
        require(abs(float(r['logicExtra'])-.0043)<1.e-9 and r['additional_3V3_mA']==1.3,'refill load')
        rows.extend(dict(trial=i,VIN=q[3],X_uF=r['xu'],ESR_Y=r['ye'],max_ns=q[7],
                L121_uH=26.4 if i>=3 and (i-3)%6 in (3,4)else 14.08,fs_kHz=fs*1000.,aux_kHz=q[4],phase=q[2],late=late,**a)for a in report(scratch/str(i),1./fs))
    write(dest/'pwm-refill-HOLD.csv',rows)
    for name in sorted(set(a['style']for a in rows)):
        x=[a for a in rows if a['style']==name]
        print(name,len(x),sum(not a['within']for a in x),min(a['spare_mA']for a in x),
              min(a['pin_min_V']for a in x),min(a['guard_mV']for a in x),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))

