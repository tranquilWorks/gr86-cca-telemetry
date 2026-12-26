"""Challenge U405 restart while both SD and oil loads persist after PG.

This supplement uses the actual settled startup/command history and forks
at the moving PG boundary, still within the final write-current dwell.
Separate the switch-off lag from excursion length, from U405 startup lag
and from loading of the processor. No zero-current socket turn-off credit.
"""
import csv
from itertools import product
from math import exp
from pathlib import Path
import sys
from inlet import require,write
import input_refill as trial


def rebound(source):
    source=trial.snapshot(source)
    def replace(key,value):
        nonlocal source
        require(source.count(key)==1,('rebound',key))
        source=source.replace(key,value)
    replace('static double holdPG,','static double socketTail,holdPG,')
    replace('>>otherCap>>otherR>>otherL){','>>otherCap>>otherR>>otherL>>socketTail){')
    replace('bool pull=tripStage && t-forcedSensor<holdPG;',
            '''bool pull=tripStage && t-forcedSensor<holdPG;
        // Continue to draw the full .655 A while the switch turns
        // off. Once open there is no way to re-enable storage here.
        if(probing && stage409==2)
            runAt=t-forcedSensor<socketTail?.655:.475;''')
    # U501 can still pass 85 mA during the low PG transition. Allow
    # no relief from its UV shutdown pulse, no missing converter power.
    replace('port*sensor*(core||excite)*norm(w.X/4.5)','port*sensor*(core||excite||probing)*norm(w.X/4.5)')
    replace('port*(core||excite)*norm(w.X/4.5)','port*(core||excite||probing)*norm(w.X/4.5)')
    replace('+.001*core','+.001*(core||probing)')
    return source


def quantify(off_us):
    c=7.332
    r=163.8
    l=10.e-6
    d=3.42-.4*3.83/r
    pre=(d+r*l)*exp(-off_us/(c*r))-r*l
    return min(27.72,c*(3.78-max(0.,pre)))


def selected(work,period):
    # Upper bound covers a finite 3.42 -> 3.78 set-point change and
    # opposing ESR on every cycle, including immediate relock.
    groups=[]
    first=int(work.name)<3
    gaps=(.4,2.2,5.,10.,15.,25.,50.,80.,150.)if first else(.4,25.)
    tails=(2.2,10.,15.,25.,35.,50.,75.,100.,150.,2000.)if first else(25.,)
    for t,g in product(tails,gaps):
        for lag in ((0.,10.,30.,60.,120.,500.)if (g in (.4,25.) and first)else (0.,)):
            for extra in ((0.,.5)if t in (10.,25.,100.)else(0.,)):
                for c,r,e in ([(7.7,2.97,.002),(7.7,3.7,.120),(34.32,2.97,.120)]
                          if first and t in (10.,25.,50.) and lag==0. else [(7.7,2.97,.002)]):
                    stages=quantify(g+lag+period)
                    amp=extra if extra else .475894
                    groups.append(dict(stage=2,gap_us=g,lag_us=lag,
                           style='tail' if t<=25. else 'slow',charge_uC=stages,
                           extra_A=amp,span_us=stages/amp,R415=r,C408=c,ESR408=e,gate=2,
                           tail_us=0.,initial_A=.475894,initial_us=0.,C411=c,
                           ESR411=.180 if e>.002 else .002,L411_uH=.016 if e>.002 else .002,
                           socket_tail_us=t,design=t<=25. and not extra))
    return groups


def build(p,d,case,style,charge,late,fs):
    q,r=trial.build(p,d,case,style,charge,late,fs)
    data=selected(d,1./fs)
    f=d/'409'
    f.write_text(''.join(a+' '+str(b['socket_tail_us'])+'\n'
             for a,b in zip(f.read_text().splitlines(),data,strict=True)))
    return q,r


def run(dest,work):
    arm=trial.arm
    slot=arm.slot
    old=slot.build,slot.instrument,arm.input_launch.PROFILES,trial.selection
    try:
        arm.input_launch.PROFILES=dict(old[2],**arm.input_ft.TESTS)
        trial.selection=selected
        slot.build=build
        slot.instrument=lambda p,base:rebound(arm.instrument(p,base))
        records=slot.solve(dest,work,'hot',trial.cases,False)
        rows=[]
        for i,(case,r) in enumerate(zip(trial.cases('hot'),records,strict=True)):
            q,_,_,late,fs,*_=case
            require(abs(float(r['logicExtra'])-.0043)<1.e-9 and r['additional_3V3_mA']==1.3,'stress')
            rows.extend(dict(trial=i,VIN=q[3],X_uF=r['xu'],ESR_Y=r['ye'],max_ns=q[7],
                L121_uH=26.4 if i>=3 and (i-3)%6 in (3,4)else 14.08,fs_kHz=fs*1000.,
                aux_kHz=q[4],phase=q[2],late=late,**a)for a in trial.report(work/str(i),1./fs))
        write(dest/'pwm-rebound-HOLD.csv',rows)
    finally:
        slot.build,slot.instrument,arm.input_launch.PROFILES,trial.selection=old
    for t in sorted(set(r['socket_tail_us']for r in rows)):
        group=[r for r in rows if r['socket_tail_us']==t]
        print(t,len(group),sum(not a['within'] for a in group),
              min(a['spare_mA']for a in group),min(a['x_V']for a in group),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
