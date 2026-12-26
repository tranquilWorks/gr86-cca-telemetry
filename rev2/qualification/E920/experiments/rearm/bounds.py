"""Independent timing, charge and DC checks for the re-arm alternatives."""
from itertools import product
from math import exp,log,sqrt
from pathlib import Path
import csv
import numpy as np
from matrix import require
ROOT=Path(__file__).resolve().parents[2]
TOP=3.49
S=.024106

def load(name):
    with (ROOT/name).open() as f:return list(csv.DictReader(f))

def delay():
    # Preserve end-to-end 100 ns after the later input. No credit for
    # measurement uncertainty or output rise. Positive delta = PG first.
    for us,pg,raw in product((25.,65.,150.,750.,1750.,12000.,28000.),
            (0.,.40,25.,1000.,200000.),(0.,.4,300.,1000.,200000.)):
        for kind in ('both','PG','RAW'):
            ready=max(pg,raw)
            later={'PG':max(raw,pg+us),'RAW':max(pg,raw+us),'both':ready+us}[kind]
            yield dict(form=kind,lock_us=us,PG_us=pg,RAW_us=raw,
                PG_to_RAW_us=raw-pg,first_us=later,pay_us=later-ready,
                EN_room_ns=100.-1000.*(later-ready),delays_PG_only=kind!='RAW',
                launch_2s_left_ms=2000.-.001*later-2.,
                if_repeat_to_rearm_ms=31.80-.001*us-1.5)

def supervisor():
    # Counterexample only. CT open and level sense biased to the same
    # logic supply. MR driven by the existing AND. OD /RESET at GPS_EN.
    # Consider 33k2 pull-up, existing 110k pulldown to ensure passive reset.
    logic=load('interlock/logic-demand-HOLD.csv')
    rows=[r for r in logic if r['tag']=='125C' and r['model']=='coherent'
          and r['parasitic_pF']=='2' and r['tol']=='0.025' and r['running']=='True'
          and r['CAN_MHz']=='4.02' and r['SD_MHz']=='20.1']
    row,=rows
    old=TOP*1.e6/(110000.*.9875)+.3
    for v,up,down,pulse,mr in product((0.,.20,.80,1.,1.65,1.70,3.,3.46),
            (33200.*.9875,33200.*1.0125,1.e5), (110000.*.9875,110000.*1.0125),
            (.02,.05,.10,.40,.50,1.,2.,25.),(45.e3,90.e3)):
        r=up*down/(up+down)
        # 2.3 uA imposed aggregate source or sink at the charger node.
        high=(v/up-2.3e-6)*r
        unsupported=(v/up+2.3e-6)*r
        rise=r*50.e-6*log(high/(high-2.03)) if high>2.03 else ''
        # 1.5 uA rail plus 1.25 sense at the separate 6 V test point.
        run=(TOP/up+2.3e-6)*r/down*1.e6+2.75+2.3
        veto=2.75+2.30+TOP*(1./up+1./mr)*1.e6
        vmax=(TOP/up+2.3e-6)*r+.03
        yield dict(V3=v,Rup_ohm=up,R416_ohm=down,pulse_us=pulse,RMR_ohm=mr,
            logic_valid=v>=1.7,SENSE_ready=v>=3.,MR_nom_glitch_room_ns=1000.*pulse-50.,
            nominal_fall_room_ns=100.-500.,nominal_target_2us_ns=2000.-500.,
            active_high_lower_V=high-.03,VOH_spare_mV=(high-2.03)*1000.,
            unsupported_highZ_V=unsupported+.03,
            unsupported_EN_low_spare_mV=(.37-unsupported)*1000.,
            POR_sink_uA=1.e6*((v-.25)/up-.25/down)+2.3 if v>=1. else '',
            strong_low_upper_V=.43 if v>=1.7 else '',
            passive_rise_2V_us=rise,run_uA=run,veto_uA=veto,paid_uA=old,
            high_spare_uA=float(row['enabled_spare_uA'])+old-run,
            static_spare_uA=float(row['static_spare_uA'])+old-veto,
            bypass_high_uF=233.392+.156,within_235=233.392+.156<235.,
            abs_EN_lower_V=-.03-2.3e-6*r,abs_EN_upper_V=vmax,
            GPS_headroom_V=3.46-vmax)

def charge():
    for cap,pre,t,rate in product((1.5,2.783,3.432,3.795,4.,4.1745,4.5,5.148,5.9455,7.332),
            (3.42,3.58,3.68,3.78),(.4,10.,13.4,25.,25.4,65.4,150.4,500.,1000.,12000.,28000.),
            (163.8,171.,189.)):
        init=pre-.4*3.83/rate
        start=max(0.,(init+rate*.00001)*exp(-t/(rate*cap))-rate*.00001)
        conservative=min(cap*3.78,cap*(3.78-init)+(pre/rate+.000010)*t)
        require(conservative+1.e-10>=cap*(3.78-start),'charge cap')
        yield dict(C_upper_uF=cap,pre_V=pre,unsupported_us=t,R413_ohm=rate,
            preESR_V=init,nominal_lower_V=start,constant_uC=cap*(3.78-start),
            integrated_upper_uC=conservative,peak_length_us=conservative/(.5-S),
            from_zero_uC=cap*3.78,from_zero_us=cap*3.78/(.5-S),
            extra_if_1kHz_mA=conservative if t+conservative/(.50-S)<1000. else "")

def rated():
    for n,retained in product((2.2,3.,3.3,4.7),(.70,.85,.90,1.0)):
        cold=n*.90*.85*retained
        yield dict(nominal_uF=n,history_retention=retained,
            remaining_uF=cold,min_bias_AC_ratio=1.5/cold,
            min_fraction=1.5/n,if_no_uplift_uF=n*1.1*1.15,stress_uF=n*1.56,
            allowed_extra_factor_at_4uF=4./(n*1.1*1.15),
            excess_full_uC=3.78*n*1.56,fits_27u72=n*1.56*3.78<=27.72)

def charge_step(c1,c2,r1,r2,r):
    # Source held at 4.70. Solve each displacement including its own ESR.
    # Normal modes of C^(-1/2) G C^(-1/2), charge scaled by sqrt(C).
    g=np.array([1./r1,1./r2])
    z=1./(sum(g)+1./r)
    v=1./np.sqrt([c1,c2])
    mat=v[:,None]*(np.diag(g)-z*np.outer(g,g))*v[None,:]
    vals,q=np.linalg.eigh(mat)
    residue=(z*((g*v)@q))**2/vals
    require(min(vals)>0. and min(residue)>=0. and
          abs(z+sum(residue)-r)<1.e-9,'RC static normalization')
    def dist(t,ton):
        if t<0.:return 0.
        use=np.minimum(t,ton)
        return (z if t<=ton else 0.)+sum(-residue*np.expm1(-vals*use)*np.exp(-vals*(t-use)))
    return dist

def impedance_step(c1,c2,r1,r2,r):
    # Independent driving-point rational impedance. Z = r*(1+t1*s)
    # *(1+t2*s)/(1+a*s+b*s²), with t1 and t2 the individual series
    # ESR time constants. Recover step weights from DC and initial slope.
    t1,t2=r1*c1,r2*c2
    a=t1+t2+r*(c1+c2)
    b=t1*t2+r*(c1*t2+c2*t1)
    p=a+sqrt(a*a-4.*b)
    fast=p/(2.*b)
    slow=2./p
    z=r*t1*t2/b
    slope=z*(1./t1+1./t2-a/b)
    f=(slope-(r-z)*slow)/(fast-slow)
    m=(r-z)-f
    require(f>=-1.e-12 and m>=-1.e-12,'RC modal weights')
    def loss(t,d):
        def on(x):return r-m*exp(-slow*x)-f*exp(-fast*x)
        return on(t)-(on(t-d) if t>d else 0.)
    return loss

def recovery():
    for r,c1,c2,r1,r2 in product((2.97,3.,3.30,3.70,3.9,4.2),
           (7.70,12.0112681,31.20,34.32),(7.70,12.0112681,31.20,34.32),
           (.002,.120),(.002,.180)):
        step=charge_step(c1,c2,r1,r2,r)
        check=impedance_step(c1,c2,r1,r2,r)
        for charge,peak in product((3.24,3.432*3.78,4.1745*3.78,5.148*3.78,27.72),
                                    (.500,.525)):
            dc=4.70-S*r
            excess=peak-S
            ton=charge/excess
            def value(t):return dc-excess*step(t,ton)
            floor=value(ton)
            delta=max(abs(excess*(check(t,ton)-step(t,ton)))
                for t in (0.,.00001,ton/2.,ton,ton+.00001,ton+100.,500.,950.,1000.+ton,1500.,2000.))
            require(delta<1.e-9,'RC charge response cross-check')
            # Feed current follows voltage loss, not the prescribed LDO
            # pulse. The peak is at the last instant before un-loading.
            i_feed=(4.70-floor)/r
            require(S<i_feed<peak,'passive branch peak ordering')
            p_feed=i_feed*i_feed*r
            # For an isolated positive pulse, the integral of excess
            # feed current equals the delivered load charge after recharge.
            # i_feed² - S² <= (i_peak+S) times the excess at every instant.
            e_extra=r*(i_feed+S)*charge
            after=''
            if dc>4.60:
                a,b=ton,ton+1.e4
                require(value(b)>4.60,'tail bracket')
                for _ in range(45):
                    m=.5*(a+b)
                    if value(m)>=4.60:b=m
                    else:a=m
                after=b
            yield dict(R415_ohm=r,C408_uF=c1,C411_uF=c2,ESR408=r1,ESR411=r2,
                excess_uC=charge,peak_A=peak,width_us=ton,dc_V=dc,minimum_V=floor,
                input_spare_V=floor-2.70,settled_after_start_us=after,
                latest_start_for_1500_us=1500.-after if after!='' else '',
                V1500_end_at_500=value(1000.+ton),
                V1500_start_at_550=value(950.),V1500_start_at_1000=value(500.),
                peak_feed_A=i_feed,peak_feed_W=p_feed,extra_energy_cap_uJ=e_extra,
                average_at_1kHz_W_if_settled=S*S*r+e_extra*.001,
                impedance_error_V=delta,assumes_positive_R_C=True)

def chatter():
    # Counterexample classes for an enable delay. Every low input may
    # produce a falling action independently of what the timer captures.
    # Model one repeated word of a periodic pulse train at high V3.
    # Complete pulses only. No supply or charger recovery is inferred.
    for us,period,width,restarts,off in product((0.,25.,750.,12000.,28000.),
            (1.,25.,100.,1000.,20000.,200000.),(.02,.05,.10,.4,2.,25.),
            (False,True),(False,True)):
        if width>=period:continue
        high=period-width
        if off:unavailable=min(period,width+(us if restarts else 0.))
        elif restarts:unavailable=min(period,us)
        else:unavailable=0.
        sec=300.*unavailable/period
        yield dict(lock_us=us,period_us=period,low_us=width,
            recognized_by_timer=restarts,EN_withdrawn=off,
            mismatch=off!=restarts,missed_off=not off,
            earliest_next_high_us=width+(us if restarts else 0.),
            steady_high_available_us=period-unavailable,
            no_release=restarts and unavailable>=period,
            uncovered_fast_restart=off and (not restarts or us<25.),
            stale_during_low=not off and unavailable<period,
            envelope_off_s=sec,room_to_298_s=2.-sec,
            cycles_before_2s_lost=int(2.e6/unavailable) if unavailable>0. else '',
            indication='counterexample')
