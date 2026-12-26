"""Slow shunt edges and positive local clamp bias. Circuit screen, not a switch model."""
import argparse
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import clock_mbb as mb

FILE=Path(__file__).with_name('clock-shunt-HOLD.csv')


def branch(x):
    raw,first,joined,level=mb.network(x)
    # 200k/8.20k with a storage capacitor charged while the switch is off.
    # Sample actual starting voltage, including the separate empty control.
    # A 70 mV bias could keep feedthrough away from the operating floor.
    # Approximate a finite sink with a *linear conductance* transition.
    start=joined-x['slope_ns']
    assert start>0 and x['trial']=='shunt'
    raw=mb.edit(raw,'Vtrig',f'Vtrig trig 0 PWL(0 0 {start}n 0 {joined}n 1)')
    raw=mb.edit(raw,'Cextra',f"Cextra j 0 {x['shunt_pF']}p")
    if x['bias_mV']>0:
        # Two-resistor equivalent, local reference at the pre-cut DC
        # voltage. Initialize from DC to avoid a false hot-switch source.
        pedestal=x['bias_mV']*.001
        raw=mb.edit(raw,'Bpre','\n'.join([
            f'Vbias bias 0 {pedestal}','Rbias bias src 7877.04',
            'Cstore src 0 80n',
            f"Bpre drain src I=V(drain,src)*(1e-10+V(trig)/{x['ohm']*(1.033 if x['drive_mA']==20 else .967)})"]))
    if x['position']!='socket':
        node='diepin' if x['position']=='near' else 'd'
        raw=mb.edit(raw,'Vearly',f'Vearly {node} port 0')
        raw=mb.edit(raw,'Cextra',f"Cextra {node} 0 {x['shunt_pF']}p")
    return raw,first,joined,level


def options():
    # One pre-emption attempt in parallel with the existing 150 ohm clamp.
    # Keep simultaneous extremes and compare both ends of the clock path.
    for (bias,shunt,slope),position,drive,(move,phase) in product(
        ((0.,4.,2.),(0.,4.,5.),(130.,4.,5.),(130.,4.,10.),(130.,2.5,10.)),
        ('port','socket'),(20.,25.),(('H',0.),('L',0.),('fall',2.5),
             ('rise',.75),('rise',2.5),('rise',4.5),('rise',9.))):
        yield dict(trial='shunt',ohm=22.,lead_ns=7.,move=move,phase_ns=phase,
                   drive_mA=drive,card_pF=19.46696951005 if drive==20 else 1.,
                   MHz=20.1,injected_pC=0.,step_ps=5.,bias_mV=bias,
                   shunt_pF=shunt,slope_ns=slope,position=position)
    for bias,charge,drive,position,f,move in product((70.,130.),(-2.,2.),(20.,25.),
                         ('port','socket'),(10.05,20.1),('H','L')):
        yield dict(trial='shunt',ohm=22.,lead_ns=7.,move=move,phase_ns=0.,
                   drive_mA=drive,card_pF=19.46696951005 if drive==20 else 1.,
                   MHz=f,injected_pC=charge,step_ps=5.,bias_mV=bias,
                   shunt_pF=4.,slope_ns=10.,position=position)


def split():
    for (drive,pos,src,damp,q),(move,phase) in product(product(
           (20.,25.),('out','near'),(33.,47.),(22.,39.),(-2.,0.,2.)),
           (('H',0.),('L',0.),('fall',2.5),('rise',.75),('rise',2.5),('rise',9.))):
        yield dict(trial='shunt',ohm=22.,lead_ns=7.,move=move,phase_ns=phase,
            drive_mA=drive,card_pF=19.46696951005 if drive==20 else 1.,
            MHz=20.1,injected_pC=q,step_ps=5.,bias_mV=130.,
            shunt_pF=4.,slope_ns=10.,position=pos,source_ohm=src,damp_ohm=damp)


def solve(x):
    first=[]
    for step in (x['step_ps'],2.5,1.25):
        try:
            row=mb.trip(dict(x,step_ps=step),branch)
        except ValueError as exc:
            if 'Timestep too small' not in str(exc):
                raise
            first.append(str(step))
            continue
        row.update(stalled_ps=' '.join(first))
        return row
    raise RuntimeError(x)


def timings():
    for node,source,damp,pf,i,ps in product(('near','out'),(33.,47.),(22.,39.),
                                        (1.,2.5,4.),(0,1),(5.,2.5)):
        yield node,source,damp,pf,i,ps


def receiver(k):
    node,source,damp,pf,i,ps=k
    col,n,old,metric,prior,p,loads=mb.rx.originals()[i]
    raw,extra=mb.rx.driver.deck(mb.rx.driver.routes(),dict(p,step_ps=ps))
    assert extra==loads and not p['heavy']
    card=loads['clk_media_pF']
    total=loads['clk_pF']+pf+.32
    tol=p['R807']/47.
    raw=mb.edit(raw,'R807',f'R807 clka clkar {source*tol}')
    raw=mb.edit(raw,'Lclkswitch','Lclkswitch clkbridge isol .65n')
    contact='isol' if node=='near' else 'clkd'
    raw=mb.edit(raw,'Cclkout','\n'.join(['Cclkout isol 0 3.75p',
         'Cextra1 isol 0 .16p',f'Rextra isol lead {damp*tol}',
         'Lextra lead clkd .35n','Cextra2 clkd 0 .16p',f'Cshunt {contact} 0 {pf}p']))
    raw=mb.rx.ladder(mb.rx.isolated(raw),ps*4.)
    assert raw.count('method=trap')==1
    raw=raw.replace('method=trap','method=gear maxord=2')
    actual=mb.rx.simulate(raw)[metric]
    before=old[col+'_spare_ns']
    revised=before+(actual-prior)*(-1. if col=='setup' else 1.)
    debit=3.49*20.1*(pf+.32)
    return dict(position=node,source_ohm=source,damp_ohm=damp,shunt_pF=pf,check=col,
        step_ps=ps,media_pF=card,total_pF=total,original_ns=prior,now_ns=actual,
        original_spare_ns=before,spare_ns=revised,additional_uA=debit,
        deck=mb.sha256(raw.encode()).hexdigest(),status='HOLD')
