"""Validate a fresh ramp against an early 6 W demand on the second key cycle.

No software timeout credit. Clock the second load request from U121 enable,
including an instantaneous restart and the shortest installed soft start.
Use an explicit upstream switch-source current instead of granting credit
for the maximum pullup alone. All old "keyed" controls remain mandatory.
"""
from itertools import product
from pathlib import Path
import os,sys,subprocess
import numpy as np
import input_keyed as key
from inlet import require,write


def cases():
    for site,driver,delay in product(('cold','heavy','upper','high'),(20.,60.),
                                      (0.,.125,.25,.5,1.,2.,4.,6.,8.19,9.)):
        yield site,driver,delay,.50,3.20
    for site,driver,delay in product(('cold','heavy'),(20.,35.,60.),(0.,8.19,9.)):
        yield site,driver,delay,.125,3.20
        yield site,driver,delay,.50,6.02875


def fixed_cases():
    for site,driver,delay in product(('cold','heavy','upper','high'),(20.,60.),(0.,1.,2.,8.19,9.)):
        yield site,driver,delay,.50,3.20
    for driver,delay in product((20.,35.,60.),(8.19,9.)):
        yield 'heavy',driver,delay,.125,3.20


def probe(dest,site,pull,delay,dt,challenge,ideal=False):
    s=key.build('native',site,'ignition',dt,True)
    def swap(a,b):
        nonlocal s
        require(s.count(a)==1,'restart fixture '+a)
        s=s.replace(a,b)
    swap('IUP=60u',f'IUP={pull:g}u')
    if ideal:
        # The original finite on-resistance leaves 1 ppm of reset
        # current. Remove it only in this independent early-clock trial.
        swap('v(active)*1u*clip(101-100*v(ramp),0,1) - (1-v(active))*v(ramp)/10',
             'if(v(active)>.5,1u*clip(101-100*v(ramp),0,1),-v(ramp)/10)')
    swap('if(time>.055,6.02875,min(1,v(ramp))*(if(v(ramp)<1,2.3,1.15)))',
         f'if((time>.055 && time<.070) || (time>.084 && v(ramp)>={delay:.9g}/9),6.02875,'+
         f'min(1,v(ramp))*(if(v(ramp)<1,{challenge},1.15)))')
    swap(' v(rev_blocked_12v,protected_12v)\nquit',
         ' v(rev_blocked_12v,protected_12v) v(ramp) v(watts) v(protected_12v)\nquit')
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'key.cir').write_text(s)
    wave=dest/'front.txt'
    wave.unlink(missing_ok=True)
    p=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','key.cir'],cwd=dest,
                 capture_output=True,text=True,timeout=180)
    (dest/'out.log').write_text(p.stdout+p.stderr)
    require(p.returncode==0 and 'aborted'not in p.stdout+p.stderr and wave.exists(),'restart solve')
    z=np.loadtxt(wave,skiprows=1)
    require(z[-1,0]>.152999 and np.isfinite(z).all(),'truncated repeat')
    wave.unlink()
    t,raw,vin,bias,gate,sense,en,on,fuse,drop,vgs,qid,vds,ramp,watts,out=z.T
    y=on>.5
    rising=np.where(np.diff(y.astype(int))>0)[0]+1
    falling=np.where(np.diff(y.astype(int))<0)[0]+1
    require(len(rising)>=2 and len(falling)>=1,'no repeat')
    start=rising[1]
    full=start+np.where(watts[start:]>6.02874)[0][0]
    phase=(t>=.084)&(t<=.148)
    sample=(t>=t[start])&(t<=.1479)
    first_vin=t[np.where(phase&(vin>=10.))[0][0]]
    gate_on=t[np.where(phase&(vgs>=9.99))[0][0]]
    rms=lambda m:np.sqrt(np.trapezoid(fuse[m]**2,t[m])/(t[m][-1]-t[m][0]))
    i=start+np.argmax(abs(fuse[start:]))
    return dict(profile=site,pull_uA=pull,requested_ms=delay,step_us=dt,ramp_W=challenge,
          starts=len(rising),stops=len(falling),unpowered_ms=(t[start]-t[falling[0]])*1000.,
          gate_set_ms=(gate_on-t[start])*1000.,to10_ms=(first_vin-t[start])*1000.,
          command_ms=(t[full]-t[start])*1000.,first_gate_V=vgs[start],at_command_V=vin[full],
          command_gate_V=vgs[full],minimum_active_V=min(vin[sample]),clear_ramp=ramp[start],
          peak_age_ms=(t[i]-t[start])*1000.,peak_V=vin[i],peak_W=watts[i],branch_at_peak=fuse[i],
          peak=max(abs(fuse[phase])),after=max(abs(fuse[start:])),RMS=rms(sample),
          peak_spare=.79-max(abs(fuse[phase])),rms_spare=.59-rms(sample),
          D101_spare=.700-max(drop[phase]),F1_spare=1.79-max(abs(fuse[phase]+.9)),
          decision='HOLD')


def run(dest,scratch,ideal=False):
    rows=[]
    for i,case in enumerate(fixed_cases()if ideal else cases()):
        r=probe(scratch/str(i),*case,ideal=ideal)
        print(i,case,'start',r['starts'],*[round(r[k],5)for k in ('command_ms','peak','RMS','at_command_V')],flush=True)
        rows.append(r)
    write(dest/('watch-fresh-HOLD.csv'if ideal else 'watch-restart-HOLD.csv'),rows)

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'fresh'in sys.argv[3:])
