"""Report current at both VIN pins. Preserve numerical failures explicitly."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import numpy as np

import integral as I
from drive import asdict,deck,digest,HERE,LIB
from snapshot import binary,data,BLOCK
from sweep import cases

STOPPED={'solver3','h5','h9','h10','h12','h16','h24','h25','h26','h27','h29','p12','p14','p15'}


def identity(key,p):
    return dict(trial=key,archive='SLVMBP8A',lib=LIB,
                deck=digest(deck(p).encode()),**asdict(p))


def render(rows):
    out=io.StringIO()
    c=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
    c.writeheader()
    for r in rows:
        assert r.keys()==rows[0].keys()
        assert all(math.isfinite(v) for v in r.values() if isinstance(v,float))
        c.writerow({k:format(v,'.12g') if isinstance(v,float) else v for k,v in r.items()})
    return out.getvalue().encode()


def tracehash(arr):
    h=hashlib.sha256()
    for a in range(0,len(arr),BLOCK):
        h.update(arr[a:a+BLOCK])
    return h.hexdigest()


def rejected(d,p):
    try:
        data(d,p)
    except ValueError as error:
        msg=str(error)
        assert 'too small' in msg and 'aborted' in msg
    else:
        raise ValueError(('unexpected recovery',d))
    z=binary(d)
    # At the failed Gear step two binary64 times can even coincide.
    # This trace is rejected above and is never passed to the integrator.
    assert len(z)>100 and z[-1,0]*1.e6<p.end+p.lead
    return z


def low(t,v,level):
    # Interpolate the endpoints of each continuous excursion. Include a
    # partial event already underway at the start or cut off by the end.
    a=np.flatnonzero((v[:-1]>=level)&(v[1:]<level))
    b=np.flatnonzero((v[:-1]<level)&(v[1:]>=level))
    def at(i):
        return t[i]+np.diff(t)[i]*(level-v[i])/(v[i+1]-v[i])
    a,b=at(a),at(b)
    if v[0]<level:
        a=np.r_[t[0],a]
    if v[-1]<level:
        b=np.r_[b,t[-1]]
    assert len(a)==len(b)
    if not len(a):
        return dict(events=0,longest_ns=0.,total_ns=0.,over_ns=0.,start_us='')
    assert np.all(b>=a)
    j=np.argmax(b-a)
    return dict(events=len(a),longest_ns=(b-a)[j]*1.e9,total_ns=(b-a).sum()*1.e9,
                over_ns=max(0.,(b-a)[j]*1.e9-10.),start_us=a[j]*1.e6)


def sign(clock,charge):
    if clock>480. and charge>480.:
        return 'BOTH EXCEEDED'
    if clock>480.:
        return 'CYCLE EXCEEDED'
    if charge>480.:
        return 'WINDOW EXCEEDED'
    return 'NO EXCESS OBSERVED'


def prefix(label,d):
    return {label+k:v for k,v in d.items()}


def summarize(key,p,d):
    z=rejected(d,p) if key in STOPPED else data(d,p)
    t=z[:,0]
    hdr=dict(trial=key,rows=len(z),reached_us=t[-1]*1.e6,repeated_or_back=int(np.sum(np.diff(t)<=0.)),raw=tracehash(z))
    if key in STOPPED:
        return hdr,None
    fb,l1,l2,coil,out,pin,en,mon,source,clk,fault,lim,pg=z[:,1:14].T
    lead=p.lead*1.e-6
    # No omitted prehistory. Check the first rise of the internal
    # oscillator and also the first 50%-VIN rise on the external L1 node.
    start=I.edge(t,clk,.5)
    startL=I.edge(t,l1,.5*p.vin)
    assert len(start)>2 and start[0]>lead+50.e-6 and t[-1]-start[0]>1.e-6,(key,start[:3])
    pin05=I.cycles(t,mon,I.edge(t,l1,.5))
    cc=I.cycles(t,mon,start)
    ll=I.cycles(t,mon,startL)
    peak,at=I.moving(t,mon)
    w=1000.*peak
    c=cc['highest_mA']
    f=start[0]
    # Report the literal first 1 us as well as the worst sliding 1 us.
    # Use a separate integration here. Both include signed reverse flow.
    first=I.direct(t,mon,f,f+1.e-6)*1.e3
    tbad=low(t,l1,-.3)
    k=max(1,np.searchsorted(t,f)-1)
    v=lambda a:np.interp(f,t,a)
    minpin=pin[k:].min()
    maxpin=pin[k:].max()
    begin=low(t,l2,-.3)
    # Diagnostic flag for ideal switch artifacts. This is not an absolute
    # rating, clipping instruction, or waiver of a single adverse result.
    suspect=(np.abs(mon)>3.)|(l1<-3.)|(l1>25.)|(l2<-3.)|(l2>15.)
    idx=np.flatnonzero(suspect)
    badtime=t[idx[0]] if len(idx) else float('inf')
    abscharge=(np.sum(np.diff(t)*.5*(np.abs(mon[:-1])*suspect[:-1]+
               np.abs(mon[1:])*suspect[1:]))*1.e9 if len(idx) else 0.)
    # The passive KVL integral exposes some but not all integration failures.
    # A small residual by itself is not evidence of physical validity.
    dt=np.diff(t)
    induct=p.L*1.e-6
    volts=l1-l2-coil*p.dcr
    ic=I.knots(t,volts)/induct+coil[0]
    delta=ic-coil
    cut=min(len(t),np.searchsorted(t,f+1.e-6,side='right')+1)
    rec=dict(trial=key,first_cycle_mA=cc['first_mA'],max_cycle_mA=c,first_1us_nC=first,
             max_1us_nC=w,at_1us_us=at*1.e6,cycle_spare_mA=480.-c,spare_nC=480.-w,
             cycle_spare_with5_mA=475.-c,spare_with5_nC=475.-w,
             raw_comparison=sign(c,w),with5_comparison=sign(c+5.,w+5.),
             **prefix('osc_',cc),**prefix('external_L1_',ll),
             **prefix('L1_at_half_volt_',pin05),
             min_mA=mon.min()*1.e3,peak_A=mon.max(),coil_min_A=coil.min(),
             coil_max_A=coil.max(),active_pin_min_V=minpin,active_pin_max_V=maxpin,
             vin_spare_mV=min(minpin-4.65,5.10-maxpin)*1000.,
             supply_min_A=(-source).min(),supply_max_A=(-source).max(),
             min_L1_V=l1.min(),max_L1_V=l1.max(),**prefix('L1_below_minus300mV_',tbad),
             min_L2_V=l2.min(),max_L2_V=l2.max(),**prefix('L2_below_minus300mV_',begin),
             output_min_V=out.min(),output_max_V=out.max(),end_V=out[-1],
             fb_min_V=fb.min(),fb_max_V=fb.max(),fb_end_V=fb[-1],
             clock1_fb_mV=v(fb)*1.e3,clock1_out_mV=v(out)*1.e3,
             clock1_delta_mV=(v(out)-v(fb))*1.e3,
             clock1_ic_V=v(z[:,16]) if p.inspect else '',
             start_ic_V=z[0,16] if p.inspect else '',
             clock1_vva_V=v(z[:,15]) if p.inspect else '',
             start_vva_V=z[0,15] if p.inspect else '',
             before_clock_peak_A=np.abs(mon[:k+1]).max(),
             off_min_V=pin[:k+1].min(),min_step_ps=dt.min()*1.e12,
             active_max_step_ns=dt[k:].max()*1.e9,
             flagged_points=len(idx),flagged_abs_nC=abscharge,
             first_flag_us=badtime*1.e6 if len(idx) else '',
             cycle_before_flag=int(badtime>start[1]),us_before_flag=int(badtime>f+1.e-6),
             full_inductor_residual_mA=np.abs(delta).max()*1.e3,
             first_us_inductor_residual_mA=np.abs(delta[:cut]).max()*1.e3,
             internal_clim_ramp_V=v(z[:,-1]),hold='HOLD')
    return hdr,rec


def compile_reports(paths):
    setups=[]
    raw=[]
    steps=[]
    for key,p in cases().items():
        if key not in paths:
            continue
        a,b=summarize(key,p,paths[key])
        status='TIMESTEP ABORT' if b is None else 'COMPLETE'
        setups.append(dict(**identity(key,p),status=status))
        raw.append(dict(**a,status=status))
        if b is not None:
            steps.append(b)
        print('reduced',key,len(steps),flush=True)
    return {'decks':render(setups),'integration':render(raw),'startup':render(steps)}
