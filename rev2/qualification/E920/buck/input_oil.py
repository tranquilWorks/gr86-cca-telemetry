"""C1409 and output residual during a fresh sensor start. C in uF, t in us."""
from math import exp,sqrt
from itertools import product
from pathlib import Path
from inlet import write,require


def decay(v,q,cap,ff,hi,lo,load=0.):
    # q is the voltage across C1409. Free KCL at output and FB.
    a=1./(lo*cap)
    b=1./(lo*ff)
    c=1./(hi*ff)
    delta=sqrt((a+b+c)**2-4.*a*c)
    slow=2.*a*c/(a+b+c+delta)
    fast=slow+delta
    def coeff(z,rate):
        first=(rate+fast*z)/delta
        return first,z-first
    u,w=coeff(v+load*(hi+lo),-a*(v-q)-load/cap)
    x,y=coeff(q+load*hi,b*(v-q)-c*q)
    def state(t):
        s=exp(-slow*t)
        f=exp(-fast*t)
        return (u*s+w*f-load*(lo+hi),x*s+y*f-load*hi)
    return state


def simulated(cap,ff,delay,time,ref=.808,level=1.,load=.085,eta=.8,drift=0.,state=None):
    hi=5350.*(1.+drift)
    lo=1014.*(1.-drift)
    k=hi/lo
    tau=hi*ff
    final=ref*(1.+k)
    v0=level*final
    c0=v0*k/(1.+k)
    initial=decay(v0,c0,cap,ff,hi,lo)
    v1,c1=initial(delay) if state is None else state
    extra=decay(v1,c1,cap,ff,hi,lo,load)
    # No sink. If the precharged feedback is higher than the command,
    # begin with the converter off. Drive the port immediately as a
    # bounded upper alternative even before U501 releases.
    s=ref/time
    upper=time
    l=0.
    h=upper
    for _ in range(51):
        t=(l+h)*.5
        v,c=extra(t)
        if v-c>t*s:l=t
        else:h=t
    catch=0. if level==0. else h
    vc,qc=extra(catch)
    require(abs(vc-qc-s*catch)<1.e-8 or (catch<1.e-6 and qc>=vc),'free rising intersection')
    u=k*s
    g=qc-u*(catch-tau)
    qt=u*(time-tau)+g*exp((catch-time)/tau)
    def pulse(t):
        if t<catch:
            z,y=extra(t)
            return 0.,z,z-y,0.
        if t<=time:
            d=g*exp((catch-t)/tau)
            q=u*(t-tau)+d
            slope=s+u-d/tau
            f=s*t
        else:
            d=(qt-ref*k)*exp((time-t)/tau)
            q=ref*k+d
            slope=-d/tau
            f=ref
        volts=f+q
        port=load
        amps=cap*slope+port+f/lo
        return .005+max(0.,volts*amps)/(4.65*eta),volts,f,slope
    # During tracking, the cap slope is nondecreasing. After the knee,
    # required power is a concave quadratic in terminal voltage.
    peak=max(pulse(time)[0],pulse(catch)[0])
    current=load+ref/lo
    turn=(final+tau*current/cap)*.5
    x=max(ref+qt,min(final,turn))
    peak=max(peak,.005+x*((final-x)*cap/tau+current)/(4.65*eta))
    r=dict(cap_uF=cap,Cff_uF=ff,delay_us=delay,ref_us=time,fb=ref,
            residual_frac=level,port_A=load,eta=eta,drift=drift,
            before_V=v1,before_fb=v1-c1,terminal_V=vc,track_us=time-catch,
            end_ramp_V=ref+qt,slope_V_us=pulse(time)[3],ss_A=pulse(time)[0],
            limit_A=peak,old_cap_mA=1e3*(.4287-peak))
    return r,pulse

def off(v,q,cap,ff,hi,lo,R,load=0.):
    # Internal filter charge is reversible. No credit from ESD clamps.
    a=1./(lo*cap)
    b=1./(lo*ff)
    c=1./(hi*ff)
    d=1./(R*cap)
    disc=sqrt((a+d-b-c)**2+4.*a*b)
    slow=2.*(a*c+d*(b+c))/(a+b+c+d+disc)
    fast=slow+disc
    vinf=-load/(1./R+1./(hi+lo))
    qinf=vinf*hi/(hi+lo)
    def coefs(z,rate):
        k=(rate+fast*z)/disc
        return k,z-k
    u,w=coefs(v-vinf,-a*(v-q)-load/cap-d*v)
    x,y=coefs(q-qinf,b*(v-q)-c*q)
    def state(t):
        s=exp(-slow*t)
        f=exp(-fast*t)
        return (u*s+w*f+vinf,x*s+y*f+qinf)
    def low(t):
        from math import log
        vals=[0.,t]
        if (u-x)*(w-y)<0:
            crit=log(-fast*(w-y)/(slow*(u-x)))/disc
            if 0<crit<t:vals.append(crit)
        return min(state(i)[0]-state(i)[1] for i in vals)
    return state,low


def bleed(r,c,ff,duration=11000.,start=0.,hold=0.,port=.085,initial=.808,tripDelay=0.,drift=0.):
    rt=5350.*(1.+drift)
    rb=1014.*(1.-drift)
    v=initial*(1.+rt/rb)
    q=v-initial
    low=initial
    state,lower=off(v,q,c,ff,rt,rb,1.e12,port if hold else 0.)
    limit=3.9427357706152013
    def cutoff(fn):
        l=0.
        h=10000.
        for _ in range(42):
            t=.5*(l+h)
            if fn(t)[0]>limit:l=t
            else:h=t
        return h
    coast=min(start,hold,cutoff(state)+tripDelay)if hold else 0.
    if coast>0:
        low=min(low,lower(coast))
        v,q=state(coast)
    if start>coast:
        state,lower=off(v,q,c,ff,rt,rb,1.e12,0.)
        low=min(low,lower(start-coast))
        v,q=state(start-coast)
    wait=duration
    if hold>start and v>limit:
        state,lower=off(v,q,c,ff,rt,rb,r,port)
        active=min(cutoff(state)+tripDelay,hold-start,duration)
        low=min(low,lower(active))
        v,q=state(active)
        wait-=active
    state,lower=off(v,q,c,ff,rt,rb,r)
    low=min(low,lower(wait))
    v,q=state(wait)
    return low,v,q


def output(c,ff,t,span=11000.,r=22.5,fb=.808,eta=.70,drift=.0,level=1.,trip=4.292):
    # A clean power-up and a warm capacitor give different Vout and Vff
    # boundary conditions even with identical rail and reference slopes.
    m,v,q=bleed(r,c,ff,span,initial=fb,drift=drift)
    v*=level
    q*=level
    v=q if v<q and q-v<1.e-9 else v
    result,pulse=simulated(c,ff,0.,t,fb,level=level,eta=eta,load=0.,
                             state=(v,q),drift=drift)
    k=5350.*(1.+drift)/(1014.*(1.-drift))
    top=(1.+k)*fb
    tau=5350.*(1.+drift)*ff
    start=result['end_ramp_V']
    i_base=fb/(1014.*(1.-drift))
    # Inactive port until its earliest comparator threshold. An enabled
    # load is additional; do not count the storage energy twice.
    peak=result['limit_A']
    port=.085
    vertex=(top+tau*(port+i_base)/c)*.5
    z=max(start,trip,min(top,vertex))
    portpeak=.005+z*((top-z)*c/tau+port+i_base)/(4.65*eta)
    if start>=trip:portpeak=max(portpeak,pulse(t)[0]+.085*start/(4.65*eta))
    peak=max(peak,portpeak)
    # If FB is negative the initial tracking solution contains an
    # instantaneous positive correction. Record its energy and assign
    # the entire charge to the first microsecond for the primary probe.
    extra=c*max(0.,q-v)
    supplement=extra*max(0.,v,q)/(4.65*eta)
    peak=max(peak,pulse(1.)[0]+supplement)
    result.update(bl_ohm=r,bleed_us=span,initial_FB_min=m,injection_uC=extra,
          initial_peak_A=supplement,switched_max_A=peak,
          over_428_mA=1000*(peak-.4287),spare_480_mA=1000*(.480-peak))
    return result,pulse


def stroke():
    # Include non-isolated U501 during rail loss and a slow port turn-off.
    # Very fast total discharge can drive the FB capacitor negative.
    # The original 1-uF population, high bias, and lower R discharge
    # studies remain as explicit counterexamples.
    base=(18.4,22.5)
    for r,cap,ff,start,p,td,span,dx in product(
            base,(49.528,101.,170.34,172.224,172.802),(.2068,.2332),
            (0.,30.,300.),(0.,.085),(0.,30.,100.),(11000.,12000.),(-.0025,.0025)):
        lo,v,q=bleed(r,cap,ff,span,start,6000.,p,tripDelay=td,drift=dx)
        yield dict(total_R=r,co_uF=cap,ff_uF=ff,delay_us=start,port_A=p,port_lag_us=td,
             span_us=span,drift=dx,min_V=lo,FB_limit_mV=1000*(lo+.30),Vout=v,Vff=q,
             residual_spare_mV=1.e3*(.35-v),design=True,within=lo>-.25 and 0<=v<.35)
    for r,cap,ff,span in product((12.,18.4,22.5,33.,47.,120.,150.,1.e9),
            (49.528,172.224,172.802),(.2,.22,.25,.47,1.,1.56),(5000.,10000.,11000.)):
        lo,v,q=bleed(r,cap,ff,span,0,6000.,.085,tripDelay=100.)
        yield dict(total_R=r,co_uF=cap,ff_uF=ff,delay_us=0.,port_A=.085,port_lag_us=100.,
             span_us=span,drift=0.,min_V=lo,FB_limit_mV=1000*(lo+.30),Vout=v,Vff=q,
             residual_spare_mV=1.e3*(.35-v),design=False,within=lo>-.25 and 0<=v<.35)


def stress():
    # Authorize no pulse from these estimates. Check the pulse envelope
    # for a possible 12 ms periodic chatter train, plus a sustained fault.
    for ambient,resistance,mos,period,co in product((60.,85.,105.,125.,145.),
            (18.4,20.,21.6),(.120,.75),(5000.,12000.,28000.,100000.),(49.528,172.224,172.802)):
        v=5.10
        # Quoted literature uses the exponent in the current pulse.
        # Keep the RC and 10-ms rectangular ceiling separate from
        # average heating. The total stored energy caps the latter.
        c=co+.2332
        en=.5*c*v*v/1000.
        power=v*v/resistance
        tau=(resistance+mos+.15)*c
        rated=.50*max(0.,min(1.,(155.-ambient)/85.))
        pulse=8.5*max(0.,min(1.,(155.-ambient)/85.))
        pavg=en*1000./period
        poff=power*exp(-20000./tau)
        mos_hot=(v/resistance)**2*mos
        switch=power*.25
        yield dict(ambient_C=ambient,R1409=resistance,RQ=mos,min_interval_us=period,C_uF=c,
                pulse_W=power,limiting_A=v/resistance,stored_mJ=en,avg_W=pavg,
                R1409_derated_W=rated,guide_W=pulse,tail_W_at_10ms=poff,
                peak_spare_W=pulse-power,average_spare_W=rated-pavg,
                stuck_on_excess_W=power-rated,peak_switch_W=switch,gate_hold_W=mos_hot,
                max_Q_peak_Zth=(150.-ambient)/switch,max_R_DC_Rth=(155.-ambient)/pavg,
                design=period>=12000. and ambient<=105.,
                within=pulse>power and rated>poff and rated>pavg)


def profile():
    for c,ff,span,r,fb,drift,level,t,eff in product(
            (49.528,170.34,172.224,172.802),(.2068,.22,.2332),(11000.,28000.),
            (18.4,22.5),(.792,.808),(-.0025,.0025),(0.,1.),(25.,50.,100.,400.,850.,1600.),
            (.70,.80)):
        o,_=output(c,ff,t,span,r,fb,eff,drift,level)
        o['design']=t>=400.
        o['within']=o['spare_480_mA']>0. and o['before_V']<=.35
        yield o
    for c,ff,t,eta,level in product((49.528,170.34,172.224,172.802),(.20,.22,1.,1.56),
             (100.,400.,850.),(.70,.80),(.20,.50,.90,1.)):
        o,_=output(c,ff,t,0.,1.e9,eta=eta,level=level)
        o['design']=False
        o['within']=o['spare_480_mA']>0. and o['before_V']<=.35
        yield o


def checks(where):
    for name,study in (('stroke',stroke),('bleed',stress),('warm',profile)):
        d=list(study())
        print(name,len(d),'regressions',sum(not r['within']for r in d if r['design']))
        require(all(r['within'] for r in d if r['design']), 'sensor criteria '+name)
        write(where/('watch-'+name+'-HOLD.csv'),d)


if __name__=='__main__':
    import sys
    checks(Path(sys.argv[1]))
