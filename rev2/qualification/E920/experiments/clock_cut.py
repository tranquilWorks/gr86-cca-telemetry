"""Correlate host phase, physical switch opening, charge and clamp engagement.

Operate only on a disposable ngspice circuit in scratch space. The switch
conductances and internal charge are hypotheses, not vendor macromodels.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache
from hashlib import sha256
from io import StringIO
from itertools import product
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path.insert(0,str(E/'interlock'))
import clock_line as line


@lru_cache(None)
def topology():
    # Verify the exact fitted standby arm and direct routed clock path.
    parts=json.loads((E/'parts.json').read_bytes())
    refs={'U806':'TS3USB221AQRSERQ1','R807':'CRCW060347R0FKEA',
          'R818':'TNPW060322K6BEEA','R822':'CRCW0603150RFKEAHP'}
    assert all(parts[ref]['MPN']==mpn for ref,mpn in refs.items())
    nets={row.get('name'):{n.get('ref')+'.'+n.get('pin') for n in row}
           for row in ET.parse(E/'checks/native.xml').find('nets')}
    for net,nodes in {'SD_CLK_MCU':'R807.1','SD_CLK_LINK':'R807.2 U806.3',
            'SD_CLK':'U806.8 R818.1 J801.5','SD_CLK_SINK':'U806.1 R822.1',
            'GND':'R822.2 R818.2 U806.6 U806.5','SD_BUS_ON':'U806.9',
            'SD_3V3':'U806.10'}.items():
        assert set(nodes.split())<=nets[net],(net,nets[net] if net!='GND' else '')
    with (E/'interlock/copper-HOLD.csv').open() as f:
        routes=line.lines(list(csv.DictReader(f)))
    assert len(routes)==3 and abs(sum(r[0] for r in routes)-46.68936653)<.00001
    return routes


def circuit(*,move='fall',MHz=20.1,phase=2.5,gap=30.,drive=20.,card=10.,
            delay=.25,transfer=.13,pC=0.,uA=12.5,v=3.46,heavy=False,ps=5.,
            high=.55,ron=16.,tol=1.033,method='gear',leg_pf=3.75,source=47.,damp=0.,loss=0.,exact=False):
    assert move in ('fall','rise','H','L') and gap>=0 and delay>0
    partial=move in ('fall','rise')
    positive=move in ('rise','L')
    period=1000./MHz
    dt=1.25
    # Start the next active host edge at 5 ns. For high and low holds
    # open on the plateau, a quarter cycle ahead of the next host edge.
    start=5. if partial else 5.+period*.25
    stop=5.+phase
    assert stop>delay and (partial or not phase)
    close=stop+gap
    end=stop+100.
    level=0. if positive else v
    width=(high if positive else 1.-high)*period-dt
    branches=topology()
    original,_,_=line.deck(branches,source*tol,ron,drive,10.,38.,dt,1.,heavy,False)
    deck=original.split('.tran ')[0].splitlines()
    def change(prefix,text):
        i,=(i for i,s in enumerate(deck) if s.startswith(prefix))
        deck[i]=text
    assert method in ('gear','trap')
    change('.options ',f'.options method={method} maxord=2 reltol=.00001 abstol=1e-11 vntol=1e-7')
    change('Vref ',f'Vref ref 0 pulse({level} {v-level} {start}n {dt}n {dt}n {width}n {period}n)')
    # One channel of U806. The input is c, common terminal is mid. Split
    # the 3.75 pF output lump around the lead inductance. Add the coupling
    # *between* contacts. It is independent of capacitance to ground.
    change('Rmux ',f'Bpass gatein mid I=V(gatein,mid)*(1e-10+V(old)/{ron})')
    deck.append('Vgate c gatein 0')
    if loss:
        change('R2 ',f'R2 n2 m2 {branches[2][0]*.0025+.004*branches[2][3]+loss}')
    change('Cmuxout ','Cmuxout d 0 1.75p')
    change('R818 ','R818 e 0 '+str(22882.5 if tol>1 else 22317.5))
    if damp:
        change('Lswitch ',f'Lswitch bridge diepin {2.5 if heavy else .65}n')
        change('Cmuxout ','Cmuxout diepin 0 1.75p')
        deck+=['Cpad1 diepin 0 .16p',f'Risolate diepin isolated {damp*tol}',
               f'Lisolate isolated d {1.5 if heavy else .35}n','Cpad2 d 0 .16p']
    change('Ccard ',f'Ccard j 0 {card}p')
    edge=stop-delay
    # Contact resistances ramp in conductance. Source and sink are never
    # connected simultaneously in these trials.
    deck.extend([
        f'Vold old 0 PWL(0 1 {edge}n 1 {stop}n 0)',
        f'Vnew new 0 PWL(0 0 {close}n 0 {close+delay}n 1)',
        'Cdie mid 0 2p',f'Ccross c mid {max(.000001,transfer)}p',
        f'Bclamp mid sense I=V(mid,sense)*(1e-10+V(new)/{ron})',
        'Vclamp sense aux 0',f'Lclamp aux leg {2.5 if heavy else .65}n',
        f'R822 leg 0 {150.*tol}', f'Cleg leg 0 {leg_pf}p',
        f'Ileak 0 j {uA}u',
        # Trapezoid area in pC equals the specified signed injection.
        f'Ikick 0 mid PULSE(0 {pC/.45}m {stop}n .05n .05n .4n 1u)',
        '.control','set wr_vecnames','set wr_singlescale','set numdgt=15',
        f'tran {ps}p {end}n 0 {ps}p',
        'wrdata clock.dat v(j) v(c) v(d) v(mid) i(Vprobe) i(Vclamp) v(ref) i(Vgate) v(CARD_SIDE)',
        'quit','.endc','.end'])
    raw='\n'.join(deck).replace('CARD_SIDE','diepin' if damp else 'd')+'\n'
    if not exact:
        # Independent ladder with each cell carrying the original L and C
        # per length. Avoid the interpolation stall at low DC bias in the
        # T model. Keep exact distributed lines as cross checks.
        from clock_receiver import ladder
        raw=ladder(raw,ps*4.)
    return raw,stop,level


def witness(t,w,first,last,lo,hi):
    # Locate any fixed unknown receiver threshold that could see a
    # new rise after the disconnect. Interpolate both interval ends.
    if last<=first:
        return (0.,first,first,0.,0.)
    rows=(t>first)&(t<last)
    x=np.r_[first,t[rows],last]
    y=np.r_[np.interp(first,t,w),w[rows],np.interp(last,t,w)]
    a=np.clip(y,lo,hi)
    d=a-np.minimum.accumulate(a)
    k=int(np.argmax(d))
    j=int(np.argmin(a[:k+1]))
    if d[k]<=0.:
        return (0.,first,first,0.,0.)
    threshold=(a[j]+a[k])*.5
    # Time spent below the same threshold up to the *next* rising
    # crossing following the minimum. No hysteresis or pulse filtering.
    ahead=np.nonzero(a[:j]>threshold)[0]
    lower=x[ahead[-1]+1] if len(ahead) else first
    upper=x[j+np.nonzero(a[j:]>threshold)[0][0]-1]
    quiet=max(0.,upper-lower)
    return 1.e3*d[k],x[j],x[k],threshold,quiet


def simulate(spec,raw=None):
    deck,stop,level=circuit(**spec)
    with TemporaryDirectory() as path:
        Path(path,'clock.cir').write_text(deck)
        job=subprocess.run([os.environ['NGSPICE'],'-n','-b','clock.cir'],cwd=path,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=300)
        path=Path(path,'clock.dat')
        if job.returncode or not path.exists() or 'aborted' in job.stdout.lower():
            raise ValueError((spec,job.stdout[-760:]))
        if raw:
            assert not Path(raw).resolve().is_relative_to(E)
            Path(raw).write_bytes(path.read_bytes())
        t,j,c,d,mid,flow,sink,ref,passing,common=np.loadtxt(path,skiprows=1,unpack=True)
    t*=1.e9
    ps=spec.get('ps',5.)
    assert np.all(np.diff(t)>0.) and np.max(np.diff(t))<ps*.001001
    assert t[-1]>=stop+99.999 and all(np.isfinite(a).all() for a in (j,c,d,mid,flow,sink,ref,passing,common))
    assert abs(ref[0]-level)<1.e-7
    rail=spec.get('v',3.46)-.05
    lo,hi=.25*rail,.625*rail
    gap=spec.get('gap',30.)
    at=lambda w,h:float(np.interp(h,t,w))
    first=stop-spec.get('delay',.25)
    last=stop+gap
    before=np.flatnonzero(j>=lo)
    clear=float(t[before[-1]+1]) if len(before) else 0.
    metrics={}
    for k,l,r in [('break',first,t[-1]),('floating',stop,last),
                  ('late',stop+5.,last),('held',stop,t[-1]),('clamped',last,t[-1])]:
        dv,a,b,v,h=witness(t,j,l,r,lo,hi)
        metrics.update({k+'_mV':dv,k+'_low_ns':a-stop,k+'_peak_ns':b-stop,
                        k+'_threshold_V':v,k+'_quiet_ns':h})
    return dict(deck=sha256(deck.encode()).hexdigest(),start_V=j[0],
       opened_V=at(j,stop),mid_V=at(mid,stop),lead_V=at(c,stop),
       settle_spare_ns=80.-max(0.,clear-first),open_min_V=min(common.min(),c.min()),
       J801_min_V=j.min(),J801_max_V=j.max(),port_max_V=max(c.max(),common.max()),
       source_peak_mA=np.max(np.abs(passing))*1000.,
       lead_peak_mA=np.max(np.abs(flow))*1000.,clamp_peak_mA=np.max(np.abs(sink))*1000.,
       **metrics)


def plan():
    # All stages are pressure studies. Distinguish opening-on-a-held
    # level from cutting either direction part way through an edge.
    for move,phase in product(('fall','rise'),range(0,25)):
        yield 'phase',dict(move=move,phase=phase*.25)
    for move,phase in product(('fall','rise'),range(0,25)):
        yield 'line',dict(move=move,phase=phase*.25,exact=True)
    for f,move,gap in product((.3216,10.05,20.1),('H','L','fall','rise'),
                              (0.,5.,12.,23.,30.,50.,73.)):
        yield 'gap',dict(MHz=f,move=move,phase=3. if len(move)>1 else 0.,gap=gap)
    for x,q,l,c,heavy in product((.13,.57,1.01),(-1.,0.,1.),(-12.5,12.5),(5.,10.),
                                  (False,True)):
        yield 'pickup',dict(phase=3.,transfer=x,pC=q,uA=l,card=c,heavy=heavy)
    for delay,loss,p in product((.1,.25,1.,2.5,4.5),(0.,1.,3.,10.,20.),(.5,3.)):
        yield 'contact',dict(phase=p,delay=delay,loss=loss)
    for p,d in product((.5,3.),(.25,1.,2.5)):
        yield 'isolated',dict(phase=p,delay=d,transfer=0.,pC=0.,uA=0.)
    for v,ron,c,drive,high in product((3.11605,3.46),(3.,16.),(5.,10.),(20.,25.),(.45,.55)):
        yield 'bound',dict(phase=3.,ron=ron,tol=.967,v=v,card=c,drive=drive,high=high)
    for l,p in product((.1,1.5,3.75,5.),(.5,3.)):
        yield 'clamp',dict(phase=p,leg_pf=l)
    from clock_receiver import OPTIONS
    for (source,damp),p in product(OPTIONS,(.5,2.,2.5,3.,3.5,4.,4.5)):
        yield 'damping',dict(phase=p,source=source,damp=damp)
    for p,damp in product((.5,3.),(0.,47.,100.)):
        for method,ps in (('gear',5.),('gear',2.5),('gear',1.25),('trap',2.5)):
            yield 'step',dict(phase=p,method=method,ps=ps,damp=damp)
            if damp==0.:
                yield 'check',dict(phase=p,method=method,ps=ps,damp=damp,exact=True)


def complete(spec):
    from inspect import signature
    param=signature(circuit).bind(**spec)
    param.apply_defaults()
    return param.arguments


def trial(job):
    label,params=job
    opts=complete(params)
    try:
        record=simulate(opts)
    except Exception as e:
        raise ValueError((label,opts)) from e
    return dict(series=label,**opts,**record,status='HOLD')


def generate(jobs):
    with ThreadPoolExecutor(max_workers=jobs)as pool:
        for n,r in enumerate(pool.map(trial,plan()),1):
            data={k:format(v,'.11g') if isinstance(v,float) else v for k,v in r.items()}
            if n==1:
                w=csv.DictWriter(sys.stdout,list(data),lineterminator='\n')
                w.writeheader()
            w.writerow(data)
            if n%10==0:
                print('Clock handover',n,r['series'],file=sys.stderr,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=1)
    a=ap.parse_args()
    assert __debug__ and 1<=a.jobs<=4
    generate(a.jobs)
