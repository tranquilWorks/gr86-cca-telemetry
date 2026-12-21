"""Stored-energy comparison and direct output fault controls, including unsupported cases."""
from itertools import product
from math import log1p
from check import require
from life import extended,legacy182


def capacitive(c,high,low,power,short):
    """µs, µF, V, W, Ω. C*dV/dt = -P/V - V/R. Infinite R is an open inlet."""
    delta=(high-low)*(high+low)
    return .5*c*(short*log1p(delta/(power*short+low**2)) if short else delta/power)


def run(emit):
    rows=[]
    for v,c,power,short,low in product((3.,3.11605,3.16,3.46),(1.,3.9025,7.805,22.3,34.788),
            (6.02875,6.031,8.),(None,100.,10.,1.,.1,.01),(6.,5.88,5.5)):
        high=extended(v)[1]
        t=capacitive(c,high,low,power,short)
        rows.append(dict(logic_V=v,late_trigger_V=high,exit_V=low,input_C_uF=c,P_W=power,
            inlet_fault_ohm=short or "open",start_load_A=power/high+(high/short if short else 0.),
            energy_uJ=.5*c*(high**2-low**2),available_us=t,
            ordinary_spare_us=t-1.3,release_spare_us=t-2.2,stress_spare_us=t-3.,
            required_C_at_3us_uF=3.*c/t))
    emit("fault-inlet",rows)
    valid=[r for r in rows if r["logic_V"]>=3.11605 and r["input_C_uF"]>=7.805
           and r["P_W"]<=6.031 and r["inlet_fault_ohm"]=="open"]
    require(min(r["stress_spare_us"] for r in valid)>0 and
            any(r["ordinary_spare_us"]<0 for r in rows if r["inlet_fault_ohm"]==.1),
            "passive stored-energy screen")
    print("Open inlet constant demand spare to 6 V at 3 us",min(r["stress_spare_us"] for r in valid))

    # Add actual hot-copper warning displacement separately. The prior
    # 5 mV per comparator allocation contained local rail pickup errors.
    # This additional series loss is a second independent challenge.
    delay=[]
    for trip,lag,c,load in product((extended,legacy182),(0.,.0015,.004,.008,.016,.030,.03802), (3.9025,7.805,22.3),(6.02875,6.031,8.)):
        high=trip(3.11605)[1]-lag
        t=capacitive(c,high,6.,load,None)
        delay.append(dict(trip=trip.__name__,inlet_lag_mV=lag*1000,warning_V=high,input_uF=c,power_W=load,
                          t_to6_us=t,race_spare_us=t-2.2,stress_spare_us=t-3.))
    emit("inlet-energy-lag",delay)
    require(min(r["stress_spare_us"] for r in delay if r["input_uF"]>=7.805
            and r["power_W"]<=6.031 and (r["inlet_lag_mV"]<=8. or r["trip"]=="extended"))>0
            and min(r["stress_spare_us"] for r in delay if r["input_uF"]==7.805
            and r["power_W"]<=6.031)<0,"inlet loss displacement")

    bus=[]
    # At fixed healthy VIN, a falling logic reference moves U804A's
    # threshold in the wrong direction. Existing PG is the remaining
    # indication of a shorted or overloaded converter output.
    for rail,start,threshold,exit_v,debounce,c,load in (
          ("5V-source",4.96,4.96*.86,4.9005,220.,28.,.93),
          ("5V-source-high",5.04,5.04*.93,4.9005,80.,28.,.93),
          ("3V3-source",3.297198,3.297198*.91,3.25,30.,40.,.6616),
          ("3V3-source-high",3.412430,3.412430*.95,3.25,10.,40.,.6616),
          ("B-3V3-source",3.301644,3.301644*.91,3.25,0.,53.,.6616),
          ("B-source-delayed",3.301644,3.301644*.91,3.25,30.,53.,.6616),
          ("logic-reset",3.16,3.07*.985,3.11605,50.,38.,.6616),
          ("socket-original",3.11605-.0432,card_fall(3.11605),3.,.5,8.,.1836),
          ("socket-47",3.11605-.047,card_fall(3.11605),3.,.5,8.,.1836),
          ("socket",3.11605-.050,card_fall(3.11605),3.,.5,8.,.1836),
          ("socket-high-original",3.46-.0432,card_fall(3.46),3.,.5,8.,.1836),
          ("socket-high-47",3.46-.047,card_fall(3.46),3.,.5,8.,.1836),
          ("socket-high",3.46-.050,card_fall(3.46),3.,.5,8.,.1836),
          ("socket-absolute-original",3.11605-.0432,card_fall(3.11605),2.7,.5,8.,.1836),
          ("socket-absolute-47",3.11605-.047,card_fall(3.11605),2.7,.5,8.,.1836),
          ("socket-absolute",3.11605-.050,card_fall(3.11605),2.7,.5,8.,.1836)):
        for resist in (None,100.,10.,1.,.1,.01):
            # Optimistic first estimate with zero positive feed after the
            # collapse begins. An active short can invalidate functions earlier.
            def dt(v):
                return c*resist*log1p((start-v)/(v+load*resist)) if resist else c*(start-v)/load
            travel=dt(exit_v)
            sense=dt(threshold)
            delay=.22+.08 if rail.startswith("socket") else 2.2
            bus.append(dict(rail=rail,start_V=start,trigger_V=threshold,limit_V=exit_v,
                    overload_ohm=resist or "open",cap_uF=c,load_A=load,limit_us=travel,
                    threshold_us=sense,detect_us=debounce,assumed_extra_us=delay,
                    margin_us=travel-sense-debounce-delay,
                    early_inlet_warning_available=False,card_busy_credit=False))
    emit("fault-output",bus)
    require(all(r["margin_us"]<0 for r in bus if not r["rail"].startswith("socket"))
            and any(r["margin_us"]<0 for r in bus if r["rail"]=="socket-high")
            and any(r["margin_us"]>0 for r in bus if r["rail"]=="socket-high"),"output fault controls")


def card_fall(v):
    # Lowest falling trip for B with 5 mV allowance and 10 mV overdrive.
    # Debounce-free B is still downstream of the path being monitored.
    top=33200*1.003125+10000*1.00235+.2
    bot=40200*(1-.009825)-.14
    ratio=1+top/(10000*(1-.00235)-.05)
    b=1+bot/(10000*(1+.00235)+.05)
    return (v/ratio-.015)*b
