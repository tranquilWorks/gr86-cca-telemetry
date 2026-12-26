"""High-impedance handover between old and new clock contacts.

A rising threshold can be anywhere from VIL through VIH. Calculate the
largest upward excursion in that band for a fixed unknown threshold before
the sink engages. No hysteresis is guaranteed. Compare finite-duration
clock slews rather than treating every host edge as a charge impulse.
"""
from math import exp,expm1
from itertools import product
from check import require


def gap(f,duty,phase,logic,rail,cl,cx,kick,leak,high,width,front,ro):
    # A clamped low or valid high *before* transfer. Impose the adverse
    # high just above guaranteed VOH, and continue to switch at the host.
    # Also exercise the partially completed falling edge separately.
    c=cl+cx
    tau=ro*c*.001
    bias=ro*leak*1.e-6
    slope=logic/front
    half=1000./f
    start=high if high>0 else .10*logic
    v=start+kick/c
    t=0.
    top=.625*rail
    bottom=.25*rail
    seen=0
    amplitude=0.
    last=0.
    post=0.
    # Host starts at the appropriate rail. At each edge integrate the
    # exact 1-pole response during a linear host-voltage ramp.
    up=not high>0
    begin=phase*half*((1-duty) if up else duty)
    def move(before,dt,i):
        return before+(bias+ro*i*.001-before)*(-expm1(-dt/tau))
    while begin<width:
        v=move(v,begin-t,0.)
        end=min(begin+front,width)
        after=move(v,end-begin,cx*slope*(1 if up else -1))
        if up:
            gain=min(after,top)-max(v,bottom)
            if gain>0:
                seen+=1
                amplitude=max(amplitude,gain)
                post=max(post,after)
                last=end
        v=after
        t=end
        begin+=half*(duty if up else 1.-duty)
        up=not up
    return seen,amplitude*1000,last,post


def verify(emit):
    data=[]
    # 198 copper alone estimates 6.54 pF on the socket branch, plus
    # ESD/contact and the card. No minimum load guarantee is available.
    for kind,cx,q,cl,f,width in product(("low","high","rail","fall"),(.13,.57,1.01),
            (1.,2.),(7.,12.,16.,25.,40.),(.3216,10.05,20.1),(0.,5.,12.,23.,30.,50.,73.)):
        ramp=1.25
        worst=None
        count=amb=0
        for d,a,v,sign,ro in product((.45,.55),(0.,.25,.5,.75,1.),
                      (3.11605,3.46),(-1.,1.),(22317.5,22882.5)):
            rail=v-.05
            start={"low":0.,"high":v*.8-.012,"rail":v,"fall":v*.49}[kind]
            for pull in (-12.5,12.5):
                n,delta,last,peak=gap(f,d,a,v,rail,cl,cx,sign*q,pull,start,width,ramp,ro)
                x=(n,delta,last,peak,d,a,v,sign*q,pull,ro,start)
                count+=1
                if n:amb+=1
                if not worst or x>worst:worst=x
        n,delta,last,peak,d,a,v,kick,pull,ro,start=worst
        data.append(dict(condition=kind,open_feedthrough_pF=cx,opening_pC=q,card_pF=cl,
             host_MHz=f,unclamped_ns=width,slew_ns=ramp,profiles=count,
             ambiguous_profiles=amb,possible_crossings=n,largest_interval_mV=delta,
             final_excursion_ns=last,excursion_peak_V=peak,duty=d,phase_fraction=a,
             logic_V=v,starting_V=start,signed_kick_pC=kick,backfeed_uA=pull,R818=ro))
    emit("clock-aperture",data)
    for c in (.13,.57,1.01):
        rows=[r for r in data if r["open_feedthrough_pF"]==c and
               r["unclamped_ns"]<=50 and r["opening_pC"]==1.]
        print("Gap",c,*(sum(r["ambiguous_profiles"] for r in rows if r["condition"]==k)
                                 for k in ("low","high","rail","fall")))
    require(max(r["possible_crossings"] for r in data if r["unclamped_ns"]==0.)==0 and
            any(r["possible_crossings"] for r in data if r["condition"]=="fall" and
                r["open_feedthrough_pF"]==.13 and r["opening_pC"]==1.) and
            min(r["profiles"] for r in data)==160,"open aperture pressure")
    slope_bound(emit)


def slope_bound(emit):
    """Necessary clamping strength to exclude re-crossing for any phase.

    The receiver's unknown fixed fraction may be anywhere in the transition
    band. At a crossing, V' must not exceed (receiver threshold)'. An
    adverse rail slope tightens this condition. Bound that derivative using
    the highest possible fraction, but available resistor current using
    the lowest. Unknown charge slew is a separate physical measurement.
    """
    from csv import DictReader
    from check import BASE
    records=list(DictReader((BASE/"logic-demand-HOLD.csv").open()))
    service=[r for r in records if r["running"]=="True" and r["model"]=="coherent" and
        r["tag"]=="125C" and float(r["parasitic_pF"])<=2. and float(r["CAN_MHz"])<=4.02]
    active=min(float(q["enabled_spare_uA"]) for q in service)
    idle=min(float(q["static_spare_uA"]) for q in service)
    budget=3.49e6/(22600.*.9875)+min((active-20.)/.55,idle-20.)
    Rmin=3.49e6/budget/.9875
    rows=[]
    for rail,loss,cl,cx,slope,q,span in product((2.3,2.7,3.11605,3.46),
        (.0,.03,.25),(7.,40.),(.0,.01,.13,.57,1.01),(1.,2.,3.),
        (0.,1.,2.),(.25,1.,5.)):
        if q==0. and span!=1.:continue
        available=.25*rail-.030
        edge=cx*slope
        impulse=q/span
        extra=(cl+cx)*.625*loss*.001
        demand=.020+edge+impulse+extra
        unrestricted=1.e3*available/demand
        maxnom=unrestricted/1.0125
        worst_pull=3.49e6/maxnom/.9875
        pull=1000*available/(22600.*1.0125)
        closed=pull+1000*available/(150.*1.033+16.)
        rows.append(dict(receiver_supply_V=rail,rail_fall_V_us=loss,card_load_pF=cl,
             coupling_pF=cx,host_V_ns=slope,kick_pC=q,kick_duration_ns=span,
             leakage_uA=20.,host_rise_uA=1000*edge,kick_uA=1000*impulse,
             receiver_motion_uA=1000*extra,available_V=available,
             highZ_R818_max_nominal_ohm=maxnom,R818_min_nominal_ohm=Rmin,
             R818_budget_uA=budget,passive_cost_uA=worst_pull,
             feasibility_uA=budget-worst_pull,highZ_spare_uA=1.e3*(pull-demand),
             clamped_spare_uA=1.e3*(closed-demand),
             instantaneous_step_mV=1.e3*q/(cl+cx)))
    emit("clock-monotone",rows)
    weak=[r for r in rows if r["host_V_ns"]==3 and r["kick_pC"]==0. and
               r["coupling_pF"]==.13 and r["rail_fall_V_us"]==.03]
    seated=[r for r in rows if r["kick_pC"]==0.]
    require(len(weak)==8 and max(q["feasibility_uA"] for q in weak)<0 and
            min(q["clamped_spare_uA"] for q in seated)>0. and
            min(q["clamped_spare_uA"] for q in rows)<0. and
            max(q["feasibility_uA"] for q in rows)>0.,"phase-free resistor challenge")
    print("Clock guaranteed phase-free threshold challenge at .13 pF and no kick",
           Rmin,min(q["highZ_R818_max_nominal_ohm"] for q in weak),
           min(q["clamped_spare_uA"] for q in seated))
