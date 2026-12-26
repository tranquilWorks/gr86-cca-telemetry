"""Instrument the two signed input buffers and both U1401 pin currents.

The additional 75 mA demand is a deliberate pre-enable stress. It is
not a qualified outlet waveform. Keep it separate from the service rows.
"""
import csv
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import io
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic

import numpy as np

HERE=Path(__file__).resolve().parent
B=HERE.parents[1]/'E920'
sys.path.insert(0,str(B/'experiments/sensor'))
import drive
import integral as I
import sweep

def decode(folder):
    with (folder/'sample.raw').open('rb') as f:
        lines=[]
        while (line:=f.readline())!=b'Binary:\n':
            assert line and len(lines)<100
            lines.append(line.decode().strip())
        columns=[line.split()[1] for line in lines[lines.index('Variables:')+1:]]
        n,=[int(line.split()[-1]) for line in lines if line.startswith('No. Points:')]
        assert n>=100 and len(set(columns))==len(columns) and 'Flags: real' in lines
        data=np.fromfile(f,dtype='<f8').reshape(n,len(columns))
        assert np.isfinite(data).all()
    return dict(zip(columns,data.T,strict=True))

def run(spec,root):
    tag,p,burst=spec
    folder=root/tag
    path=Path(os.environ['TI_63070_MODEL'])
    ng=drive.prepare(folder,p,path)
    deck=drive.deck(p)
    assert p.inlet in ('hot','fine') and p.die in (0.,100.)
    if p.die:
        deck=deck.replace('Cterminal pin 0','Vdie pin die 0\nCterminal die 0').replace('+ i(Vsource)','+ i(vdie) i(Vsource)')
    deck=deck.replace('i(Vsource)', 'i(vtap0) i(vtap1) i(vtap2) v(ncap2) v(fcap2) i(Vsource)')
    if burst:
        # Model an early external diagnostic demand for ten microseconds.
        # Avoid drawing from a negative or empty output. This is intentionally
        # adverse even though U501 is required to prevent the actual event.
        trigger=p.lead+77.5
        pulse=(f'Vtest inject 0 pulse(0 1 {trigger:g}u 100n 100n 10u 1)\n'
               'Btest out 0 I=.075*v(inject)*min(1,max(0,v(out)/.05))\n')
        deck=deck.replace('Bdemand out',pulse+'Bdemand out')
    (folder/'input.cir').write_text(deck)
    base=dict(start=tag,die_pF=p.die,inlet=p.inlet,initial_V=p.start,diagnostic_mA=75*int(burst),uic=int(p.uic),lead_us=p.lead)
    with (folder/'log').open('wb') as f:
        proc=subprocess.Popen([ng,'-n','-b','input.cir'],cwd=folder,stdout=f,stderr=subprocess.STDOUT,
            env=dict(os.environ,HOME=str(folder),SPICE_SCRIPTS=str(folder),LC_ALL='C',LANG='C'))
        end=monotonic()+480
        try:
            while True:
                try:
                    assert proc.wait(timeout=1)==0
                    break
                except subprocess.TimeoutExpired:
                    # Adaptive steps can stall inside a discontinuity without
                    # raising TRAN abort. Never read partial samples as complete.
                    assert monotonic()<end,tag
                    ref=re.findall(r'Reference value\s*:\s*([0-9.e+\-]+)',(folder/'log').read_text())
                    if len(ref)>=128 and len(set(ref[-128:]))==1:
                        t=float(ref[-1])
                        assert 0<t*1e6<p.end+p.lead
                        return base|dict(status='STALLED',aborted_at_us=t*1.e6)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    log=(folder/'log').read_text()
    if 'aborted' in log:
        assert 'timestep too small' in log.lower(),log[-500:]
        t,=re.findall(r'(?i)timestep too small;\s*time\s*=\s*([0-9e+.\-]+)',log)
        assert 0<float(t)*1.e6<p.end+p.lead
        return base|dict(status='INCOMPLETE',aborted_at_us=float(t)*1e6)
    a=decode(folder)
    t=a['time']
    assert np.all(np.diff(t)>0) and abs(t[-1]*1e6-p.end-p.lead)<1e-3
    clk=I.edge(t,a['v(xreg.clk)'],.5)
    rises=I.edge(t,a['v(l1)']-.5*a['v(pin)'],0.)
    assert len(clk)>1 and len(rises)>1
    # All probe orientations are pinned by drive.inputs. Positive bypass
    # current enters the positive capacitor terminal and is subtracted.
    near,far=a['i(vtap1)'],a['i(vtap2)']
    feed=-a['i(vsource)']
    diff=feed-near-far-a.get('i(vdie)',0.)
    pin=a['i(vmon)']
    error=np.max(np.abs(diff-pin))
    assert error<1.e-5 and abs(a['i(vtap0)']-pin-a.get('i(vdie)',0.)).max()<1.e-6
    gate=t>=p.lead*1e-6
    dt=t[gate]
    def q(y):return I.knots(dt,y[gate])*1.e6
    stored=sum(c*(a[v][gate]-a[v][gate][0]) for c,v in ((p.near,'v(ncap2)'),(p.far,'v(fcap2)')))
    stored+=p.die*1.e-6*(a['v(pin)'][gate]-a['v(pin)'][gate][0])
    mismatch=float(np.max(np.abs(q(feed)-q(pin)-stored)))
    cycle=I.cycles(t,diff,clk)['highest_mA']
    terminal=I.cycles(t,diff,rises)['highest_mA']
    sliding,at=I.moving(dt,diff[gate])
    # Independent trapezoidal integral on the exact maximum window.
    mid=(dt>at)&(dt<at+1e-6)
    x=np.r_[at,dt[mid],at+1e-6]
    check=np.trapezoid(np.interp(x,t,pin),x)*1e9
    assert abs(check-sliding*1000)<.002
    if not p.lead and os.getenv('GR86_PULSES'):
        # Private intermediate only. Preserve sampled pin current, including
        # negative intervals. No reconstruction from peak or average values.
        assert abs(t[0])<1.e-12 and np.abs(pin).max()<10
        np.savez(Path(os.environ['GR86_PULSES'])/(tag+'.npz'),s=t,amp=pin,clock=clk)
    idx=np.searchsorted(t,clk[0])
    return base|dict(status='HOLD',aborted_at_us='',cycle_mA=cycle,terminal_mA=terminal,sliding_nC=sliding*1e3,
        at_us=at*1.e6,initial_out_mV=a['v(out)'][idx]*1000,peak_feed_mA=max(feed[gate])*1e3,
        near_min_mA=min(near[gate])*1e3,near_max_mA=max(near[gate])*1e3,
        far_min_mA=min(far[gate])*1e3,far_max_mA=max(far[gate])*1e3,
        peak_kcl_uA=error*1e6,bypass_error_nC=mismatch*1e3,cycle_spare_mA=480-cycle,
        sliding_spare_nC=480-sliding*1.e3,cycle_guard_mA=475-cycle,sliding_guard_nC=475-sliding*1.e3)


def evaluate(work):
    drive.validate()
    configs=[]
    history=dict(sweep.history())
    for name,p in (('depleted',drive.Setup(end=110.)),
                   ('retained',drive.Setup(start=.35,initial_fb=.35/6.275,end=110.)),
                   ('disabled',history['h20']),('unbiased',history['h21'])):
        for k in (0,1):
            configs.append((name+str(k),replace(p,inlet='hot'),bool(k)))
            configs.append((name+"Fine"+str(k),replace(p,inlet='fine',die=100.),bool(k)))
            # Separate copper discretization from terminal parasitics.
            # Keep all failures. 100 pF has no guaranteed silicon basis.
            configs.append((name+"Hot100"+str(k),replace(p,inlet='hot',die=100.),bool(k)))
            if not p.lead:
                configs.append((name+"Fine0p"+str(k),replace(p,inlet='fine'),bool(k)))
    with ThreadPoolExecutor(max_workers=int(os.getenv('GR86_THREADS','6'))) as pool:
        out=list(pool.map(lambda c:run(c,work),configs))
    return out

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('enable assertions')
    with tempfile.TemporaryDirectory() as tmp:
        data=evaluate(Path(tmp))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,list(max(data,key=len)),lineterminator='\n')
    writer.writeheader()
    for r in data:
        writer.writerow({k:format(v,'.9g') if isinstance(v,float) else v for k,v in r.items()})
        print(r['start'],r['status'],*(round(r[k],3) if k in r else "NA" for k in ('cycle_mA','sliding_nC','bypass_error_nC')))
    f=HERE/'launch-HOLD.csv'
    if sys.argv[1:]:f.write_text(buf.getvalue())
    assert f.read_text()==buf.getvalue()
