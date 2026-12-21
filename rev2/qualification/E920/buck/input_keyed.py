"""Twice-energized front end, including always-tracking and startup-only controls."""
from itertools import product
from pathlib import Path
import os,sys,subprocess
import numpy as np
import input_slew
import inlet
from inlet import require,write
from input_derate import bias,GATE
from protection import follower

NAMES=('native','current','track','slow')
SUPPLIES={'cold':(12.6,'cold',.35,6.3),'heavy':(12.6,'cold',1.56,7.3),
          'upper':(15.9,'low',.35,6.3),'high':(15.9,'low',1.56,7.3)}


def build(name,supply,key,dt,abuse):
    v,diode,bank,gate=SUPPLIES[supply]
    with bias(*GATE):s=inlet.build((v,diode,gate,bank,1,.5),1.084,.90)
    def rewrite(a,b):
        nonlocal s
        require(s.count(a)==1,'inlet program '+a)
        s=s.replace(a,b)
    with bias(*GATE):
        rewrite(inlet.supervisor(),follower(20,1.05,'junction',2.4,0.,.04,.010))
    if name!='native':
        s=input_slew.augment(s,name)
        s='\n'.join(x for x in s.splitlines()if not x.startswith('.nodeset'))+'\n'
    # .055... .070 and .139 ... .153 bracket the forced active load.
    # In the abuse control the 6 W load remains requested at the second
    # UV release. The normal second release goes through a fresh ramp.
    interval='time>.055' if abuse else '((time>.055 && time<.070) || time>.139)'
    rewrite('time>0.055,5.8,',interval+',6.02875,')
    if key=='ignition':
        source=f'0 0 1m 0 2m {v} 153m {v}'
        ignition='0 0 4m 0 5m 12 64m 12 64.01m 0 88m 0 89m 12 148m 12 148.01m 0'
    else:
        # BAT exposed to the same two ramps with IGN standing high.
        stop=1.02 if key=='fast BAT'else 2.0
        source=f'0 0 1m 0 {stop}m {v} 64m {v} 64.01m 0 85m 0 {84.+stop}m {v} 148m {v} 148.01m 0'
        ignition='0 0 .1m 0 .5m 12 153m 12'
    rewrite('VIGN IG breturn PWL(0 0 4m 0 5m 12 64m 12 64.01m 0 69m 0)',
            'VIGN IG breturn PWL('+ignition+')')
    rewrite(f'VBAT BAT breturn PWL(0 0 1m 0 2m {v} 69m {v})',
            'VBAT BAT breturn PWL('+source+')')
    rewrite('.tran 0.5u 69m 0 0.5u',f'.tran {dt}u 153m 0 {dt}u')
    return s


def solve(path,spec):
    path.mkdir(exist_ok=True,parents=True)
    name,supply,key,dt,abuse=spec
    (path/'key.cir').write_text(build(*spec))
    wave=path/'front.txt'
    wave.unlink(missing_ok=True)
    p=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','key.cir'],cwd=path,
                 capture_output=True,text=True,timeout=180)
    (path/'out.log').write_text(p.stdout+p.stderr)
    require(p.returncode==0 and 'aborted'not in p.stdout+p.stderr and wave.exists(),'key run '+str(spec))
    z=np.loadtxt(wave,skiprows=1)
    require(z[-1,0]>.152999 and np.isfinite(z).all(),'truncated key')
    wave.unlink()
    for attempt in (1,2):
        start=.084*(attempt-1)
        t,raw,vin,bias,gate,sense,en,on,fuse,drop,vgs,qid,vds=z[(z[:,0]>=start)&(z[:,0]<=start+.069)].T
        t=t-start
        h=np.diff(t)
        y=on>.5
        rising=t[np.where(np.diff(y.astype(int))>0)[0]+1]
        falling=t[np.where(np.diff(y.astype(int))<0)[0]+1]
        live=(t>=.006)&(t<.064)
        powered=(t>=.056)&(t<.064)
        valid=(h>1.e-11)&(vin[1:]>=3.5)&(vin[:-1]>=3.5)
        delta=np.diff(vin)[valid]*1.e-6/h[valid]
        active=(t>=.004)&(t<.055)
        first=lambda pts:float(pts[0]*1000.)if pts.size else -1.
        rms=(np.trapezoid(fuse[powered]**2,t[powered])/(t[powered][-1]-t[powered][0]))**.5
        peak=max(abs(fuse))
        raw_peak=max(abs(fuse+.9*np.clip((raw-8.)/2.,0.,1.)))
        yield dict(name=name,supply=supply,key=key,step_us=dt,persistent_load=abuse,attempt=attempt,
             samples=len(t),trigger_min=min(raw[live]),trigger_max=max(raw[live]),
             starts=len(rising),stops=len(falling),on_ms=first(rising),off_ms=first(falling),
             retrigger_peak=max(abs(fuse[active])),all_F101=peak,all_F1=raw_peak,
             peak_spare=.79-peak,F1_spare=1.79-raw_peak,
             loaded_RMS=rms,loaded_spare=.59-rms,D101_worst=max(drop),D101_spare=.700-max(drop),
             EN_abs=min(.3+min(en),.3+min(vin-en)),U123_abs=min(.3+min(sense),6.5-max(sense)),
             slew_up=max(delta)if delta.size else 0.,slew_down=-min(delta)if delta.size else 0.,
             loaded_floor=min(vin[powered]),loaded_high=max(vin[powered]),all_VIN=max(vin),
             before_VIN=vin[0],tail_VIN=vin[-1],power_W=6.02875,decision='HOLD')


def trials(pilot=False):
    for spec in product(NAMES,('cold','heavy')if pilot else SUPPLIES,
                          ('ignition',)if pilot else('ignition','BAT','fast BAT'),(.5,),(False,)):
        yield spec
    if pilot:return
    for name in NAMES:
        yield name,'heavy','ignition',.5,True
        yield name,'cold','BAT',.125,False


def run(dest,scratch,pilot=False):
    out=[]
    for n,x in enumerate(trials(pilot)):
        z=list(solve(scratch/str(n),x))
        out.extend(z)
        print(n,x,[(r['starts'],round(r['loaded_floor'],3),round(r['all_F101'],4),
                     round(r['slew_up'],6),round(r['tail_VIN'],3))for r in z],flush=True)
    write((scratch if pilot else dest)/'watch-keyed-HOLD.csv',out)

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
