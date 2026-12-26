"""Analytical off, ramp and two-node response of an unfitted SS pin observer."""
from math import exp,log,inf,sqrt
from itertools import product
from controller import require
from circuit import F1,delay
from network import G

def installed():
    # 1 MΩ R414 is the reference isolation. Other values are pressures.
    for r,err in ((53600.,.0125),(470000.,.025),(1000000.,.0125),
                  (1000000.,.035),(2200000.,.05)):
        for sign in G:
            yield r,err,sign,r*(1.+sign*err)

def ramps():
    lo,hi=delay(.270,.020,25.)
    rows=[]
    for (nom,err,s,r),css,iss,extra,cap,hp in product(installed(),(19.8,23.32,24.2),
                  (1.8,2.2),(-50.,50.,150.),(25.,50.),(-.020,0.,.25)):
        # µA × MΩ gives V. nF × kΩ gives µs.
        source=iss-extra*.001
        fixed=hp+r*source*1.e-6
        tau=.001*css*r
        def ramp(target):
            # Ideal sink at Vp only while SS>Vp. Full cap load up to that point.
            v0=max(hp,0.)
            if fixed<=target:return inf
            return 1000.*css*v0/source+tau*log((fixed-v0)/(fixed-target))
        def charge(target):
            return (css+.001*cap)*1000.*target/source
        def show(t):return ''if t==inf else t
        reference=1000.*1.013*css/iss
        # X catches up at a conditional SS=0.45 V. Allow another clamp interval
        # through POR at X. Charge missing from the pin at unclamp is additional.
        extraHold=600.
        ss_ready=.45
        held=ramp(ss_ready)
        added=(ss_ready-hp)*cap/source
        guard=held+extraHold+charge(1.013-ss_ready)+added
        # Charge the complete added dwell to F1 even if it fitted inside the
        # original converter start margin. Include both cold detector delays.
        f1_base=F1+(hi+1800.+600.+150.+50.+12.*log(1.7/.30))*.001
        mA=max(0.,(5.-hp)/r)*1000.
        rows.append(dict(Rnom=nom,installed_tol=err,sign=s,Rfeed=r,C138_nF=css,
               ISS_uA=iss,net_error_nA=extra,pin_pF=cap,forced_pin_V=hp,
               claimed_clamp=hp<=0.,cross_X_V=ss_ready,unloaded1V013_us=reference,
               float1V013_us=charge(1.013),delta_to_13444_us=13444.-charge(1.013),
               clamp_ceiling_V=fixed,can_boot=fixed>ss_ready,can_track=fixed>1.2,
               force_to_X_us=show(held),force_to_1V013_us=show(ramp(1.013)),
               force_to_1V2_us=show(ramp(1.2)),delay_loading_us=show(guard-reference),
               reserve_cond_ms=show(930.-f1_base-(guard-reference)*.001)if guard<inf else '',
               reserve_permanent_ms=show(930.-f1_base-(ramp(1.013)-reference)*.001)
                         if fixed>1.013 else '',peak_uA=1000.*mA,
               maximum_injection_mV=mA/(1./12200.+1./75000.),
               short_power_uW=1.e6*(5.-hp)**2/r))
    return rows

def crossing(c,d,r,rd,start,i_f,i_p,q):
    # Initial equilibrium has leakage drawn by the detector. The detector Vp
    # follows Vss through a series resistor. Both capacitors return to ground.
    # d=Csense, c=C138 (µF), ip=pin current, if=discharge source (A).
    offset=i_p*r
    end=rd*(i_f-i_p)
    init=start-offset
    if init<=q:return 0.,0.,0.
    target=q+offset
    if target<=end:return inf,inf,inf
    # Natural response with Vp' initially zero uses two real time constants.
    a=rd*c+(r+rd)*d
    b=r*rd*c*d
    t1=.5*(a+sqrt(a*a-4.*b))
    t2=b/t1
    def pin(t):
        return (end-offset)+(start-end)*(t1*exp(-t/t1)-t2*exp(-t/t2))/(t1-t2)
    left,right=0.,50.*t1
    require(pin(left)>q>=pin(right),'SS detector crossing')
    for _ in range(45):
        mid=(left+right)*.5
        if pin(mid)>q:left=mid
        else:right=mid
    return right,t1,t2

def drops():
    rows=[]
    for (nom,err,s,r),css,rd,start,cp,polar in product(installed(),(19.8,24.2),
             (1000.,2000.,4000.,8000.),(1.20,1.23,3.27,4.95),(10.,25.,50.),G):
        q=.387-.010-.020-.005 if polar<0 else .400+.020+.005
        i_pin=polar*50.e-9
        after=0. if polar>0 else 2.2e-6
        at,t1,t2=crossing(css*.001,cp*1.e-6,r,rd,start,after,i_pin,q)
        # Relative to the first reverse sample of the local fault. This is
        # timing pressure only. The coupled jobs independently solve current.
        rows.append(dict(Rnom=nom,installed_tol=err,sign=s,Rfeed=r,C138_nF=css,RSSD=rd,
             initial=start,pin_pF=cp,down_sign=polar,source_uA=after*1.e6,
             pin_nA=i_pin*1.e9,pin_trip_V=q,start_pin_V=start-r*i_pin,
             present_slow_us=t1,present_fast_us=t2,
             first_low_us=at,until_20us=at+20.,until_100us=at+100.,
             post_32us_spare=124.-at-32.,post_120us_spare=124.-at-120.,
             misses_short_25=at>25.,misses_short_100=at>100.,
             active_pin_high_mV=1000.*(1.2-r*abs(i_pin)-.439),
             pin_abs_spare_mV=1000.*(7.-start+r*i_pin)))
    return rows

