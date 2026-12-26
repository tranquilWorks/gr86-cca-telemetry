"""Issued board launch families and secondary capacitor-current checks."""
from itertools import product
from pathlib import Path
import sys
from inlet import write,require
import input_launch
import input_samples
from input_tps import build,instrument
from input_watch import alarm,LEGS
from input_network import ports
from input_coupled import read_stats,kernel
import physical
import recorder


def launches(label):
    freq={490.:570.,775.:1090.,620.:800.,560.:580.,620.34739454:800.,690.:1060.}
    style={'none':'hot','series':'hot','thin':'flat','lowR':'cold','highR':'quarter'}
    # Keep all published SD pulse profiles and relative phases. Replace
    # the absent oscillator supply variants with startup slope variants.
    for case in input_launch.launches(label,'none'):
        name,hi,phase,vin,clock,ac,edge,step,selector=case
        yield (name,hi,phase,vin,freq[clock],ac,edge,step,'none'),style[selector],\
               233.392 if selector=='thin' else 208.618,0 if selector!='lowR' else 1,\
               .56 if clock==560. or selector=='lowR' else .44,None,None,0.


def storage(label):
    # Retain the 117 terminal-current extremes at both storage values, both
    # phases, opposing C162 impedance, and add adverse C162 dissipation.
    for f,bulk,esr,phase in product((570.,1090.),(376.,564.),(.001,.040,.072,.080,.100,.120),(0.,.5)):
        case=('1V8',True,phase,16.,f,'resonant',3.,25.,'none')
        yield case,'hot',233.392,0,.44,bulk,esr,0.
    if label=='hot':
        for f,phase,extra in product((570.,580.,800.,950.,1060.,1090.),(0.,.25,.5,.75),(.001,.010)):
            case=('immediate',True,phase,16.,f,'resonant',3.,25.,'none')
            yield case,'hot',208.618,0,.44,376.,.080,extra


def solve(dest,scratch,label,tests,pilot):
    p=ports(dest,label)
    base=recorder.harness
    jobs=[];info=[]
    with alarm(LEGS):
        kernel.cache_clear()
        for i,(case,style,charge,late,fs,bulk,esr,extra) in enumerate(tests(label)):
            if pilot and (label!='hot'or i not in (0,1,8,10,18,20,39,40,85,86)):continue
            d=scratch/str(len(jobs))
            job,r=build(p,d,case,style,charge,late,fs)
            if bulk:
                job['network'].update(yu=bulk,ye=esr,logicExtra=.003+extra)
            jobs.append(job)
            info.append(dict(index=i,additional_3V3_mA=extra*1e3,**r))
        kernel.cache_clear()
    if not jobs:return []
    try:
        recorder.harness=lambda:instrument(p,base)
        rows=physical.solve(scratch,jobs)
    finally:
        recorder.harness=base
    for i,(r,row)in enumerate(zip(info,rows,strict=True)):
        d=scratch/str(i)
        r.update(input_samples.measurements(d,row))
        r.update(read_stats(d))
        r.update(row)
        dose=jobs[i]['card']*3.46*float(row['attempts'])
        require(abs(r['dose_uC']-dose)<1e-5,'full socket charge')
        require(abs(r['rush_mA']-r['expected_rush_mA'])<1e-4,'rush envelope')
        r['profile_ok']=(r['contact_installed'] and .1<=r['host_ms']<=35 and
              r['dwell_ms']>=20 and r['t90_ms']<=75.72640001 and
              r['expected_rush_mA']<=34.632*3.46*1000/6627+1.e-11)
    return info


def run(dest,scratch,pilot=False):
    for name,tests in [('launch',launches),('storage',storage)]:
        q=[]
        for label in ('hot','fine','shift','cold'):
            q+=solve(dest,scratch/name/label,label,tests,pilot)
        write(dest/f'pwm-{name}-HOLD.csv',q)
        for subset in sorted({r['profile_ok']for r in q}):
            y=[r for r in q if r['profile_ok']==subset]
            print(name,subset,len(y),sum(not r['conditional_screen']for r in y),
                  min(r['shunt_spare_mA']for r in y),max(r['C162_write_RMS_A']for r in y),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
