"""Use actual switched study rows. Keep F1/IGN timestamps distinct from local slew."""
import csv
from itertools import product
from check import BASE,require
from levels import dividers
from life import extended,stack

BUCK=BASE.parent/"buck"


def read(name):
    with (BUCK/(name+"-HOLD.csv")).open() as f:
        return list(csv.DictReader(f))


def run(emit):
    slow(emit)
    data=[]
    curves=read("watch-collapse")
    require(len(curves)==128,"loss ramp coverage")
    for v,network,err in product((3.,3.11605,3.46),(dividers,extended),(0.,.038019,.048)):
        threshold=network(v)[1]-err
        for delay in (1.3,2.2,2.45,3.,10.,20.):
            for rate in (.02,.10,.20225,.25):
                candidates=[]
                for row in curves:
                    if abs(float(row["fall_V_us"])-rate)>1e-7:
                        continue
                    first,reason=min((float(row[key+"_us"]),key) for key in ("PAST","XY","CORE","overcurrent","guardedXY","EN","sense")
                                     if float(row[key+"_us"])>0)
                    t=(float(row["initial"])-threshold)/rate
                    # Subtract one entire 440 kHz cycle for phase granularity in addition
                    # to the switched integration step and the circuit delay allowance.
                    slack=first-t-delay-.025-1/.44
                    candidates.append(dict(profile=network.__name__,logic_V=v,fall_V_us=rate,delay_us=delay,cases=32,
                        warning_V=threshold,extra_mV=1000*err,source=row["source"],initial_V=row["initial"],
                        offset_us=row["offset_us"],trip_us=t,latest_edge_us=t+delay,
                        first_exit_us=first,first_exit=reason,solver_us=.025,phase_us=1/.44,
                        spare_us=slack))
                require(len(candidates)==32,"ramp subset")
                data.append(min(candidates,key=lambda row:row["spare_us"]))
    emit("collapse",data)
    fitted=[r for r in data if r["logic_V"]>=3.11605 and r["delay_us"]<=3.]
    require(min(r["spare_us"] for r in fitted)>0 and min(r["spare_us"] for r in data)<0,"warning spare")
    print("Coupled switched warning spare us",min(r["spare_us"] for r in fitted))

    records=[]
    lag=[]
    for r in read("watch-ingress-edges"):
        # Preserve raw time brackets from NGspice. The F1 and local clocks
        # are shared, but each edge still carries its own solver uncertainty.
        available=sorted(float(name[5:-3]) for name in r if name.startswith("VIN5_"))
        start=float(r["event_us"])
        def bracket(target):
            # Input deck levels are specified to six decimals. Add 1 ns to
            # each side at the nearest exact marker for rounding uncertainty.
            closest=min(available,key=lambda t:abs(t-target))
            if abs(closest-target)<=.5e-6:
                target=closest
            l=max(t for t in available if t<=target)
            h=min(t for t in available if t>=target)
            t1,t2=float(r[f"VIN5_{h}_us"]),float(r[f"VIN5_{l}_us"])
            early=t1-float(r[f"bracket_{h}_us"])
            late=t2+float(r[f"bracket_{l}_us"])
            interp=t1+(h-target)*(t2-t1)/(h-l) if h>l else t1
            # The source study already subtracts the event origin from
            # VIN5 entries. Only the F1 column is still an absolute stamp.
            return early-.001,interp,late+.001
        for v,delay,network in product((3.11605,3.46),(1.3,2.2,2.45,3.),(dividers,extended)):
            w=network(v)
            earliest=bracket(w[2])[0]
            lo,mid,hi=bracket(w[1])
            six=bracket(6.)[0]
            records.append(dict(profile=network.__name__,ramp=r["group"],index=r["row"],origin=r["trigger"],
                event_us=start,logic_V=v,delay_us=delay,F1_12V_us=float(r["first_F1_low_us"])-start,
                inlet_V=r["source_V"],minimum_F1_V=r["minimum_F1_during_edge_V"],
                prerelease_spare_mV=float(r["F1_spare_V"])*1e3,
                early_warning_V=w[2],earliest_warning_us=earliest,
                late_warning_V=w[1],late_lower_us=lo,interpolated_us=mid,late_upper_us=hi,
                last_possible_edge_us=hi+delay,earliest6_us=six,
                bracket_to6_spare_us=six-hi-delay,interpolated_to6_spare_us=six-mid-delay))
        for extra,delay in product((0.,.008,.016,.038019,.048),(1.3,2.2,3.)):
            w=extended(3.11605)[1]-extra
            _,mid,hi=bracket(w)
            six=bracket(6.)[0]
            lag.append(dict(ramp=r["group"],index=r["row"],origin=r["trigger"],
                 sense_extra_mV=extra*1000,warning_V=w,delay_us=delay,late_hi_us=hi,
                 last_edge_us=hi+delay,bracket_spare_us=six-hi-delay,
                 interpolated_spare_us=six-mid-delay))
    emit("ingress-lag",lag)
    require(len(lag)==180 and min(r["bracket_spare_us"] for r in lag
                if r["sense_extra_mV"]<=48.)>0,"48 mV bracket")
    native=[]
    rows=read("watch-vin-route")
    require(len(rows)==96,"VIN route matrix size")
    for i,r in enumerate(rows):
        # Two symbols moved to a series chain. Old trial files may
        # still reproduce a positive bracket but no longer describe the
        # monitor, including its loading of the routed pickup.
        require(set(("mid_pF","input_pF")).issubset(r) and
                float(r["mid_pF"])==1. and float(r["input_pF"])==25. and
                float(r["explicit_ohm"])==100000.+10000.+10000.+14.3 and
                abs(float(r["late_warning_V"])-extended(3.11605)[1])<1.e-8 and
                abs(float(r["low_logic_warning_V"])-extended(3.)[1])<1.e-8,
                "VIN route R812 series divider and trigger")
        for delay in (1.3,2.2,3.,10.):
            slack=float(r["first_6V_us"])-float(r["R812_latest_us"])-delay
            low=float(r["first_6V_us"])-float(r["R812_low_latest_us"])-delay
            require(abs(slack+delay-3.-float(r["warning_spare_us"]))<.00001 and
                    abs(low+delay-3.-float(r["low_logic_spare_us"]))<.00001,"VIN route clock")
            native.append(dict(index=i,source_V=r["source_V"],bank=r["bank"],key_off=r["key_off"],
                     copper=r["copper"],tau_ns=r["load_tau_ns"],dt_us=r["dt_us"],
                     lag_mV=float(r["R812_lag_mV"]),delay_us=delay,slack_us=slack,
                     reduced_logic_spare_us=low))
    with (BASE.parent/"controls/117/buck/vin-route-HOLD.csv").open() as f:
        old=list(csv.DictReader(f))
    require(len(old)>=48 and min(float(r["low_logic_spare_us"]) for r in old)<0,
            "legacy low-voltage control")
    require(len(native)>=384 and min(r["slack_us"] for r in native if r["delay_us"]<=3.)>0
            and min(r["slack_us"] for r in native)<0,"coupled copper guard")
    emit("ingress-copper",native)
    print("R812 distributed copper minimum to 6 V",
          min(r["slack_us"] for r in native if r["delay_us"]<=3.))
    emit("ingress",records)
    require(all(r["late_lower_us"]<=r["interpolated_us"]<=r["late_upper_us"] for r in records),
            "local voltage order")
    require(len(records)==12*2*4*2 and min(r["bracket_to6_spare_us"] for r in records)>0
            and min(r["prerelease_spare_mV"] for r in records)>0,"coupled inlet guard")
    print("Inlet to local 6 V bracket spare us",min(r["bracket_to6_spare_us"] for r in records))


def slow(emit):
    """Independent U804A warning against slow fall, plateau and fast loss."""
    traces=read("watch-slow")
    expected=read("watch-time")
    ripple=read("watch-ripple")
    pickup=read("watch-pickup")
    corners={(float(r["mid_pF"]),float(r["sense_pF"]),float(r["return_pF"]),r["sign"],r["direction"])
             for r in pickup}
    require(corners==set(product((.3,1.5),(16.,25.),(0.,1.5),
               ("".join(k) for k in product("+-",repeat=4)),("late","early")))
            and len(corners)==len(pickup) and
            all(int(r["group_count"])>=1008 and 0<float(r["bound_mV"])<=
                (40. if r["direction"]=="late" else 42.) for r in pickup),"PWM monitor corners")
    lag=max(.040,max(float(r["lag_mV"]) for r in ripple if float(r["VIN"])<=7.)*.001)
    require(.020<lag<.050 and len(traces)>=186 and len(expected)==10*len(traces),
            "slow decline and ripple coverage")
    out=[]
    seen=set()
    for row in expected:
        index=int(row["case"])
        r=traces[index]
        circuit=r["network"]
        prior=circuit=="prior"
        require(circuit==row["network"] and int(r["unresolved"])==0,"trajectory binding")
        delay=float(row["delay_us"])
        logic=float(row["logic_V"])
        trigger=float(row["late_warning_V"]) if prior else extended(logic)[1]
        target=trigger-.008-(.035 if prior else lag)
        slew=float(r["fall_V_us"])
        initial=float(r["initial_V"])
        start=max(0.,(initial-target)/slew)
        tok=(index,delay,logic)
        require(tok not in seen and delay in (1.3,2.2,2.45,3.,10.) and logic in (3.,3.11605),
                "duplicate timing")
        seen.add(tok)
        def head(events):
            return min((float(r[k+"_us"]),k) for k in events if float(r[k+"_us"])>=0.)
        power,risk=head(("PAST","XY","CORE","overcurrent","guardedXY"))
        early,source=head(("EN","sense"))
        period=1000./float(r["primary_kHz"])
        deadline=start+delay
        regular=min(power-period-.025,early-.050)-deadline
        old_margin=min(early,power)-.025-1./.44-deadline
        advisory=(target-6.)/slew-delay
        # NGspice and C++ fields are rounded in their original CSVs.
        for key,value in (("threshold_V",target),("trigger_us",start),("spare_us",regular),
                          ("guarded_raw_period_us",old_margin),("six_V_us",advisory)):
            require(abs(float(row[key])-value)<.00012,("unmatched warning",index,key))
        out.append(dict(source=index,circuit=circuit,origin_V=initial,plateau=r["plateau"],
                 trial=r["source"],fall_V_us=slew,logic_V=logic,warning_V=trigger,
                 latest_cross_V=target,latest_cross_us=start,inhibit_us=delay,
                 first_power= risk,first_power_us=power,first_enable=source,first_enable_us=early,
                 timing_spare_us=regular,full_period_spare_us=old_margin,
                 departure6V_spare_us=advisory,
                 fresh_command_spare_us=47./(20.*1.005)-delay))
    require({r["circuit"] for r in out}=={"candidate","stack","prior","interpolated"},"prior controls")
    fit=[r for r in out if r["circuit"]!="prior" and r["logic_V"]>=3.11605 and r["inhibit_us"]<=2.2]
    extra=[r for r in out if r["circuit"]!="prior" and r["logic_V"]>=3.11605 and r["inhibit_us"]==3.]
    keys=("timing_spare_us","full_period_spare_us","departure6V_spare_us","fresh_command_spare_us")
    for key in keys:
        require(min(r[key] for r in fit)>0,key)
    require(any(r["timing_spare_us"]<0 for r in out if r["circuit"]=="prior" and
                    r["logic_V"]>=3.11605 and r["inhibit_us"]==1.3) and
            min(r["fresh_command_spare_us"] for r in extra)<0,"required timing controls")
    for rows,label in ((fit,"actual maximum"),(extra,"3us control")):
        print("slow to abrupt",label,"spare us",*(min(r[k] for r in rows) for k in keys))
    emit("slow",out)
    # Separate, signed coverage at the independently stacked life endpoints.
    # Keep each actual loss trace, including prior controls, immutable.
    drift=[]
    for r in out:
        if r["circuit"]=="prior":
            continue
        for ka,kb,ohm in ((2000,2000,.15),(3500,3500,.25),(2000,4500,.30),(4500,4500,.30)):
            low=stack(r["logic_V"],max(ka,kb),ohm,top_age=ka,bottom_age=kb)[1]
            target=low-.008-lag
            slew=r["fall_V_us"]
            start=max(0.,(r["origin_V"]-target)/slew)
            shift=start-r["latest_cross_us"]
            drift.append(dict(source=r["source"],circuit=r["circuit"],R812_ppm=ka,R814_ppm=kb,
                 absolute_ohm=ohm,logic_V=r["logic_V"],fall_V_us=slew,inhibit_us=r["inhibit_us"],
                 threshold_V=target,trigger_us=start,shift_us=shift,
                 timing_spare_us=r["timing_spare_us"]-shift,
                 full_period_spare_us=r["full_period_spare_us"]-shift,
                 departure6V_spare_us=(target-6.)/slew-r["inhibit_us"]))
    selected=[r for r in drift if r["logic_V"]>=3.11605 and r["inhibit_us"]<=2.2
              and r["R812_ppm"]<=3500]
    require(min(min(r[k] for k in keys[:3]) for r in selected)>0,"drift timing")
    emit("slow-drift",drift)
    print("Stationary to abrupt stacked life",*(min(r[k] for r in selected) for k in keys[:3]))
