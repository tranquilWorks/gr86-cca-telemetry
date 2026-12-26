"""Unfitted U123 release tap on the nonlinear Q121 inlet deck."""
from dataclasses import dataclass,asdict,replace
from itertools import product
import hashlib,os,subprocess
from pathlib import Path
import numpy as np
from controller import HERE,require,write,read
import input_derate as inlet_case
import protection,enabled

@dataclass(frozen=True)
class Config:
    name:str='withdraw'
    series:int=53600  # -1 means the unchanged board load, 0 is a direct tap
    line:float=16.
    end:float=.10
    down:float=.100
    up:float=.020
    stay:float=150.
    ref:int=1
    paired:int=0
    cap:float=25.
    bleed_uA:float=.05
    hard:float=0.
    pulse:int=0
    dt:float=.10
    drive:int=3

def jobs():
    for r in (-1,0,22600,53600):
        for profile in (
           dict(name='cold7',line=7.,end=5.,down=.011),
           dict(name='plateau',end=6.3,down=.0159,stay=500.),
           dict(name='sustain',end=7.,down=.020),
           dict(name='open',end=.1,down=.020),
           dict(name='floor',end=.1,down=.100),
           dict(name='fast',end=.1,down=.250,stay=1.)):
            for s in (1,-1):
                yield Config(series=r,ref=s,**profile)
    for gap in (20,25,50,100,120):
        for r in (22600,53600):
            yield Config(name='trigger',pulse=gap,series=r,ref=-1,dt=.05)
    for r in (0,22600,53600):
        for x in (7.,16.):
            yield Config(name='unpowered',series=r,line=x,end=5.,down=.020,hard=1.,ref=1)
    for x,c in product((1,-1),(25.,50.)):
        for dt in (.1,.025):
            yield Config(name='refine',end=0.,down=.25,stay=1.,ref=x,dt=dt,cap=c,
                         bleed_uA=.50,drive=10,paired=1)

def deck(c):
    # Both polarities follow the issued inlet deck. The high threshold
    # end is least favorable at 7 V, the low end stresses the cold drain.
    s=c.ref
    with inlet_case.bias(*inlet_case.GATE):
        block=protection.follower(20. if s>0 else 9.9,1.,'junction',2.4 if s>0 else .8,
                   30e-6,.04 if s>0 else .10,c.drive*.001)
        block,values=enabled.install(block,(s,-s,-s,-s),2000.*(1-.04*s),
                                     680000.*(1+.04*s),s*.2e-6)
    ra=16000.*(1+.00235*s)+.05*s
    rb=3090.*(1-.0125*s)-.05*s
    if c.series<0:
        block+='Emid MID 0 RELEASE 0 0\nEtip TIP 0 RELEASE 0 0\n'
    else:
        old='R125 RELEASE 0 19.1k'
        require(old in block,'release anchor')
        branch=f'''R125A RELEASE MID {ra}
R125B MID 0 {rb}
Cpilot MID 0 {c.cap}p
Itap MID 0 {s*25.e-9}
R142 MID TIP {max(.001,c.series*(1+.0125*s))}
Cmonitor TIP 0 {c.cap}p
Itip TIP 0 {s*c.bleed_uA}u'''
        if c.hard:
            # A hypothetical pin clamped to ground while X is absent.
            # Keep it clamped for the entire test, independently of PWM.
            branch+='\nRhard TIP 0 5'
        block=block.replace(old,branch)
    origin=2400.
    if not c.pulse:
        down=(c.line-c.end)/c.down
        up=(c.line-c.end)/c.up
        last=origin+down+c.stay+up
        rise=f'{origin+down}u {c.end} {origin+down+c.stay}u {c.end} {last}u {c.line}'
    else:
        last=origin+c.pulse
        rise=f'{last}u {c.line}'
        block+=f'''Vpulse tres 0 PWL(0 0 {origin}u 0 {origin+.01}u 1 {last}u 1 {last+.01}u 0)
Baux RELEASE 0 I={{clip(v(RELEASE)/50,0,.003)*v(tres)}}
'''
    stop=last+1500.
    txt=f"""E920 unissued ADC-independent dual qualification
.param CAP_SCALE={1.56 if s>0 or c.paired else .35}
.func clip(x,a,b) {{min(max(x,a),b)}}
Vlogic one 0 1
Vrail VIN5 0 PWL(0 0 {c.line/c.up}u {c.line} {origin}u {c.line} {rise})
{block}
.options method=gear maxord=2 reltol=1e-5 abstol=1n vntol=1u
.tran {c.dt}u {stop}u 0 {c.dt}u
.control
run
set numdgt=11
set wr_singlescale
set wr_vecnames
wrdata channels.txt v(vin5) v(bias) v(release) v(mid) v(tip) v(sense) v(en) v(active) i(vprobe) v(enabled)
quit
.endc
.end
"""
    return txt,origin,last,stop

def measure(folder,sig,c):
    txt,origin,last,stop=deck(c)
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'circuit.cir'
    path.write_text(txt)
    cmd=[os.environ.get('NGSPICE','ngspice'),'-n','-b',path.name]
    rec=subprocess.run(cmd,cwd=folder,capture_output=True,timeout=600,text=True)
    tfile=folder/'channels.txt'
    require(rec.returncode==0 and tfile.exists() and 'aborted'not in (rec.stdout+rec.stderr).lower(),
            str(sig)+' '+rec.stderr[-400:])
    t,vin,vd,gate,mid,tip,sv,en,enabled_now,ichannel,uv=np.loadtxt(tfile,skiprows=1).T
    t*=1e6
    require(t[-1]>stop-.05 and np.all(np.diff(t)>0.),'incomplete pulse solve')
    # Keep raw solver extrema. Threshold times are bracketed by the maximum
    # output step. Independent resistance comparisons are not a debounce model.
    def first(condition):
        ids=np.flatnonzero(condition)
        return float(t[ids[0]])if ids.size else -1.
    before=first(enabled_now>.5)
    on=(enabled_now>.5).astype(int)
    count=int((np.diff(on)==1).sum())
    search=t>=origin
    def at(condition):
        return first(search&condition)
    clear=at(enabled_now<.50)
    trigger=at(tip<=.352)
    rebound=first((t>trigger)&(tip>.352))if trigger>=0. else -1.
    release=at(gate<=.25)
    pickup=at((t>=last)&(tip>=.439))
    width=(rebound-trigger if rebound>=0. else 0.)
    hold=(t>origin-100.)&(t<origin)
    late=t>stop-100.
    q=dict(index=sig,**asdict(c),signature=hashlib.sha256(txt.encode()).hexdigest(),
        points=len(t),first_on_us=before,turn_on_events=count,
        start_high_V=float(en[hold].min()),end_high_V=float(en[late].min()),
        started=int(on[hold].min()),resumed=int(on[late].min()),deasserted=int(clear>=0.),
        out_le025_us=release-origin if release>=0. else '',
        first_off_us=clear-origin if clear>=0. else '',
        first_tip_us=trigger-origin if trigger>=0. and c.series>=0 else '',
        tip_vs_EN_us=trigger-clear if min(trigger,clear)>=0. and c.series>=0 else '',
        renewed_after_us=pickup-last if pickup>=0. else '',
        low_width_us=width if c.series>=0 else '',
        under100=width<100. and c.series>=0 and clear>=0.,
        lowEN=float(en.min()),peakEN=float(en.max()),worst_ENabove=float((en-vin).max()),
        lowVGS=float((gate-en).min()),highVGS=float((gate-en).max()),lowINA=float(sv.min()),
        peak_INA=float(sv.max()),lowRELEASE=float(gate.min()),highRELEASE=float(gate.max()),
        lowMid=float(mid.min()),peakMid=float(mid.max()),lowTip=float(tip.min()),peakTip=float(tip.max()),
        charge_tip_uA=float((tip/5.).max())*1e6 if c.hard else '',
        reverse_A=float((-ichannel).max()),peak_A=float(ichannel.max()),
        absEN_mV=float(min(np.min(en)+.30,np.min(vin-en)+.30)*1000.))
    tfile.unlink()
    return q

def solve(dest,full):
    jobs_list=list(jobs())
    if full:
        data=[measure(dest/'gate'/str(i),i,c) for i,c in enumerate(jobs_list)]
    else:
        data=read(HERE/'gate-HOLD.csv')
    require(len(jobs_list)==len(data),'gate decks')
    for i,(c,r) in enumerate(zip(jobs_list,data,strict=True)):
        sig=hashlib.sha256(deck(c)[0].encode()).hexdigest()
        require(i==int(r['index'])and sig==r['signature']and r['name']==c.name,'gate signature')
    write(dest/'gate-HOLD.csv',data)
    return data

