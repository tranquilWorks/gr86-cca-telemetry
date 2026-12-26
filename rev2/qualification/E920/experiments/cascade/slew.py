"""Two-capacitor launch and dump study with a bounded source and SET clamp.

ms, kohm, mA, V and uF. The follower is ideal and instantaneous up to
its imposed source limit. A fixed clamp knee is a sensitivity, not an
ADI specification. Identical capacitor voltage channels assume matched
returns and a zero local offset. Applied targets include the DC errors.
"""
from itertools import product
import channels as c

def solve(active,cap,bank,source,knee,vtarget,start,dt):
    # Implicit Euler. First solve unclamped. The difference of the
    # raw two node voltages determines which clamp direction conducts.
    gs=1./(1.116 if active else 2.263)
    a=cap/dt
    b=bank/dt
    ia=1./(a+gs)
    ib=1./(b+(0. if active else 1./.0225))
    g=1./(.05+ia+ib)
    fixed=gs*vtarget if active else .106
    out=start
    st=start
    peak=0.
    maxrate=0.
    minrate=0.
    t39=None
    at1=None
    moved=0.
    limit=9. if active else 11.
    n=int(round(limit/dt))
    assert abs(dt*n-limit)<1.e-10
    for j in range(1,n+1):
        load=(c.EARLY if out<3.90 else c.RUN) if active else -.100
        s0=(a*st+fixed)*ia
        no_drive=b*out-load
        current=min(source,max(0.,s0/ib-no_drive)) if active else 0.
        v0=(no_drive+current)*ib
        d=s0-v0
        clamp=(d-knee)*g if d>knee else ((d+knee)*g if d< -knee else 0.)
        s=s0-ia*clamp
        v=v0+ib*clamp
        peak=max(peak,abs(clamp))
        if s>st:maxrate=max(maxrate,(s-st)/dt)
        if v>out:minrate=max(minrate,(v-out)/dt)
        moved+=clamp*dt
        st,out=s,v
        if active:
            if t39 is None and v>=3.90:t39=j*dt
            if at1 is None and min(v,s)>=vtarget-.001:
                at1=j*dt
    assert peak<=20. and abs(s-v)<=knee+.05*peak+1.e-9
    return dict(active=active,start=start,Cset_uF=cap,bank_uF=bank,limit_mA=source,knee=knee,
            target=vtarget,ms=limit,dt_us=dt*1000,peak_clamp_mA=peak,Qclamp_uC=moved,
            max_set_V_ms=maxrate,max_out_V_ms=minrate,at39_ms=t39 if t39 is not None else '',
            near1mV_ms=at1 if at1 is not None else '',end_SET=s,end_OUT=v,
            spare_mV=(1000*(min(v,s)-vtarget+.001) if active else 1000*(.35-max(s,v))),
            outlet_spare_mV=(1000*(v-c.LO-.05317313) if active else ''),
            scope='ideal tracking only' if active else 'charged caps to 0.35')


def coupled(full):
    targets=[x for x,_,_,_ in c.regulator(4500,5.)]
    for arm,upper,lower,r in [('5168',c.BANK,52.828,750.),('5165',31.9332,12.,1150.),
            ('5168 less C1405',c.BANK-47*1.716,47*.512+4.7,750.)]:
        lo,hi=125000*.85/(1.0125*r),125000*1.15/(.9875*r)
        for cap,vf,typ in product((.425,.8892),(.00,.30,.60,.80),('cold','low cold','hot','fast','dump')):
            x=typ=='fast'
            active=typ!='dump'
            co=lower if x else upper
            v=max(targets) if typ not in ('low cold','hot') else min(targets)
            u=solve(active,cap,co,hi if x else lo,vf,v,5.10 if not active else .35 if typ=='hot' else 0.,.002)
            if full:
                z=solve(active,cap,co,hi if x else lo,vf,v,u['start'],.001)
                assert abs(u['spare_mV']-z['spare_mV'])<3.
                if z['near1mV_ms'] and u['near1mV_ms']:
                    assert abs(u['near1mV_ms']-z['near1mV_ms'])<.02
            yield dict(arm=arm,test=typ,**u)
