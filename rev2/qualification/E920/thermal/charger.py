"""Correlate GNSS charge and decay with switched and hot-terminal estimates.

The maximum loss expression assumes independent peaks in the bypass pair.
The single-pulse area in a finite solver window is not an integral over
idle time. Report it separately from the analytic repeat bound.
"""
from itertools import product
import math
from common import E,HERE,read,require


def envelopes():
    # (A) installed and excess current stresses across operational and
    # duration controls. Keep the hard-short high branch separate.
    for tag,r,v in (('installed',171.,3.83),('six-stack',167.,3.83),
                    ('all-stack',163.8,3.83),('nominal',180.,3.60)):
        for temp in (60.,85.,105.,115.,125.,140.):
            w=v*v/r
            den=max(0.,min(1.,(155.-temp)/85.))
            p=.25*den
            yield dict(arm='R413',mode=tag,ohm=r,V=v,T_C=temp,
                 amps=v/r,pulse_uJ='',recurrence_ms='',peak_W=w,sustained_W=w,
                 ambient_W=p,ambient_spare_mW=(p-w)*1000.,terminal_spare_mW='',
                 maximum_K_W=(155.-temp)/w,source='R413 over empty C407')
    # (B) pessimistic extra heat. At each pulse remove the full energy
    # of C409 through R415, and start the input bank empty. Even a rapid
    # repeated loss cannot recharge a bank beyond its measured excursion.
    # A charge reversal through another full rail is a separate fault.
    for tag,r,peak,bank,recur,temp in product(
         ('max total','added stress','static short'),
         (2.90,2.97,3.,3.70,3.90),(.500,), (15.40,68.64),
         (1.,12.,28.,150.,200.),(60.,85.,105.,125.,145.)):
        continuous=.024106
        cap=27.72
        active=peak if tag=='max total'else .525
        # Source energy is deliberately larger than 0.5*C(V)^2.
        # Cap units are uF. Retain even combinations too fast to
        # have discharged completely. Average cannot exceed peak.
        extra=(5.11*5.11*bank+5.11*cap)
        pmax=active**2*r
        average=min(pmax,continuous**2*r+extra*.001/recur)
        if tag=='static short':average=pmax
        p=.50*max(0.,min(1.,(155.-temp)/85.))
        yield dict(arm='R415',mode=tag,ohm=r,V=5.11,T_C=temp,
               amps=active,pulse_uJ=extra,recurrence_ms=recur,peak_W=pmax,
               sustained_W=average,ambient_W=p,ambient_spare_mW=(p-average)*1000.,
               terminal_spare_mW=(1.5-pmax)*1000. if temp<=105. else '',
               maximum_K_W=(155.-temp)/average,source='external pulse qualification pending')


def captured():
    import input_native
    for w in ('80',''):
        for study in (*input_native.PROGRAMS,'refill','rebound','resistance'):
            path=E/'buck'/('pwm'+w+'-'+study+'-HOLD.csv')
            rows=read(path)
            service=study in input_native.PROGRAMS
            for group in ('installed','diagnostic'):
                counts=0
                maximum=off=peak=pkW=dose=rms=0.
                for r in rows:
                    owned=input_native.installed_case(study,r) if service else r.get('design','True')=='True'
                    if owned!=(group=='installed'):continue
                    counts+=1
                    amps=float(r['peak415_A'])
                    ohm=float(r['R415_total'if service else'R415'])
                    initial=float(r['disabled415_A'])if service else 0.
                    area=float(r['A2us415'])*ohm if service else float(r['loss415_uJ'])
                    require(amps>=initial>=0 and area>=0 and ohm>=0 and
                             all(map(math.isfinite,(amps,initial,area,ohm))),'R415 capture')
                    maximum=max(maximum,ohm)
                    off=max(off,initial)
                    peak=max(peak,amps)
                    pkW=max(pkW,amps*amps*ohm)
                    dose=max(dose,area)
                    rms=max(rms,math.sqrt(area*1.e-6/ohm))
                if counts:
                    yield dict(width=w or '90',study=study,classification=group,count=counts,max_R_ohm=maximum,
                       startup_off_peak_A=off if service else '',peak_A=peak,peak_W=pkW,
                       peak_terminal_spare_W=1.5-pkW,integrated_uJ=dose,
                       one_window_per_second_RMS_A=rms,origin='simulated steps only',status='HOLD')


def screen(rows,capture):
    require(len(rows)==774,'R415 repetition')
    p=[r for r in rows if r['arm']=='R415']
    for r in rows:
        require(abs(r['peak_W']-r['amps']**2*r['ohm'])<1.e-8 and
                abs(r['sustained_W']+r['ambient_spare_mW']*.001-r['ambient_W'])<1.e-9,
                'R415 arithmetic')
    require(all(q['peak_W']<1.5 and q['ambient_spare_mW']>0.
                for q in p if q['mode']!='static short' and q['T_C']<=105. and
                q['recurrence_ms']>=12.) and
            any(q['mode']=='static short' and q['ambient_spare_mW']<0. for q in p)and
            any(q['mode']=='all-stack' and q['T_C']==125. and q['ambient_spare_mW']<0. for q in rows),
            'repetition or adverse control')
    selected=[q for q in capture if q['classification']=='installed']
    require(len(selected)==16 and all(q['count']>0 and q['peak_A']>0. and
           q['integrated_uJ']>0. and q['peak_terminal_spare_W']>0. and
           abs(q['peak_W']+q['peak_terminal_spare_W']-1.5)<1.e-9 for q in selected),
           'terminal pulse screen')


def fill(c1,c2,r1,r2,r,T,v):
    """Two unequal bypass branches at U405. V, A, ohm, uF, us, uJ.

    For zero initial voltage, step current at R415 is a sum of two
    decreasing exponentials. Determine its coefficients from initial
    series conductance and total transferred charge. Convolve the
    linear source ramp and integrate through complete relaxation.
    """
    det=r*(r1+r2)+r1*r2
    trace=((r+r2)/c1+(r+r1)/c2)/det
    prod=1./(c1*c2*det)
    fast=.5*(trace+math.sqrt(trace*trace-4.*prod))
    slow=prod/fast
    g=1./(r+r1*r2/(r1+r2))
    a=(c1+c2-g/fast)/(1./slow-1./fast)
    b=g-a
    require(fast>slow>0 and min(a,b)>-1.e-12,'initial conductance')
    # No ESR idealization across the two legs, no steady linear load
    # or reverse current in this incremental capacitor-only experiment.
    if T==0.:
        state=((a*v,slow),(b*v,fast))
        integral=sum(x*y/(s+t) for x,s in state for y,t in state)
        return g*v, r*integral
    response=((a*v/(T*slow),slow),(b*v/(T*fast),fast))
    step=lambda k:-math.expm1(-k*T)
    peak=sum(x*step(s)for x,s in response)
    integral=sum(x*y*(T-step(s)/s-step(t)/t+(step(s+t)+step(s)*step(t))/(s+t))
                 for x,s in response for y,t in response)
    return peak,r*integral


def ramps():
    for c1,c2,r1,r2,r,t in product((7.7,34.32),(7.7,34.32),(.002,.120),(.002,.180),
                (2.90,2.97,3.,3.70,3.90),(0.,100.,1000.,1200.,1700.,2000.,10000.,50000.,86000.)):
        v=5.11
        pk,heat=fill(c1,c2,r1,r2,r,t,v)
        upper=(c1+c2)*v*v*.5
        cap=v/r if not t else min(v/r,v*(c1+c2)/t)
        watts=pk*pk*r
        rated=.50*(155.-125.)/85.
        yield dict(C408_uF=c1,C411_uF=c2,ESR408=r1,ESR411=r2,R415=r,rise_us=t,
            peak_A=pk,conservative_A=cap,heat_uJ=heat,bank_uJ=upper,peak_W=watts,
            sink_125C_W=rated,ambient_spare_W=rated-watts,terminal105_spare_W=1.5-watts,
            controlled=bool(t>=1700.),status='HOLD')


def verify_ramp(records):
    require(len(records)==720,'bypass activation')
    for r in records:
        require(0.<r['peak_A']<=r['conservative_A']*(1.+1.e-8) and
                0.<r['heat_uJ']<=r['bank_uJ']*(1.+1.e-8) and
                abs(r['peak_W']-r['peak_A']**2*r['R415'])<1.e-10,
                'incremental peak or energy')
    require(all(r['ambient_spare_W']>0. and r['terminal105_spare_W']>0. for r in records if r['controlled'])
            and any(r['peak_W']>8. for r in records if r['rise_us']==0.)
            and any(r['ambient_spare_W']<0. for r in records if r['rise_us']==1000.),
            'preserve hot-plug and fast-ramp stresses')
    # Independent identity with two identical ESR times.
    for cap in (7.70,34.32):
        for r in (2.90,3.70,3.90):
            for t in (0.,1.,1000.,86000.):
                eq=r+.060
                tau=2.*cap*eq
                pk,heat=fill(cap,cap,.120,.120,r,t,5.11)
                current=5.11/eq
                if t:
                    current*=tau/t*(-math.expm1(-t/tau))
                require(abs(pk-current)<1.e-8,'symmetric bypass current')
                if not t:
                    require(abs(heat-cap*5.11**2*r/eq)<1.e-6,'symmetric energy')
