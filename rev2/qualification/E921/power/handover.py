"""Transient J801 tests on both sides of isolation. No card pulse model is assumed.
Use ngspice 39 and the same physical delay ladder as the frozen baseline.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
import argparse,csv,io,json,os,subprocess,sys,tempfile
import numpy as np

P=Path(__file__).resolve().parent
E=P.parent
B=E.with_name('E920')
sys.path.insert(0,str(B/'experiments'))
import clock_cut as switch

def levels(t,y,h,stop=0.):
    # Return all linearly bracketed positive crossings, including clamp entry.
    i=np.flatnonzero((y[:-1]<h)&(y[1:]>=h))
    tr=t[i]+(h-y[i])*(t[i+1]-t[i])/(y[i+1]-y[i])
    return tr[tr>=stop]

def schmitt(t,y,h,hyst,stop=0.):
    armed=y[0]<h-hyst
    out=[]
    for i in np.flatnonzero(((y[:-1]<h)&(y[1:]>=h))|((y[:-1]>=h-hyst)&(y[1:]<h-hyst))):
        if y[i]>y[i+1]:
            armed=True
        else:
            if armed and t[i+1]>=stop:
                out.append(t[i+1])
            armed=False
    return len(out)

def pulses(t,y,h):
    # Lower bound on continuous time strictly above threshold, complete pulses only.
    d=np.diff((y>=h).astype(int))
    ups=np.flatnonzero(d==1)+1
    downs=np.flatnonzero(d==-1)
    widths=[]
    for u in ups[t[ups]>=0]:
        q=downs[downs>=u]
        if len(q): widths.append(t[q[0]]-t[u])
    return max(widths,default=0.)

def control():
    # Pin the application and exact physical routes. The only changed copper
    # is on the two reset nets independently checked by design/effect.py.
    f=json.loads((E/'parts.json').read_bytes())
    old=json.loads((B/'parts.json').read_bytes())
    for part in ('U806','J801','R807','R822','R818'):
        assert f[part]==dict(old[part],Qualification=old[part]["Qualification"].replace("E9.20","E9.21")),part
    with (B/'experiments/clock-trace-HOLD.csv').open() as fd:
        data=np.array(list(csv.reader(fd))[1:],float)
    t=data[:,0]
    y=data[:,3]
    up=levels(t,y,1.790)
    assert (sum(up<30),len(up))==(24,25) and 30.04<up[-1]<=30.05
    assert np.allclose(t,np.arange(-400,4601)*.01)
    return t,y

def jobs():
    # gap stated from complete opening to commencement of clamping.
    for freq in (10.,20.,10.05,20.1):
        for m in ('fall','rise','H','L'):
            base=dict(MHz=freq,phase=3. if m in ('fall','rise') else 0.,move=m,ps=2.5)
            yield 'open',base
            if freq in (10.,20.):
                yield 'overlap',dict(base,gap=0.)
                yield 'busy',dict(base,card=19.46696951005,heavy=True)
                yield 'make',base
                yield 'partial',dict(base,gap=50.,ron=24.)
                yield 'unbiased',dict(base,uA=2.)
                yield 'coupled',dict(base,transfer=.52,pC=-1. if m in ('fall','H') else 1.)
    # Reversal during the documented low hold. A static high is a fault control.
    for m in ('L','H'):
        yield 'low_request' if m=='L' else 'live_request',dict(move=m,MHz=.32,phase=0.,ps=2.5)
    for ps in (1.25,):
        yield 'fine',dict(move='fall',MHz=20.1,phase=3.,ps=ps)
    yield 'independent',dict(move='fall',MHz=20.1,phase=3.,ps=2.5,method='trap',exact=True)

def deck(tag,params):
    s,z,_=switch.circuit(**params)
    def replace(prefix,content):
        nonlocal s
        prev,=[l for l in s.splitlines() if l.startswith(prefix)]
        s=s.replace(prev,content)
    if tag in ('make','low_request','live_request'):
        # Socket leaves the pulldown first, and rejoins the host later.
        replace('Vnew ',f'Vnew new 0 PWL(0 1 {z-.25}n 1 {z}n 0)')
        replace('Vold ',f'Vold old 0 PWL(0 0 {z+30}n 0 {z+30.25}n 1)')
    elif tag=='overlap':
        replace('Vnew ',f'Vnew new 0 PWL(0 0 {z-2.25}n 0 {z-2}n 1)')
    elif tag=='unbiased':
        # Power-off sensitivity only. Both contacts open, host toggling.
        replace('Vold ','Vold old 0 0')
        replace('Vnew ','Vnew new 0 0')
    return s,z

def solve(job):
    tag,p=job
    raw,zero=deck(tag,p)
    with tempfile.TemporaryDirectory() as td:
        out=Path(td,'clock.dat')
        Path(td,'handover.cir').write_text(raw)
        r=subprocess.run([os.environ['NGSPICE'],'-n','-b','handover.cir'],cwd=td,timeout=120,
                         text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert not r.returncode and 'aborted' not in r.stdout.lower() and out.exists(),(job,r.stdout[-560:])
        data=np.loadtxt(out,skiprows=1)
    t=data[:,0]*1.e9-zero
    assert np.all(np.isfinite(data)) and np.all(np.diff(t)>0) and t[-1]>=99.99 and max(np.diff(t))<p['ps']*.0011
    y=data[:,1]
    if tag=='open' and p['move']=='fall' and p['MHz']==20.1:
        old,ref=control()
        assert np.max(abs(np.interp(old,t,y)-ref))<1.e-6
    hot=tag in ('make','low_request','live_request')
    off=tag=='unbiased'
    v=0 if off else 2.5 if tag=='partial' else 3.41
    gap=p.get('gap',30.) if tag!='overlap' else -2.25
    # Unqualified rails still get the nominal threshold counter for comparison.
    lo=.25*(v or 3.41)
    hi=.625*(v or 3.41)
    up=levels(t,y,1.790)
    mask=(t>=0)&(t<=99.99)
    after=y[mask]
    interp=np.clip(after,lo,hi)
    rebound=max(interp-np.minimum.accumulate(interp))
    left=np.flatnonzero(after>=lo)
    low=float(t[mask][left[-1]+1]) if len(left) and left[-1]+1<len(after) else 0. if not len(left) else 100.
    # Conservative select-to-disconnect addition. Sum of maxima used as stress,
    # not a joint vendor waveform. Oppose 50 ps per edge, 25 ps skew and 50 ppm.
    deadline=80.-(low+(23. if tag=='partial' else 12.)+.125)*1.00005
    # Also bracket uncertainty in the socket and return separately. No credit
    # for a receiver ignoring a missed setup time or a short electrical pulse.
    clk=data[:,1:5]
    step=p['ps']*.001
    return dict(trial=tag,MHz=p['MHz'],edge=p['move'],step_ps=p['ps'],card_pF=p.get('card',10),
        local_V=v,gap_ns='' if off else gap,cc_pF=p.get('transfer',.13),injected_pC=p.get('pC',0),
        contact_mA=np.max(abs(data[:,8]))*1000,clamp_mA=np.max(abs(data[:,6]))*1000,
        rises_1790=len(up),before_clamp='' if hot or off else sum(up<gap),
        first_ns=up[0] if len(up) else '',last_ns=up[-1] if len(up) else '',
        post_rise_mV=1000*rebound,high_width_ns=pulses(t,y,1.790),
        schmitt50=schmitt(t,y,1.790,.05),schmitt150=schmitt(t,y,1.790,.15),
        socket_min_V=min(y),socket_max_V=max(y),peak_over_local_mV=(max(y)-v)*1000,
        # The card-side channel alone is used for the CLK comparison.
        # Retain the separate all-node screen as an adverse sensitivity.
        socket_guard_mV=(min(min(y),3.60-max(y),v+.30-max(y))-.010)*1000,
        late_guard_mV=(min(min(after),3.60-max(after),v+.30-max(after))-.010)*1000,
        pin_guard_mV=(min(np.min(clk),3.60-np.max(clk),v+.30-max(y))-.010)*1000,
        sustained_low_ns='' if hot or off else low,select_guard_ns='' if hot or off else deadline-2*step,
        recovery_start_max_V=max(y[(t>=0)&(t<29.999)]) if hot else '',
        sha256=sha256(raw.encode()).hexdigest(),disposition='HOLD')

def run(write):
    control()
    with ThreadPoolExecutor(max_workers=int(os.environ.get('GR86_THREADS','4'))) as pool:
        rows=list(pool.map(solve,jobs()))
    key=lambda r:r['edge']=='fall' and r['MHz']==20.1 and r['trial'] in ('fine','independent','open')
    witness=[r for r in rows if key(r)]
    assert len(witness)==3 and all(r['last_ns']>=30. for r in witness)
    assert next(r for r in rows if r['trial']=='low_request')['rises_1790']==0
    assert next(r for r in rows if r['trial']=='live_request')['rises_1790']>0
    out=io.StringIO()
    w=csv.DictWriter(out,rows[0],lineterminator='\n')
    w.writeheader()
    for row in rows:
        w.writerow({k:f'{v:.8f}' if isinstance(v,float) else v for k,v in row.items()})
    f=P/'handover-HOLD.csv'
    if write:f.write_text(out.getvalue())
    assert f.read_bytes()==out.getvalue().encode()
    for r in witness:
        print(r['trial'],*(str(r[k])[:10] for k in ('rises_1790','before_clamp','last_ns','high_width_ns',
            'post_rise_mV','schmitt50','schmitt150','select_guard_ns','pin_guard_mV')))
    print(len(rows),'handover simulations. Threshold crossings are not decoded commands. HOLD')

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--write',action='store_true')
    run(cli.parse_args().write)
