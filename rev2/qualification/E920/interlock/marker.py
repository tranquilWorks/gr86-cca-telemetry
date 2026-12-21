"""Link the latest fixed station marker to local PG pickup and latch delays.

This is a coherent-rail sensitivity. The independent, instantaneous, high-rail
and direct PG controls remain mandatory outside this calculation.
"""
import csv
from itertools import product
from check import BASE,require
from clear_spice import cases,solve
from life import stack

MARK=6.780109980


def scenarios():
    base=next(r for r in cases() if r["logic_V"]==3.46 and r["mode"]=="injection"
              and r["precision"] and r["R810"]==7500 and r["upper_fraction"]==.0125)
    for logic,rate,r811,(pg,mcu,cm,mid) in product(
            (3.11605,3.12,3.13,3.16,3.28,3.46),
            (.00025,.02,.10,.20225,.25),
            (4855.1,4698.,4586.625,4643.25),
            ((250,.01,25.,1.5),(250,40.,25.,1.5),(210,40.,25.,1.5),
             (185,35.,25.,1.5),(170,35.,25.,1.5),(170,35.,24.,1.35),
             (150,40.,24.,1.35))):
        yield dict(base,logic_V=logic,rate_V_us=rate,R811_ohm=r811,PG_pF=pg,
                   MCU_pF=mcu,extra_monitor_pF=cm-25.,mid_pF=mid)


def lag(ka,ohm,cmon,cmid):
    # First moment of the complete dividers' falling ramp response.
    # For a passive RC chain the impulse at the middle output is
    # nonnegative. Convolution with an indefinitely falling linear ramp
    # therefore bounds lag after a steady plateau (no initial overcharge).
    # Each shunt capacitor contributes H_i(0)*R_{output,i}/H_output(0).
    a=100000*(1-(350+ka)*1.e-6)-ohm
    b,c,d=10000*.99765-.05,10000*1.00235+.05,14.3*1.0125+.05
    denominator=a+b+c+d
    return .001*(cmid*a*(b+c+d)+cmon*(a+b)*(c+d)+1.5*(a+b)*d*d/(c+d))/denominator


def run(emit,full):
    events=list(scenarios())
    if full:
        rows=[]
        for k in range(0,len(events),6):
            rows.extend(solve([dict(r) for r in events[k:k+6]]))
        emit("fixed-spice",rows)
    with (BASE/"fixed-spice-HOLD.csv").open() as file:
        results=list(csv.DictReader(file))
    require(len(events)==len(results)==840 and all(
            (str(a)==r[k] if isinstance(a,(str,bool)) else float(a)==float(r[k]))
            for d,r in zip(events,results,strict=True) for k,a in d.items()),"fixed marker sweep")
    rows=[]
    for r in results:
        v,rate,w,pg,mcu,extra,mid=(float(r[k]) for k in ("logic_V","rate_V_us","R811_ohm",
                           "PG_pF","MCU_pF","extra_monitor_pF","mid_pF"))
        for ka,kb,ohm in ((2000,2000,.15),(2000,4500,.30),(3500,3500,.25),(4500,4500,.30)):
            local=stack(v,max(ka,kb),ohm,top_age=ka,bottom_age=kb)[1]
            # Positive credit requires a measured stable rail and continued
            # monotone falling input. Retain a no-credit column. For higher
            # drift add 1 ns to cover changes in the monitor first moment.
            skew=(local-MARK)/rate
            held=float(r["requested_us"])
            race=float(r["race_us"])
            guard=.001 if max(ka,kb)>2000 else 0.
            actual=lag(ka,ohm,25.+extra,mid)
            reference=lag(2000,.15,25.+extra,mid)
            require(abs(actual-reference)<=1000.*guard+1.e-9,"extra monitor lag")
            require(abs(1000*float(r["monitor_us"])-reference)<.2,"independent RC moment")
            rows.append(dict(R812_ppm=ka,R814_ppm=kb,logic_V=v,R811_hi_ohm=w,
                 PG_pF=pg,MCU_pF=mcu,MON_pF=25+extra,MID_pF=mid,slew_V_us=rate,
                 marker_V=MARK,local_OD_V=local,trip_lead_us=skew,
                 moment_ns=actual,original_moment_ns=reference,
                 delay_penalty_ns=1000*guard,local_hold_us=held,local_race_us=race,
                 held_fixed_spare_ns=1000*(1.3-held+skew-guard),
                 race_fixed_spare_ns=1000*(2.2-race+skew-guard),
                 held_nocredit_ns=1000*(1.3-held+min(0.,skew)-guard),
                 race_nocredit_ns=1000*(2.2-race+min(0.,skew)-guard),
                 incremental_veto_uA=3.46e6*(1/(4700*.967)-
                         1/({4855.1:4700*.967,4698.:4640*.9875,4586.625:4530*.9875,4643.25:4530*.975}[w]))))
    emit("fixed-marker",rows)
    for rr in (4855.1,4698.,4586.625,4643.25):
        for pg,mcu in ((250,.01),(185,35.),(170,35.)):
            chosen=[r for r in rows if r["R811_hi_ohm"]==rr and r["PG_pF"]==pg and
                   r["MCU_pF"]==mcu and r["MON_pF"]==25. and
                   r["R812_ppm"]==r["R814_ppm"]==2000]
            metrics=("held_fixed_spare_ns","race_fixed_spare_ns",
                     "held_nocredit_ns","race_nocredit_ns")
            summary=[min(r[k] for r in chosen) for k in metrics]
            print("Inhibit ns, fixed and no-credit",rr,pg,mcu,*summary)
            require(len(chosen)==30 and min(summary)>0,"coherent rail and full PG timing")
    require(any(r["held_fixed_spare_ns"]<0 and r["PG_pF"]==170 and
                r["R812_ppm"]==3500 and r["slew_V_us"]==.02 for r in rows),
            "delayed life-marker challenge")


if __name__=="__main__":
    import argparse
    from check import save
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    run(lambda name,rows:save(name,rows,args.write),True)
