"""Staged U155 bypass study, independent of the processor reset."""
from math import expm1, log
from itertools import product

from report import require



def transfer(c,rail,rate,r158,rp,bleed,drain,earliest,profile="normal",step=.00005,sense=3.07):
    # SI. Conservative transfer while Q155 on. Give no channel
    # conduction credit below |Vgs|=1.8V. Limit on-state charge
    # to a source no lower than 2.30V during initial pickup.
    gain=bleed/(r158+bleed)
    top=r158*gain
    fast_limit=profile=="tracking"
    # Ideal channel response from 0.2 V tests early opening despite
    # the slower conduction expected from a real device.
    pickup=.20 if fast_limit else 2.30
    on_r=top+(.04 if fast_limit else .4)
    off_r=top+rp+.018
    t0=.0122 if profile!="late CT" else .0622
    delay=.012 if earliest else .028+.002
    trigger=sense*.985 if earliest else sense*1.015*1.025+.002
    us=rate*1e-6
    fast=-expm1(-step/(c*1e-6*on_r))
    slow=-expm1(-step/(c*1e-6*off_r))
    cell=0.
    trip=None
    opened=None
    off=False
    low=99.
    max_current=0.
    max_r=0.
    peak=0.
    for n in range(round(.180/step)):
        t=n*step
        ramp=min(rail,max(0.,t-t0)/us)
        source=ramp*gain
        rising=(source-cell)/on_r
        # The unconstrained transfer current would put the tap below
        # 2.30 V. Until the tap has acquired enough drive take only
        # the charge supported by the clamped source approximation.
        if off:
            i=(source-cell)/off_r
            dr=i*off_r-drain*off_r
            increment=slow*dr
        else:
            i=max(0.,min(rising,(source-pickup)/on_r))
            increment=fast*max(0.,(i-drain)*on_r)
        tap=source-i*top
        peak=max(peak,i+tap/bleed)
        if not off and tap>=trigger:
            if trip is None:
                trip=t
            if t>=trip+delay:
                off=True
                opened=t
        elif not off:
            trip=None
        else:
            low=min(low,tap-sense*1.015)
        if t>=.158:
            max_current=max(max_current,i-drain)
            max_r=max(max_r,i+tap/bleed)
        cell+=increment
    return dict(C206_uF=c,final_V=rail,slope_us_V=rate,r158_total=r158,
                R171_ohm=rp,R168_ohm=bleed,drain_uA=drain*1e6,mode=profile,edge="early" if earliest else "late",
                trip_ms=None if trip is None else trip*1000,off_ms=None if opened is None else opened*1000,
                dwell_guard_ms=None if opened is None else 158.-opened*1000,
                sustained_mV=None if low==99 else low*1000,core180_V=cell,
                residual_mA=1000*max_current,peak_R158_mA=1000*max_r,charge_path_mA=1000*peak)


def sequence(emit,peaks):
    # U155 SENSE and Q155 gate. The stated 2 ms extra includes 300 us
    # startup and passive charge. Verify actual hot leakage and capacitance.
    checks=[]
    for leak,ceff in product((.4,1.,4.),(2.27,5.,10.)):
        drop=103300*leak*1e-6
        target=.30
        gate_ms=None if drop>=target else 103300*ceff*1e-6*log((3.46-drop)/(target-drop))
        added=None if gate_ms is None else gate_ms+.3
        checks.append(dict(leak_uA=leak,Ceff_nF=ceff,steady_drop_mV=drop*1000,
            gate_ms=gate_ms,total_extra_ms=added,meets_2ms=added is not None and added<=2,
            nominal_pullup_uA=3.46/96700*1e6,load_error_from_SENSE_uV=1.25*5.332))
    require(checks[1]["meets_2ms"] and not checks[-1]["meets_2ms"],"pullup and gate leakage")
    emit("gate",checks)
    all_cases=[]
    for c,v,rate,rs,rp,rb,drain,early in product((544.,680.,816.),(3.25,3.35,3.46),
        (16883.25,23820.,31411.25),(4.45,5.332),(319.11,340.89),
        (990.,997.5),(11e-6,439.4e-6,.00050),(True,False)):
        all_cases.append(transfer(c,v,rate,rs,rp,rb,drain,early))
    require(len(all_cases)==1296,"timer population")
    for r in all_cases:
        require(r["off_ms"] and r["sustained_mV"]>0,"timer acquire or trip")
    # A *faster* real MOS may trip U155 sooner during the slow ramp,
    # leaving the capacitor with less charge when the bypass opens.
    pilot=[]
    for sense,rp in ((3.07,319.11),(2.79,319.11),(2.79,967.)):
        for c,us in product((544.,680.,816.),(16883.25,23820.,31411.25)):
            subset=[transfer(c,3.46,us,rs,rp,990.,leak,True,"tracking",.00001,sense)
                    for rs,leak in product((4.418,5.332),(11e-6,.00050))]
            critical=max(subset,key=lambda x:x["residual_mA"])
            pilot.append(dict(threshold=sense,**critical))
            if sense==3.07:
                all_cases.extend(subset)
    emit("transfer",pilot)
    require(max(r["residual_mA"] for r in pilot if r["threshold"]<3 and r["R171_ohm"]<330)>.5,
            "lower-threshold control")
    dr=max(r["residual_mA"] for r in all_cases)
    peak=max(r["peak_R158_mA"] for r in all_cases)
    worst=min(r["dwell_guard_ms"] for r in all_cases)
    critical=max(all_cases,key=lambda x:x["off_ms"])
    # Explicit low-bus, slow ramp and large-capacitor hazards.
    adverse=[transfer(c,v,31411.25,5.332,319.11,990.,.00050,False,mode)
             for c,v,mode in ((816.,3.20,"low"),(1432.08,3.25,"oversize"),(816.,3.25,"late CT"))]
    require(adverse[0]["off_ms"] is None and (adverse[-1]["off_ms"] or 1e6)>158.,"acquisition control")
    focus=[]
    for c,rate,edge in product((544.,680.,816.),(16883.25,23820.,31411.25),("early","late")):
        group=[r for r in all_cases if r["mode"]=="normal" and (r["C206_uF"],r["slope_us_V"],r["edge"])==(c,rate,edge)]
        focus.extend([max(group,key=lambda x:x[k]) for k in ("off_ms","residual_mA","peak_R158_mA")])
    emit("supervisor",focus+adverse)
    r=critical
    fine=transfer(r["C206_uF"],r["final_V"],r["slope_us_V"],r["r158_total"],
                  r["R171_ohm"],r["R168_ohm"],r["drain_uA"]*1e-6,False,step=.00001)
    require(abs(fine["off_ms"]-r["off_ms"])<.2,"trip integration")
    print("Independent timer",len(all_cases),"corners, worst dwell guard %.4f ms, residual %.4f mA, R158 %.4f mA"
          % (worst,dr,peak))
    require(worst>0 and dr+peaks["metered"]+.05+.011<.5
            and peak+peaks["metered"]+.5+.011<5,"dwell current")
    return dr,peak
