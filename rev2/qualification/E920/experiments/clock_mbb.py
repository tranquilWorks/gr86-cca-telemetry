"""Evaluate a make-before-break clock path and a pre-emptive socket clamp.

No driver timing, accepted current, TX phase or DUT configuration is changed.
The shunt is a hypothetical branch, with its threshold and driver still open.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import io
from itertools import product
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

import clock_cut as fault
import clock_receiver as rx

FILE=Path(__file__).with_name('clock-overlap-HOLD.csv')
DIN=FILE.with_name('clock-make-HOLD.csv')


def edit(raw,part,replacement):
    lines=[x for x in raw.splitlines() if x.startswith(part+' ')]
    assert len(lines)==1,(part,lines)
    return raw.replace(lines[0]+'\n',replacement+'\n')


def loads():
    # Total extra to ground at the common node. Do not add 55 pF twice.
    for pf in (35.,55.,70.):
        for ron in (.8,2.):
            yield 'MBB',pf,ron
    for pf in (.5,1.,2.,3.75,6.,10.):
        yield 'shunt',pf,0.


def setup(k):
    kind,pf,ron,i,ps=k
    col,n,old,metric,prior,p,loads=rx.originals()[i]
    raw,extra=rx.driver.deck(rx.driver.routes(),dict(p,step_ps=ps))
    assert extra==loads and not p['heavy']
    card=loads['clk_media_pF']
    total=loads['clk_pF']
    if kind=='MBB':
        raw=edit(raw,'Rclkmux',f'Rclkmux clkc clkmid {ron}')
        raw=edit(raw,'Cclkin',f'Cclkin clkc 0 {pf/2}p')
        raw=edit(raw,'Cclkout',f'Cclkout clkd 0 {pf/2}p')
        total+=pf-7.5
    else:
        raw=edit(raw,'Cclkout',f'Cclkout clkd 0 {3.75+pf}p')
        total+=pf
    raw=rx.ladder(rx.isolated(raw),ps*4.)
    assert raw.count('method=trap')==1
    raw=raw.replace('method=trap','method=gear maxord=2')
    actual=rx.simulate(raw)[metric]
    before=old[col+'_spare_ns']
    revised=before+(actual-prior)*(-1. if col=='setup' else 1.)
    return dict(trial=kind,load_pF=pf,pass_ohm=ron or p['Rclk'],case=n,check=col,
        step_ps=ps,media_pF=card,total_pF=total,original_ns=prior,now_ns=actual,
        original_spare_ns=before,spare_ns=revised,deck=sha256(raw.encode()).hexdigest(),status='HOLD')


def timing():
    for values,j,ps in product(loads(),(0,1),(5.,2.5)):
        yield (*values,j,ps)


def options():
    # Make the new path conductive before any loss of the old path.
    # Delay calibration, propagation to J801 and charge still matter.
    for trial,ohm,lead in (('MBB',150.,1.),('MBB',22.,1.),('MBB',22.,7.),
                          ('MBB',22.,15.),('shunt',22.,1.),('shunt',22.,7.),
                          ('shunt',12.,7.),('shunt',12.,15.)):
        for move,phase in (('H',0.),('L',0.),('fall',2.5),('rise',.75),
                           ('rise',2.5),('rise',4.5),('rise',9.)):
            for drive,card in ((20.,19.46696951005),(25.,1.)):
                yield dict(trial=trial,ohm=ohm,lead_ns=lead,move=move,phase_ns=phase,
                    drive_mA=drive,card_pF=card,MHz=20.1,injected_pC=0.,step_ps=5.)
    for trial,load,q,f,move in product(('MBB','shunt'),(1.,19.46696951005),
            (-1.,1.,20.),(10.05,20.1),('H','L')):
        yield dict(trial=trial,ohm=22.,lead_ns=7.,move=move,phase_ns=0.,
                   drive_mA=25.,card_pF=load,MHz=f,injected_pC=q,step_ps=5.)
    for trial,drive,lead in product(('MBB','shunt'),(20.,25.),(1.,7.,15.)):
        yield dict(trial=trial,ohm=22.,lead_ns=lead,move='rise',phase_ns=2.5,
              drive_mA=drive,card_pF=19.46696951005 if drive==20 else 1.,MHz=20.1,
              injected_pC=0.,step_ps=2.5)


def network(x):
    mm=x['trial']=='MBB'
    drive=x['drive_mA']
    res=(2. if drive==20. else .8) if mm else (16. if drive==20. else 2.)
    tol=1.033 if drive==20. else .967
    # Add 25 ns to the DC plateau before both clocks, the source break,
    # the current injection and the transient endpoint. Keep card size.
    edge=.25
    p=x['step_ps']
    damp=x.get('damp_ohm',0.)
    raw,stop,volts=fault.circuit(move=x['move'],MHz=x['MHz'],phase=x['phase_ns'],
        drive=drive,source=x.get('source_ohm',47.),damp=damp,card=x['card_pF'],delay=edge,transfer=.13,v=3.46,ps=p,ron=res,tol=tol)
    stop+=25.
    first=stop-edge
    joined=first-x['lead_ns']
    assert joined>edge
    start=30.+(250./x['MHz'] if x['move'] in ('H','L') else 0.)
    source,=[s for s in raw.splitlines() if s.startswith('Vref ')]
    tokens=source.split()
    assert abs(float(tokens[5][:-1])+25.-start)<1.e-7 and tokens[5].endswith('n')
    tokens[5]=f'{start}n'
    raw=edit(raw,'Vref',' '.join(tokens))
    raw=edit(raw,'Vold',f'Vold old 0 PWL(0 1 {first}n 1 {stop}n 0)')
    raw=edit(raw,'Ikick',f"Ikick 0 mid PULSE(0 {x['injected_pC']/.45}m {stop}n .05n .05n .4n 1u)")
    raw=edit(raw,'tran',f'tran {p}p {stop+100.}n 0 {p}p')
    rise=f'PWL(0 0 {joined-edge}n 0 {joined}n 1)'
    if mm:
        raw=edit(raw,'Vnew','Vnew new 0 '+rise)
        raw=edit(raw,'Cmuxin','Cmuxin c 0 27.5p')
        raw=edit(raw,'Cmuxout','Cmuxout d 0 13.75p')
        raw=edit(raw,'Cdie','Cdie mid 0 13.75p')
        raw=edit(raw,'Cleg','Cleg leg 0 18p')
        raw=edit(raw,'R822',f"R822 leg 0 {x['ohm']*tol}")
        meter='i(Vclamp)'
    else:
        # Ideal 1 pF independent shunt immediately at the clock connector.
        # Keep U806 clamp engagement after a separate 30 ns open interval.
        raw=edit(raw,'Vnew',f'Vnew new 0 PWL(0 0 {stop+30.}n 0 {stop+30.+edge}n 1)')
        raw=edit(raw,'Ccard','\n'.join([
           f"Ccard j 0 {x['card_pF']}p",'Cextra j 0 1p','Vtrig trig 0 '+rise,
           'Vearly j port 0','Lext port drain .65n',
           f"Bpre drain 0 I=V(drain)*(1e-10+V(trig)/{x['ohm']*tol})"]))
        meter='i(Vearly)'
    raw=edit(raw,'wrdata','wrdata clock.dat v(j) v(c) v(d) v(ref) i(Vgate) i(Vprobe) '+meter)
    if damp:
        raw=raw.replace('v(c) v(d) v(ref)','v(c) v(diepin) v(ref)')
        assert 'v(diepin) v(ref)' in raw
    return raw,first,joined,volts


def trip(x,build=network):
    raw,first,joined,volts=build(x)
    with TemporaryDirectory() as tmp:
        Path(tmp,'test.cir').write_text(raw)
        job=subprocess.run([os.getenv('NGSPICE','ngspice'),'-n','-b','test.cir'],
                 cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=300)
        path=Path(tmp,'clock.dat')
        if job.returncode or 'aborted' in job.stdout.lower() or not path.exists():
            raise ValueError((x,job.stdout[-1100:]))
        data=np.loadtxt(path,skiprows=1,unpack=True)
    t,j,c,d,ref,passing,drive,sink=data
    t*=1.e9
    assert (t[-1]>=first+100.249 and np.isfinite(data).all() and
            np.all(np.diff(t)>0.) and np.max(np.diff(t))<x['step_ps']*.001001)
    assert abs(ref[0]-volts)<1.e-7
    lo=.25*3.41
    high=.625*3.41
    swing,low,peak,threshold,quiet=fault.witness(t,j,first,t[-1],lo,high)
    after=np.r_[np.interp(first,t,j),j[t>first]]
    before=np.flatnonzero(j>=lo)
    last=float(t[before[-1]+1]) if len(before) else 0.
    return dict(**x,first_V=after[0],highest_post_V=after.max(),post_rise_mV=swing,
            quiet_ns=quiet,threshold_V=threshold,low_spare_mV=(lo-after.max())*1.e3,
            low_after_join_ns=max(0.,last-joined),to80_ns=80.-max(0.,last-joined),
            receiver_min_V=j.min(),receiver_max_V=j.max(),port_min_V=min(c.min(),d.min()),
            port_max_V=max(c.max(),d.max()),contact_mA=np.abs(passing).max()*1.e3,
            drive_mA_peak=np.abs(drive).max()*1.e3,clamp_mA=np.abs(sink).max()*1.e3,
            deck=sha256(raw.encode()).hexdigest(),status='HOLD')


def emit(rows):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:format(float(v),'.11g') if isinstance(v,(float,np.floating)) else v
                         for k,v in row.items()})
    return out.getvalue().encode()
