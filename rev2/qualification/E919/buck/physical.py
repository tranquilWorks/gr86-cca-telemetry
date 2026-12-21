"""Separate R128 current bound under tighter measured full-demand voltage floors.

Keep C162 current, PWM ripple and X displacement.  Re-check the low voltages
with 30 mV more margin. The original constant-current controls are unchanged.
"""
from itertools import product
from pathlib import Path
import sys
import csv
import recorder
import probe
from inlet import HERE,require,write
from comparison import table


def fixed(source):
    text=probe.instrumentation(source,False,.025)
    def edit(old,new):
        nonlocal text
        require(text.count(old)==1,'floor anchor '+old)
        text=text.replace(old,new)
    # Fix the input requirement at 80% conversion and each new floor.
    # Retain the more conservative PWM ripple amplitude and initial charging.
    edit('if(c.causal)', 'if(true)')
    # During dropout preserve the load requested by the original controller.
    # After CORE falls assume an even lower denominator until RUN falls.
    edit('max(3.5,filterX-.030)','(core?4.84:max(3.50,min(4.65,w.X-.030)))')
    edit('max(3.5,filterY-.030)','(core?4.67:max(3.50,min(4.55,w.Y-.030)))')
    edit('prior=digitalSocket*3.46/(.8*4.55);','prior=digitalSocket*3.46/(.8*(core?4.67:max(3.50,min(4.55,w.Y-.030))));')
    edit('ix+=.085*5.10/(.80*4.65);','ix+=sensor;')
    edit('double i128=0,','double minX=100,minY=100, i128=0,')
    edit('if(core)reg128=max(reg128,measured);','''if(core)reg128=max(reg128,measured);
                if(core && (settling || active>0)) {
                    minX=min(minX,w.X); minY=min(minY,w.Y);
                }''')
    edit('peak128_A,peak151_A','minX,minY,peak128_A,peak151_A')
    edit("<<fastForward<<','<<i128", "<<fastForward<<','<<minX<<','<<minY<<','<<i128")
    return text


def run(dest,folder):
    original=recorder.harness
    try:
        recorder.harness=lambda:fixed(original())
        binary=recorder.compile_sim(folder)
    finally:
        recorder.harness=original
    with (HERE/'stimuli.csv').open() as f:
        service=[x['case'] for x in csv.DictReader(f) if x['study']=='service_study']
    trials=[recorder.case(x,3,'X',forced_P_uF=28)for x in service]
    trials+=[recorder.case('hot16',3,m,forced_P_uF=cap,Rpoly_plus_link_ohm=r,TDK_uF=tdk,
                       digital_duty=.55,pwm_kHz=f,phase_cycles=p)
        for cap,r,tdk,p,f,m in product((15.4,28.,68.64),(.03201,.098),(13.2,39.6),(0.,.5),(360,440),'XH')]
    trials+=[recorder.case('hot16',3,'X',forced_P_uF=cap,Rpoly_plus_link_ohm=.065,maxstep_us=dt,
             digital_duty=.55,pwm_kHz=360,phase_cycles=.5) for cap,dt in product((15.4,28.),(.01,.005))]
    out=[]
    for i,row in enumerate(recorder.solve(folder,binary,trials)):
        r=table('runs',folder/str(i))[0]
        x=1000*(float(r['minX'])-4.84)-30
        y=1000*(float(r['minY'])-4.67)-30
        m=930-1000*float(r['core_probe_A'])
        out.append(dict(group='service' if i<32 else 'stress',P_uF=r['fitted_P_uF'],TDK_uF=r['ceramic_uF'],
               X_spare_mV=x,Y_spare_mV=y,core_probe_A=r['core_probe_A'],spare_mA=m,
               conditional_screen=recorder.good(row) and min(x,y,m)>0,**row))
    write(dest/'physical-HOLD.csv',out)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
