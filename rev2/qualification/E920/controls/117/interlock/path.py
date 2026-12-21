"""Use actual switched study rows. Keep F1/IGN timestamps distinct from local slew."""
import csv
from itertools import product
from check import BASE,require
from levels import dividers
from life import extended

BUCK=BASE.parent/"buck"


def read(name):
    with (BUCK/(name+"-HOLD.csv")).open() as f:
        return list(csv.DictReader(f))


def run(emit):
    data=[]
    curves=read("collapse")
    require(len(curves)==128,"loss ramp coverage")
    for v,network in product((3.,3.11605,3.46),(dividers,extended)):
        threshold=network(v)[1]
        for delay in (1.3,2.2,2.45,3.,10.,20.):
            for rate in (.02,.10,.20225,.25):
                candidates=[]
                for row in curves:
                    if abs(float(row["fall_V_us"])-rate)>1e-7:
                        continue
                    first,reason=min((float(row[key+"_us"]),key) for key in ("PAST","XY","CORE","overcurrent","guardedXY")
                                     if float(row[key+"_us"])>0)
                    t=(float(row["initial"])-threshold)/rate
                    # Subtract one entire 440 kHz cycle for phase granularity in addition
                    # to the switched integration step and the circuit delay allowance.
                    slack=first-t-delay-.025-1/.44
                    candidates.append(dict(profile=network.__name__,logic_V=v,fall_V_us=rate,delay_us=delay,cases=32,
                        warning_V=threshold,source=row["source"],initial_V=row["initial"],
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
    for r in read("ingress-edges"):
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
        for extra,delay in product((0.,.008,.016),(1.3,2.2,3.)):
            w=extended(3.11605)[1]-extra
            _,mid,hi=bracket(w)
            six=bracket(6.)[0]
            lag.append(dict(ramp=r["group"],index=r["row"],origin=r["trigger"],
                 sense_extra_mV=extra*1000,warning_V=w,delay_us=delay,late_hi_us=hi,
                 last_edge_us=hi+delay,bracket_spare_us=six-hi-delay,
                 interpolated_spare_us=six-mid-delay))
    emit("ingress-lag",lag)
    require(len(lag)==108 and min(r["bracket_spare_us"] for r in lag
                if r["sense_extra_mV"]<=8.)>0,"8 mV bracket")
    native=[]
    for i,r in enumerate(read("vin-route")):
        for delay in (1.3,2.2,3.,10.):
            slack=float(r["first_6V_us"])-float(r["R812_latest_us"])-delay
            low=float(r["first_6V_us"])-float(r["R812_low_latest_us"])-delay
            require(abs(slack+delay-3.-float(r["warning_spare_us"]))<.00001 and
                    abs(low+delay-3.-float(r["low_logic_spare_us"]))<.00001,"VIN route clock")
            native.append(dict(index=i,source_V=r["source_V"],bank=r["bank"],key_off=r["key_off"],
                     copper=r["copper"],tau_ns=r["load_tau_ns"],dt_us=r["dt_us"],
                     lag_mV=float(r["R812_lag_mV"]),delay_us=delay,slack_us=slack,
                     reduced_logic_spare_us=low))
    require(len(native)>=192 and min(r["slack_us"] for r in native if r["delay_us"]<=3.)>0
            and min(r["reduced_logic_spare_us"] for r in native if r["delay_us"]==3.)<0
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
