"""Independent shunt probe, including the signed current into the X bypass."""
from pathlib import Path
import csv
import sys
from itertools import product
import recorder
from inlet import HERE, require, write
from comparison import table


def instrumentation(text,causal,link):
    # Preserve the normal transfer gate in the plant. Add a separate probe
    # at R128 before X capacitance and record the link loss upper bound.
    def edit(old,new):
        nonlocal text
        require(text.count(old)==1,'probe anchor '+old)
        text=text.replace(old,new)
    edit('double sdpeak=-1,','double i128=0,i151=0,peak128=0,reg128=0,write128=0,cycle128=0;\n    double sdpeak=-1,')
    edit('double meanfb=0,subtime=0;','double meanfb=0,subtime=0,linkSum=0;')
    edit('                double da=min(25-avgTime,h);','''                // T-X is a physical 25 mOhm series path in the X Norton model.
                double shunt=(w.T-w.X)/.025;
                double measured=shunt+w.S/w.dividerR;
                i128=max(i128,abs(shunt));i151=max(i151,abs(w.ycurrent));
                if(settling) peak128=max(peak128,measured);
                if(writing || resumed) write128=max(write128,measured);
                if(core)reg128=max(reg128,measured);
                linkSum+=measured*h;
                double da=min(25-avgTime,h);''')
    edit('        m.peakCycle=max(','''        if(core)cycle128=max(cycle128,linkSum/T);
        m.peakCycle=max(''')
    edit('skipped_cycles,termination','skipped_cycles,peak128_A,peak151_A,sd_probe_A,core_probe_A,write_probe_A,cycle_probe_A,termination')
    edit("<<fastForward<<','<<(t<6700000", "<<fastForward<<','<<i128<<','<<i151<<','<<peak128<<','<<reg128<<','<<write128<<','<<cycle128<<','<<(t<6700000")
    if causal:
        edit('if(c.causal)', 'if(true)')
        edit('prior=digitalSocket*3.46/(.8*4.55);',
             'prior=digitalSocket*3.46/(.8*max(3.5,filterY-.030));')
        edit('ix+=.085*5.10/(.80*4.65);','ix+=sensor;')
    if link!=.025:
        edit('double rTX=.023+.002',f'double rTX={link}')
        edit('shunt=(w.T-w.X)/.025',f'shunt=(w.T-w.X)/{link}')
    return text


def evaluate(folder,causal,link):
    original=recorder.harness
    try:
        recorder.harness=lambda:instrumentation(original(),causal,link)
        binary=recorder.compile_sim(folder)
    finally:
        recorder.harness=original
    with (HERE/'stimuli.csv').open() as f:
        service=[q['case']for q in csv.DictReader(f) if q['study']=='service_study']
    jobs=[recorder.case(x,1,'X')for x in service]
    jobs += [recorder.case('hot16',3,'X',forced_P_uF=cap,Rpoly_plus_link_ohm=r,TDK_uF=tdk,
                          digital_duty=u,pwm_kHz=360,phase_cycles=phase)
            for cap,r,tdk,phase,u in product((15.4,28.,35.,44.),(.03201,.065,.098),
                                             (13.2,16.5,39.6),(0.,.5),(.55,.62))]
    if causal:
        jobs.extend(recorder.case('hot16',3,'X',forced_P_uF=cap,Rpoly_plus_link_ohm=.065,
            maxstep_us=dt,digital_duty=.55,pwm_kHz=360,phase_cycles=.5)
            for cap,dt in product((15.4,28.),(.010,.005)))
    if link!=.025:
        jobs=[recorder.case(n,3,'X',digital_duty=.55,pwm_kHz=360)
              for n in ('service14','hot16','lumped16','upperLowC16','crankLow','maxLDO')]
    outcomes=recorder.solve(folder,binary,jobs)
    data=[]
    for i,(case,row) in enumerate(zip(jobs,outcomes,strict=True)):
        r=table('runs',folder/str(i))[0]
        data.append(dict(model='coupled' if causal else 'forced',link_ohm=link,
            group='alternative' if link!=.025 else 'service' if i<len(service) else 'probe',P_uF=r['fitted_P_uF'],
            TDK_uF=r['ceramic_uF'],sd_probe_A=r['sd_probe_A'],core_probe_A=r['core_probe_A'],
            write_probe_A=r['write_probe_A'],cycle_probe_A=r['cycle_probe_A'],
            peak128_A=r['peak128_A'],peak151_A=r['peak151_A'],
            bound128_mW=23*float(r['peak128_A'])**2,bound151_mW=159*float(r['peak151_A'])**2,
            inclusive_shunt_spare_mA=930-1000*float(r['core_probe_A']),**row))
    return data


def run(dest,folder):
    data=[]
    for i,(causal,link) in enumerate(((False,.025),(True,.025),(False,.055),(False,.080))):
        data.extend(evaluate(folder/str(i),causal,link))
    write(dest/'shunt-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
