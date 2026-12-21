"""Protected positive-pulse challenges with actual Q101 and U123 networks.

These are imposed single-pulse sensitivities. The square-wave source is not
a standard automotive waveform and is not a component survival qualification.
"""
from itertools import product
import math,os
from pathlib import Path
import sys
import subprocess
import numpy as np

import inlet
from inlet import write,require
import input_derate as derate
import protection
import rebuild
sys.path.append(str(inlet.D/'tools'))
import d101


def deck(source,z,wire,bank,delay,width,mode,step,initial=12.6):
    # Identical passive protection/control circuit to the retained input
    # challenge. The source is already keyed on. Solve the preceding DC
    # point rather than supplying a gate charge as an initial condition.
    s=inlet.prior()
    def edit(a,b):
        nonlocal s
        require(s.count(a)==1,'surge anchor '+a)
        s=s.replace(a,b)
    edit('CAP_SCALE=1.56',f'CAP_SCALE={bank}')
    edit('CABLE_L=5e-06',f'CABLE_L={wire}u')
    edit('RDS_SCALE=1.67',f'RDS_SCALE={.25 if mode=="low"else 1.67}')
    edit('INPUT_GATE_SLEW 0 6.3n','INPUT_GATE_SLEW 0 '+('6.3n' if bank<1. else '7.3n'))
    edit('0.06999999999999999',str(z-.03))
    fit='low'if mode=='low'else 'cold'
    edit('.model d_input D(Is=1n N=1.3 Rs=.10 Cjo=1e-11)',d101.model(fit))
    edit('BD103 tvs103 0 I={max((v(tvs103)-26.70)/0.31606,0)}',
         'BD103 tvs103 0 I={max((v(tvs103)-29.5)/0.24353,0)}')
    if mode=='open':
        edit('BD103 tvs103 0 I={max((v(tvs103)-29.5)/0.24353,0)}','BD103 tvs103 0 I=0')
    # D103 absolute test anchors are 29.5 V at 1 mA and 38.9 V at
    # 38.6 A. A line between them is a sensitivity, not a guarantee.
    edit('Cdelay allow_d 0 1.4426954167009308e-05',
         f'Cdelay allow_d 0 {delay/math.log(2):.12g}u')
    if mode=='stuck':
        edit('Ballow allow 0 V={v(pvalid)*clip(32000*(v(ptimer)-.999984375),0,1)}',
             'Vallow allow 0 1')
    if mode=='off':
        edit('Ballow allow 0 V={v(pvalid)*clip(32000*(v(ptimer)-.999984375),0,1)}',
             'Vallow allow 0 0')
    ramp=.1
    end=20.+ramp+width
    stop=end+100.
    edit('0 0 1m 0 2m 12 56m 12)',f'0 {initial} 20u {initial} {20+ramp}u {source} {end}u {source} {end+ramp}u {initial})')
    edit('0 0 1m 0 2m 12 200m 12)', '0 12 10u 12)')
    with derate.bias(*derate.GATE):
        gate=protection.follower(9.9,1.,'junction',.8,0.,.10,.003)
    # The precondition is a completed 32 ms key-up. Supply the timer
    # state explicitly. This does not force the gate or charged rail.
    seed="" if mode=="off" else f".ic V(ptimer)=1.01499 V(allow_d)=1\n.nodeset v(allow_d)=1 v(INPUT_GATE)={initial+10} v(INPUT_GATE_DRIVE)={initial+10} v(PROTECTED_12V)={initial-1.} v(vin5)={initial-1.} v(en)={.45*initial}"
    return s+gate+f"""
{seed}
Rsignal VIN5 im_mid 100k
R819 im_mid imon 10k
R813 imon mon_return 10k
R821 mon_return 0 14.3
Cwire im_mid 0 1p
Creturn mon_return 0 1.5p
Cmon imon 0 25p
Bwarning VIN5 0 I={{.001084*clip(v(VIN5)/3.5,0,1)}}
Bdisplay RAW_12V 0 I={{0.}}
Bbuck VIN5 0 I={{v(active)*clip(v(VIN5)/3.5,0,1)*(6.02875/max(3.5,v(VIN5))+.01)}}
.options method=gear maxord=2 reltol=1e-5 abstol=1n vntol=1u
.tran {step}u {stop}u 0 {step}u
.control
run
set numdgt=10
set wr_singlescale
set wr_vecnames
wrdata wave.txt v(raw_12v) v(rev_blocked_12v) v(protected_12v) v(vin5) v(input_gate,protected_12v) v(bias) v(release) v(sense) v(en) v(active) i(vd101) i(vd103) i(vd105) i(vq101) v(ov_bad)
quit
.endc
.end
"""


def case(folder,args):
    source,z,wire,bank,delay,width,mode,step,initial=args
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'model.cir').write_text(deck(*args))
    proc=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b",'model.cir'],cwd=folder,capture_output=True,text=True,timeout=40)
    require(proc.returncode==0 and 'aborted'not in proc.stdout+proc.stderr,proc.stderr[-700:])
    data=np.loadtxt(folder/'wave.txt',skiprows=1)
    t,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,series,avalanche,stage,fet,ov=data.T
    require(t[-1]>=.9999*(120.1+width)*1.e-6 and np.isfinite(data).all(),'truncated positive pulse')
    require(vin[0]<1. if mode=='off'else .7*initial<vin[0]<initial,'pre-event rail '+str(vin[0]))
    idx=np.flatnonzero(t>=20.e-6)
    trips=idx[ov[idx]>.5]
    drop=idx[vgs[idx]<3.]
    def edge(k):return (t[k[0]]*1.e6-20.)if k.size else -1.
    def loss(v):return np.trapezoid(v,t)
    def integral(v,i):return 1.e3*loss(np.maximum(0.,v*i))
    dt=np.diff(t)
    scope=(dt>1.e-11)&(vin[:-1]>=3.5)&(vin[1:]>=3.5)
    slew=np.diff(vin)[scope]/dt[scope]*1.e-6
    hi=np.max(vin)
    above=vin>=3.5
    enlimit=np.min(vin+.3-en)
    low=np.min(sense)
    (folder/'wave.txt').unlink()
    return dict(source_V=source,ohm=z,wire_uH=wire,C_scale=bank,delay_us=delay,hot_us=width,mode=mode,
          step_ns=step*1000.,initial_V=initial,solved_V=vin[0],samples=len(t),peak_raw_V=max(raw),
          peak_D101_V=max(blocked),peak_D103_V=max(out),peak_U121_V=hi,
          precharge_floor_V=vin.min(),TVS_A=max(avalanche),TVS_spare_A=38.6-max(avalanche),
          TVS_mJ=integral(out,avalanche),primary_mJ=integral(blocked,stage),Q101_mJ=integral(blocked-out,fet),
          peak_Q101_A=fet.max(),peak_VDS_V=max(blocked-out),peak_VGS_V=max(vgs),min_VGS_V=min(vgs),
          fuse_A2s=loss(series*series),fuse_peak_A=max(series),OV_trip_us=edge(trips),Q101_off_us=edge(drop),
          rise_V_us=slew.max()if slew.size else 0.,fall_V_us=-slew.min()if slew.size else 0.,
          EN_min=en.min(),EN_aboveVIN=(en-vin).max(),EN_abs_spare=min(.3+en.min(),enlimit),
          EN_to_VIN=np.min((vin-en)[above])if np.any(above)else 0.,EN_to_AG=np.min(en[above])if np.any(above)else 0.,
          Q121_Vgs=np.max(abs(gate-en)),Vbias=bias.max(),Vout=gate.max(),
          INA_min=low,INA_max=sense.max(),sense_absolute=min(low+.3,6.5-sense.max()),
          U121_abs_spare=65.-hi,U121_voltage_room=60.-hi,
          R126_peak_mW=np.max(en*en/1.92),R126_mJ=1.e3*loss(en*en/1920.),
          enabled_at_peak=active[vin.argmax()]>.5)


def cases(pilot=False):
    if pilot:
        for mode in ('normal','off','low','stuck','open'):
            yield (60.,.25,1.,.35,20.,20.,mode,.025,12.6)
        return
    for voltage,z,wire,bank,delay in product((24.,36.,40.,60.,101.,177.),(.25,1.,4.),(1.,10.),(.35,1.56),(6.,20.)):
        yield (voltage,z,wire,bank,delay,20.,'normal',.025,16. if z==4. else 12.6)
    for voltage,mode,width in product((24.,36.,40.,60.,101.,177.),('normal','off','low','stuck','open'),(2.,8.,20.,80.)):
        yield (voltage,.25,1.,.35,20.,width,mode,.025,16.)
    for voltage,delay,step in product((60.,101.,177.),(2.,6.,20.,40.),(.005,.010,.025)):
        yield (voltage,.25,1.,.35,delay,20.,'normal',step,16.)


def run(dest,scratch,pilot):
    q=[]
    for i,a in enumerate(cases(pilot)):
        r=case(scratch/str(i),a)
        q.append(r)
        print(i,r['source_V'],r['mode'],r['peak_U121_V'],r['sense_absolute'],r['EN_abs_spare'],flush=True)
    write(dest/'watch-surge-HOLD.csv',q)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
