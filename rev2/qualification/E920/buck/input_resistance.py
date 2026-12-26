"""Independent life and power-order challenge of the GNSS branch."""
from itertools import product
from pathlib import Path
from math import exp
import csv
import sys
from inlet import write,require
import input_rebound
import input_refill


def adapt(source):
    source=input_rebound.rebound(source)
    def modify(a,b):
        nonlocal source
        require(source.count(a)==1,('recovery mutation',a))
        source=source.replace(a,b)
    modify('static double socketTail,','static double leadDuration,launched=-1.,socketTail,')
    modify('>>otherL>>socketTail){','>>otherL>>socketTail>>leadDuration){')
    # Continue to pay 100uA extra on the isolated line. Initial
    # SENSOR_GOOD rise and MCU release are different events.
    modify('socketTail?.655:.475;', 'socketTail?.655:.4751;')
    modify('if(probing && core && (stage409!=1 || cpu) && begin409<0.)begin409=t+lat409;',r'''
        if(probing && stage409==1 && cpu && launched<0.)launched=t;
        const bool raw409=stage409!=1 || cpu ||
             cpuage+leadDuration>=(c.late?420000.-oilDelay:180000.);
        if(probing && core && raw409 && begin409<0.)begin409=t+lat409;''')
    modify('backup=(core && (cpu || gate409!=2))?.024106:0.;',
           'backup=(core && raw409)?.024106:0.;')
    modify('<<loss415<<"\\n";','<<loss415<<","<<launched-forcedSensor<<"\\n";')
    return source


def config(i,period):
    q=[]
    # In addition to the combined variation, keep the broad .12 ohm
    # and .18 ohm local branch corners. Oppose C and both contributors.
    for R,C,esr,lead in product((2.90,3.90),(7.70,34.32),(.002,.12),(0.,.5,2.,5.,10.,15.,25.,50.)):
        for stage in ([1,2]if lead in (0.,.5,2.,5.,10.,25.)else[1]):
            offsets=[(0.,0.)] if stage==1 else [(.4,lead),(max(.4,lead),0.)]
            for gap,lag in offsets:
                if stage==2 and lag==0. and gap==.4 and lead!=0.:continue
                a=7.332
                b=163.8
                dose=27.72 if stage==1 else input_rebound.quantify(gap+lag+period)
                amp=.475894
                rows=dict(stage=stage,gap_us=gap,lag_us=lag,span_us=dose/amp,extra_A=amp,R415=R,C408=C,
                          ESR408=esr,gate=2,tail_us=2100. if stage==1 and lead in (0.,25.) else 0.,
                          initial_A=amp,initial_us=0.,C411=C,ESR411=.180 if esr>.01 else .002,
                          L411_uH=.016 if esr>.01 else .002,
                          socket_tail_us=25.,raw_lead_us=lead if stage==1 else 0.)
                q.append(rows)
    return sorted(q,key=lambda x:x['stage'])


def build(p,d,case,style,charge,late,fs):
    q,r=input_refill.arm.build(p,d,case,style,charge,late,fs)
    rows=config(int(d.name),1./fs)
    (d/'409').write_text(''.join(str(i)+' '+' '.join(map(str,a.values()))+'\n'for i,a in enumerate(rows)))
    q['branch409']=True
    return q,r


def reports(i,folder,period):
    D=config(i,period)
    with (folder/'409-trace').open() as stream:
        for index,(row,case)in enumerate(zip(csv.reader(stream),D,strict=True)):
            k,begin,peak,load,when,I,x,y,guard,err,dose,initial,pin,tail,amps,loss,cpu=map(float,row)
            require(k==index and err<1.e-8 and abs(dose-case['extra_A']*case['span_us'])<1.e-5,
                    ('integral',row[:6]))
            delay=cpu-begin if case['stage']==1 else begin-case['gap_us']-case['lag_us']
            target=case['raw_lead_us']
            require(abs(delay-target)<=period+1.e-5,'arming lead')
            yield dict(trial=i,index=index,period_us=period,**case,start_us=begin,
                    RAW_to_EN_us=delay if case['stage']==1 else '',inclusive128_A=peak,load_A=load,
                    peak_at_us=when,IL_A=I,x_V=x,y_V=y,guard_mV=guard*1.e3,sampled_uC=dose,
                    residual_nA=err*1.e9,spare_mA=930.-1.e3*max(peak,load),initial_V=initial,
                    pin_min_V=pin,settled_min_V=tail if tail<10. else '',peak415_A=amps,loss415_uJ=loss,
                    within=max(peak,load)<=.930 and I<=1.25 and min(x-4.87,y-4.7,guard,pin-2.72,tail-4.62)>0)


def cases(label):
    return list(input_refill.cases(label))[:3]


def run(where,scratch):
    a=input_refill.arm
    slot=a.slot
    old=slot.build,slot.instrument,a.input_launch.PROFILES
    try:
        slot.build=build
        slot.instrument=lambda p,base:adapt(a.instrument(p,base))
        a.input_launch.PROFILES=dict(old[2],**a.input_ft.TESTS)
        data=slot.solve(where,scratch,'hot',cases,False)
        result=[]
        for i,(r,trial) in enumerate(zip(data,cases('hot'),strict=True)):
            require(abs(float(r['logicExtra'])-.0043)<1e-9,'overlap current')
            result.extend(reports(i,scratch/str(i),1./trial[4]))
        write(where/'pwm-resistance-HOLD.csv',result)
        for stage in (1,2):
            rows=[r for r in result if r['stage']==stage]
            print(stage,len(rows),sum(not r['within']for r in rows),
                   min(r['x_V']for r in rows),min(r['spare_mA']for r in rows),
                   min(r['pin_min_V']for r in rows),flush=True)
    finally:
        slot.build,slot.instrument,a.input_launch.PROFILES=old


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
