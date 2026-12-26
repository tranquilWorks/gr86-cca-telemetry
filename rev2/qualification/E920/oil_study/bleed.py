"""Passive and isolated discharge comparisons on the fitted U502 network.

Units are volts, ohms, mA, microfarads and milliseconds. No clamp credit.
The initial X condition and protected branch are phase-locked to oil_decay.
"""
from math import exp, log, sqrt
from itertools import product
from oil_decay import CXS, OILS, RX

RA = 12700.*.99
RB = 1010.
R0 = 100000.
LIMIT = .30
K = RB/(RA+RB)
Z = RB*(1.-K)
LOCAL = 1.56
DIV_TAU = Z*LOCAL*.001
CHOICES = (100000., 82000., 75000., 71500., 69800., 68000., 56000.,
           47000., 33000., 22000., 15000., 10000., 6800., 4700., 3300.,
           2200., 1500., 1000., 680., 470., 330., 220.)
TAILS = (0., .25, .5, 1., 2., 3., 5., 7.5, 10., 20., 50.)
LOADS = (0., .3, 1., 7.5, 75.)

def bisection(lo,hi,upper):
    for _ in range(48):
        mid=(lo+hi)*.5
        if upper(mid):
            hi=mid
        else:
            lo=mid
    return hi

def timing(cx,tail,active=55.,release=1.80):
    tc=RX*cx*.001
    v=active*RX*.001
    tp=tc*log((4.125+v)/(release+v))
    tx=cx*.001/(1./RX+.001*tail/release)
    def x(t):
        if t<tp:
            return (4.125+v)*exp(-t/tc)-v
        return release*exp((tp-t)/tx)
    return x,tp,tx

def state(c,bleed,load,initial=5.10,shift=0.,leak_uA=0.):
    # Treat bleed and lower arm as lifted together, optional positive
    # pin leakage charges the local capacitor. Include both RC states.
    g,h,l=1./RA,1./RB,1./bleed
    tr=1.e3*((g+l)/c+(g+h)/LOCAL)
    det=1.e6*(g*h+g*l+h*l)/(c*LOCAL)
    fast=.5*(tr+sqrt(tr*tr-4.*det))
    slow,quick=fast/det,1./fast
    stop=shift+(leak_uA*K*1.e-6-load*.001)/(l+1./(RA+RB))
    offset=(1.-K)*shift+Z*leak_uA*1.e-6
    z=(initial-stop)/(slow-quick)
    def p(t):
        a,b=exp(-t/slow),exp(-t/quick)
        v=stop+z*((slow-DIV_TAU)*a+(DIV_TAU-quick)*b)
        pin=offset+K*(stop+z*(slow*a-quick*b))
        rate=K*z*(b-a)
        return v,pin,rate
    # Above 3V the chosen current continues. Below 3V it may stop.
    # Hold the port at 3V forever after first passage to bound any tail.
    assert initial>3.>stop
    end=bisection(0.,slow*log((initial-stop)/(3.-stop))+2.*DIV_TAU,
                  lambda t:p(t)[0]<=3.)
    assert abs(p(end)[0]-3.)<1.e-7
    return p,slow,quick,end,offset+3.*K

def exposure(c,bleed,load,cx,tail,initial=5.10,shift=0.,leak=0.,delay=0.,active=55.):
    p,to,tf,end,hold=state(c,bleed,load,initial,shift,leak)
    rail,tp,tx=timing(cx,tail,active)
    def sample(t):
        v,pin,slope=p(t)
        x=rail(t+delay)
        return pin-x,t+delay,v,pin,x
    # Hold the full charge to delay. Before tp the available supply is
    # above any input. From max(tp,delay) the derivative magnitude ratio
    # is proportional to exp(a*t)-exp(b*t) where a>b. This grows until
    # log(b/a)/(a-b) for a<0 and indefinitely otherwise. Only its rising
    # part can generate an interior maximum of pin minus supply.
    left=max(0.,tp-delay)
    peak=max(sample(min(left,end)),sample(end))
    a,b=1./tx-1./to,1./tx-1./tf
    finish=min(end,log(b/a)/(a-b)) if a<0. else end
    if left<finish:
        t=bisection(left,finish,lambda t:-p(t)[2]*tx>=rail(t+delay))
        peak=max(peak,sample(t))
    # At end hold OIL at 3 V. Even an immediate shunt release cannot
    # charge above that level absent renewed sourcing. Pin is bounded by
    # hold+B*exp(-(t-end)/DIV_TAU). For these cases tx>DIV_TAU so the
    # difference has no later interior maximum. Before release X>=1.8.
    assert tx>=DIV_TAU and hold<LIMIT
    guard=LIMIT-max(hold,peak[0])
    return dict(oil_uF=c,port_load_mA=load,X_uF=cx,tail_mA=tail,
                release_ms=tp,to3_ms=end,peak_ms=peak[1],oil_V=peak[2],
                pin_V=peak[3],analog_V=peak[4],margin_mV=1000*(LIMIT-peak[0]),
                with_hold_mV=1000*guard)

def summarize(emit,records):
    old=records('auxiliary/oil-paired-HOLD.csv')
    charge=records('buck/sensor-oil-charge-HOLD.csv')
    selected=[r for r in charge if r['design']=='True']
    assert len(selected)==36 and len(old)==660
    fresh=min(float(r['port_guard_mA']) for r in selected if r['life']=='fresh')
    life=min(float(r['port_guard_mA']) for r in selected if r['life']=='life')
    branch=min(float(r['guard_85_mA']) for r in selected)
    rows=[]
    for resistance in CHOICES:
        scores=[]
        for n,(c,load,cx,tail) in enumerate(product(OILS,LOADS,CXS,TAILS)):
            e=exposure(c,resistance*1.05,load,cx,tail)
            scores.append(e)
            if resistance==R0:
                r=old[n]
                assert max(abs(float(r[k])-v) for k,v in zip(('oil_uF','oil_mA','X_uF','tail_mA_at_release'),(c,load,cx,tail)))<1.e-6
                assert abs(float(r['margin_mV'])-e['margin_mV'])<.00001
        # Debit only the change from the prior opposed 100k lower end.
        # The old 850uA remains present. A second bound retains all of
        # that allowance and debits the entire new resistance separately.
        def extra(v):return v*1.e3/.95*(1./resistance-1./R0)
        def minimum(group):return min(t['margin_mV'] for t in group)
        def misses(group):return sum(t['with_hold_mV']<0. for t in group)
        internal=[t for t in scores if t['oil_uF']<=OILS[2]]
        no_load=[t for t in internal if t['port_load_mA']==0.]
        seventy=[t for t in no_load if t['tail_mA']==7.5]
        need=max(float(r['bank_high_uF'])*25.5*(5.5+float(r['injection_uA']))/
               (1000.*(80.-75.-float(r['fixed_A'])*1.e3-float(r['required_reserve_mA'])-extra(5.10)))
               if 80.-75.-float(r['fixed_A'])*1.e3-float(r['required_reserve_mA'])>extra(5.10)
               else float('inf') for r in selected if r['life']=='fresh')
        rows.append(dict(nominal_ohm=resistance,peak_mW=5.30**2/(.95*resistance)*1.e3,
                delta_uA=extra(5.10)*1.e3,delta_5V3_uA=extra(5.30)*1.e3,
                fresh_uA=(fresh-extra(5.10))*1.e3,life_uA=(life-extra(5.10))*1.e3,
                gross_uA=(branch-extra(5.10))*1.e3,required_fresh_uF=need if need<1.e4 else 'impossible',
                fresh_5V3_uA=(fresh-extra(5.30))*1.e3,
                gross_replacement_fresh_uA=fresh*1.e3-5.10e6/(.95*resistance),
                misses_internal=misses(internal),misses_bare=misses(no_load),
                misses_harness=misses(scores)-misses(internal),guard_mV=minimum(internal),
                bare_7m5_mV=minimum(seventy),all_mV=minimum(scores)))
    emit('bleed',rows)
    assert rows[0]['misses_internal']==44
    assert not any(r['fresh_uA']>0 and not r['misses_internal'] for r in rows)
    crossings=[]
    for c,cx,tail,motion in product(OILS,CXS,TAILS,(False,True)):
        args=(5.30,.050,1.) if motion else (5.10,0.,0.)
        def spare(r):
            return exposure(c,r*1.05,0.,cx,tail,*args)['with_hold_mV']
        req=bisection(10.,1.e5,lambda r:spare(r)<0.) if spare(1.e5)<0. else 1.e5
        crossings.append(dict(oil_uF=c,X_uF=cx,X_tail_mA=tail,offset=motion,
              max_R_ohm=req,extra_5V1_uA=5.1e6/.95*(1./req-1./1.e5),
              guard100k_mV=spare(1.e5),guard75k_mV=spare(75000.)))
    emit('bleed-threshold',crossings)
    assert any(r['max_R_ohm']<1000. for r in crossings)
    return rows,crossings

def pulse(emit):
    # Single isolated episode. This assumes the new path owns the
    # discharge and takes no credit for R1218 in parallel. At 3 V
    # stop taking any credit for its operation. No ongoing backfeed.
    rows=[]
    for c,active,r,delay in product(OILS[2:],(55.,930.,1030.),
             (22.,33.,47.,68.,82.,100.,120.,150.,180.,220.,330.),
             (.3,1.,3.,5.,7.,10.,15.,20.)):
        def at(start):
            # The extra 1 ohm is the total high-side debit for FET,
            # wiring and contacts at the qualified VGS.
            return exposure(c,1.05*r+1.,0.,CXS[0],50.,5.30,.050,1.,start,active)
        z=at(delay)
        rail,tp,tx=timing(CXS[0],50.,active)
        last=RX*CXS[0]*.001*log((4.125+active*RX*.001)/(2.50+active*RX*.001))
        dmax=bisection(0.,60.,lambda t:at(t)['with_hold_mV']<0.) if at(0.)['with_hold_mV']>=0. else 0.
        # Gate charge from the oil side alone, worst full 100k pull
        # and 2 uA combined leakage. At 3 V OIL the gate has a 2.79 V
        # asymptote. Derive 2.5 V charge time per nF through this path.
        vg=3.-105000.*2e-6
        charge_ms_per_nF=-.105*log(1.-2.50/vg)
        high=5.35/(.95*r)
        energy=(.5*c*5.35**2+.5*LOCAL*.50**2)*.001
        # Positive ground shift makes the 3 V crossing later. Allow
        # no renewed energy after the isolated FET switches off.
        rows.append(dict(active_mA=active,resistor_ohm=r,delay_ms=delay,**z,
            latest_switch_ms=dmax,X_to2V5_ms=last,direct_VGS_spare_ms=last-delay-z['to3_ms'],
            gate_ms_per_nF=charge_ms_per_nF,peak_A=high,peak_W=5.35*high,
            initial_stored_mJ=energy,retry_stored_140ms_mW=energy/.14,
            clear=z['with_hold_mV']>0.))
    emit('dump',rows)
    assert any(not v['clear'] for v in rows)
    assert any(v['clear'] and v['direct_VGS_spare_ms']<0. for v in rows)
    return rows
