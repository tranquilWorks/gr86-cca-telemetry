"""X-only derivative compensation across the upper resistor. Not fitted."""
from itertools import product
from math import exp,sqrt,log
import controller
from circuit import sense

def pole(ra,rb,cb,lead,rs):
    # Transfer from X into SENSE divided by its DC gain. C in nF,
    # coefficients expressed in us. Nonzero series R gives no feedthrough.
    h=ra*rb/(ra+rb)
    a=.001*(h*cb+(h+rs)*lead)
    b=.000001*h*rs*cb*lead
    t=.5*(a+sqrt(a*a-4.*b))
    u=b/t
    z=.001*(ra+rs)*lead
    if lead==0.:return (1.,t,0.,1.)
    l=(t-z)/(t-u)
    return l,t,1.-l,u

def step(p,s):
    a,b,c,d=p
    return a*(-expm(b,s))+c*(-expm(d,s))

def expm(t,s):return exp(-s/t)-1.

def ramp(p,s):
    if s<=0.:return 0.
    a,b,c,d=p
    return a*(s+b*expm(b,s))+c*(s+d*expm(d,s))

def peak(p):
    a,b,c,d=p
    if a>=0.:return 1.
    tp=log(-c*b/(a*d))/(1./d-1./b)
    return step(p,tp)

def solve(z,v,t=6000.):
    if z(t)<v:return -1.
    left=0.
    for _ in range(40):
        m=(left+t)*.5
        if z(m)<v:left=m
        else:t=m
    return t

def choices():
    yield 0.,0.
    for cap in (4.7,10.,22.,82.):
        for r in (499.,1000.,2000.,4530.,10000.,16000.,19600.,22600.,33200.):
            yield cap,r

def trial(lead,rs,flip):
    pol=1 if flip>0 else -1
    p=sense('E4080_120',pol)
    ra=10000.*(1+pol*.005)
    rb=2000.*(1-pol*.005)+120.*(1-pol*.05)
    rf=rs*(1+pol*.0125)
    cap=lead*(1+pol*(.02 if lead in (4.7,82.) else .06))
    cbase=(1.55 if flip>0 else 1.47)
    poles=pole(ra,rb,cbase,cap,rf)
    return p,poles

def candidates():
    rows=[]
    for lead,rs in choices():
        for top,leg,cap,series,bottom in product((-1,1),repeat=5):
            ra=10000.*(1+top*.005)
            rb=2120.+leg*16.
            ratio=1.+ra/rb
            cb=1.55 if bottom==1 else 1.47
            cf=lead*(1+cap*(.02 if lead in (4.7,82.) else .06))
            rf=rs*(1+.0125*series)
            poles=pole(ra,rb,cb,cf,rf)
            m=peak(poles)
            floor=.768*(1.-.007)*.95*ratio-.020-.005*ratio-1.5e-6*ra
            early=.768*(1.+.007)*ratio+.020+.005*ratio+1.5e-6*ra
            catch=.768*(1.-.007)*1.003*ratio-.020-.005*ratio-1.5e-6*ra
            # Approximate first drop only up to X=4.614 V after 124us.
            # Lower/upper continuations bound a monotone two-slope approximation.
            a=(4.875-4.614)/124.
            b=(4.614-4.066)/(639.-124.)
            def until(s):return a*ramp(poles,s)+(b-a)*ramp(poles,s-124.)
            near=solve(until,4.875-floor,639.)
            # First positive full-rail excursion. No diode clamp credit.
            hard=5.1*(1.-m)/ratio-.005-.020/ratio-1.5e-6*ra/ratio
            # Represent a finite ramp by its exact start and stop steps.
            def dip(u,t=1.,fall=5.1):return fall*(ramp(poles,u)-ramp(poles,u-t))/t
            def worst(t):
                # Nonnegative pulse maximum occurs at t, at the stationary
                # point after t, or in the long-time limit.
                a,b,c,d=poles
                tt=0.
                if a<0.:tt=log(-c*expm(d,t)/(a*expm(b,t)))/(1./d-1./b)
                return min(0.,5.1-dip(t,t),5.1-dip(t+max(0.,tt),t))/ratio-.005-.020/ratio-1.5e-6*ra/ratio
            rc=poles[1]
            gain=step(poles,984.456)
            # Earliest release on a step held indefinitely. V=catch/gain
            # would exceed the DC threshold earlier and be at catch at tD.
            rows.append(dict(Cf_nF=lead,Rf_ohm=rs,RA=ra,RB=rb,Cbase_nF=cb,effective_nF=cf,RF=rf,
                  ratio=ratio,slow_tau_us=rc,peak_gain=m,slow_gain=poles[0],fast_tau_us=poles[3],
                  trip_at_X=floor,trip_us=near,miss_639=near<0.,absolute_V=hard,
                  one_us_V=worst(1.),hundred_us_V=worst(100.),millisecond_V=worst(1000.),
                  gentle_V=worst(3000.),rearm_X_V=catch/gain,
                  first_125us_gain=step(poles,125.),X_step_margin_mV=1e3*(4.84-early)/m,
                  SENSE_peak_V=5.10*m/ratio+.005+.020/ratio+1.5e-6*ra/ratio,
                  at_first_reverse=4.875-until(124.),at_RUN=4.875-until(639.)))
    return rows

def panel():
    data=candidates()
    rows=[]
    for c,r in choices():
        a=[t for t in data if (t['Cf_nF'],t['Rf_ohm'])==(c,r)]
        floor=lambda k:min(t[k] for t in a)
        peak=lambda k:max(t[k] for t in a)
        t=None if any(q['miss_639']for q in a)else peak('trip_us')
        rows.append(dict(Cf_nF=c,Rf_ohm=r,checks=len(a),time_to_5pct_us=t if t else '>639',
             disabled_at_100us_us=t+100.+10. if t else '>749',
             min_jump_SENSE_mV=floor('absolute_V')*1e3,
             min_fast1_SENSE_mV=floor('one_us_V')*1e3,
             min_fast100_SENSE_mV=floor('hundred_us_V')*1e3,
             min_fast1ms_SENSE_mV=floor('millisecond_V')*1e3,
             min_gentle_SENSE_mV=floor('gentle_V')*1e3,
             step_trip_mV=floor('X_step_margin_mV'),peak_SENSE_V=peak('SENSE_peak_V'),
             earliest_rearm_step_X_V=floor('rearm_X_V'),min_early_X_us=floor('trip_us'),
             through_jump=floor('absolute_V')>=-.30,
             by_negative=t is not None and t+110.<124.,by_100mA=t is not None and t+110.<670.))
    return rows

