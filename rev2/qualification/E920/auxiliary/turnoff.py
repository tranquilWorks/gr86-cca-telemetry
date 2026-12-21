"""E9.20 charger shutoff and reverse budget. Positive R413 current charges C407.

The differential bound accounts for step changes in receiver and LDO draw.
NGspice tests the topology at constant and switched loads independently.
"""
from itertools import product
from math import exp
from storage import LOW,HIGH,PIN_R,lower,integration
from report import require
from limits import BLEED_MAX_A

R414=(.967e6,1.033e6)
ERR_UA=1.
OTHER_UA=4.   # Shared by U405, surface leakage and instrumentation, never per rail.
FORWARD_UA=.25
FLOOR=2.05
CEILING=3.83
CHARGE=298.
HOLD=1800.025


def bound(bleed=R414[1], parasitic=OTHER_UA, source=FORWARD_UA,
          delay=.010, cap=7.332, out_esr=.20, cell_esr=.80, unc=ERR_UA):
    """Comparison on J=(Vc409_internal - Vc407_internal)/(R413+ESRs).

    J is continuous even under steps of either external load. I413-J
    lies between -(ESR409 * Dmax)/171 and (ESR407 * Iext_max)/171.
    D=I405+Vout/R414 is the upper drain. The minimum D uses 2 mV of
    allowed drop through R413 at 10 uA plus a possible forward source.
    See README for the initial voltage and bounded trajectory conditions.
    """
    r=189.+out_esr+cell_esr
    upper_cap=cap*1e-6
    tau=r*upper_cap
    spent=.025-delay
    a=exp(-max(0.,spent)/tau)
    d_hi=CEILING/bleed*1e6+parasitic
    d_lo=(FLOOR-.002)/bleed*1e6-source
    # Sum bounded other drains ONCE. Using them on opposite nodes for
    # the step perturbation only makes the uncertainty interval larger.
    kick_pos=cell_esr*(45.+parasitic)/171.
    kick_neg=out_esr*d_hi/171.
    # Include all 205 uA as lower draw while deriving an upper bound.
    j_hi=-d_lo+max(0.,205.+d_lo)*upper_cap/LOW+kick_neg
    j_lo=-d_hi-kick_pos
    high=(CEILING-FLOOR)/171.*1e6*a+j_hi*(1.-a)+kick_pos
    # Lower envelope accommodates the entire store-to-discharged-output
    # initial difference. No powered leakage credit or compensating drain.
    low=-CEILING/171.*1e6*a+j_lo*(1.-a)-kick_neg
    discharge=10.+low-unc
    signed=-high-unc
    steady=10.-unc-d_hi
    return dict(R414_ohm=bleed,off_delay_ms=delay*1e3,C409_max_uF=cap,
        C409_ESR_ohm=out_esr,C407_ESR_ohm=cell_esr,other_total_uA=parasitic,
        uncertain_uA=unc,U405_residual_source_uA=source,max_tau_ms=tau*1e3,
        min_effective_sink_uA=d_lo,max_combined_drain_uA=d_hi,
        positive_step_uA=kick_pos,negative_step_uA=kick_neg,
        upper_25ms_uA=high,lower_25ms_uA=low,
        signed_margin_uA=signed,drain_margin_uA=discharge,
        steady_budget_uA=steady,
        pass_envelope=spent>0 and min(discharge,signed,steady)>0.)


def deck():
    # Independent two-cap/ESR equivalent circuit. Current read at 25 ms
    # has 15 ms to decay after an imposed 10 ms turnoff delay. Vctl is
    # a normalized command, 1 during regulation and 0 during isolation.
    lines=["E920 R414, delayed disable and R413 current sign",
        ".options method=gear reltol=1e-7 abstol=1e-13 vntol=1e-10",
        "Vctl ctl 0 PWL(0 1 9.99999m 1 10m 0)"]
    rows=[]
    names=[]
    for c,init,r,b,leak,load in product((1.5,7.332),(2.05,3.78),(171.,189.),
                R414,(-.25,4.),(0.,45.)):
        j=len(rows)
        # A 0.1 ohm output impedance while enabled covers the endpoint
        # at turnoff. The analytic bound separately uses an ideal 3.83 V.
        levels=(0. if load else 45.)
        lines.extend([
          f"Bcharge{j} 0 o{j} I=v(ctl)*(3.83-v(o{j}))/.1",
          f"Rbleed{j} o{j} 0 {b}",
          f"Ioff{j} o{j} 0 {leak}u",
          f"Resr{j} o{j} c{j} .20",
          f"C409x{j} c{j} 0 {c}u IC=3.83",
          f"R413x{j} o{j} s{j} {r}",
          f"Rstore{j} s{j} x{j} .8",
          f"Cstore{j} x{j} 0 {LOW} IC={init}",
          f"Iself{j} x{j} 0 150u",
          f"R412x{j} s{j} p{j} {PIN_R}",
          f"C406x{j} p{j} 0 156n IC={init}",
          f"Ipin{j} p{j} 0 PWL(0 {load}u 24.9999m {load}u 25m {levels}u 39.999m {levels}u 40m {load}u)",
          f"Bmeas{j} m{j} 0 V=1e6*v(o{j},s{j})/{r}",
          f".meas tran hi{j} MAX v(m{j}) FROM=25m TO=60m",
          f".meas tran lo{j} MIN v(m{j}) FROM=25m TO=60m",
          f".meas tran edge{j} FIND v(m{j}) AT=25m"])
        rows.append(dict(C409_uF=c,initial_store_V=init,R413_ohm=r,R414_ohm=b,
                 disabled_sink_uA=leak,before_uA=load,after_uA=levels))
        names.extend(k+str(j) for k in ("lo","hi","edge"))
    return "\n".join(lines+[".tran 2u 60.01m 0 2u uic",".end",""]),names,rows


def verify(emit,spice,write):
    trials=[]
    for b,leak,forward,delay,c in product((*R414,1.5e6,1e15),
               (0.,OTHER_UA,5.,10.),(.0,FORWARD_UA,1.),(.0,.010,.012),(1.5,7.332)):
        x=bound(b,leak,forward,delay,c)
        x["inside"]=(b in R414 and leak<=OTHER_UA and forward<=FORWARD_UA and delay<=.010)
        trials.append(x)
    emit("r414-interval",trials)
    valid=[r for r in trials if r["inside"]]
    require(all(r["pass_envelope"] for r in valid) and
            not bound(bleed=1e15)["pass_envelope"] and
            not bound(delay=.012)["pass_envelope"] and
            not bound(parasitic=10.)["pass_envelope"],"R413 isolation")
    require(CEILING/min(R414)<BLEED_MAX_A,"bleed charge allocation")
    print("R413 sign / reverse / steady spares uA",*(
          min(r[k] for r in valid) for k in ("signed_margin_uA","drain_margin_uA","steady_budget_uA")))
    # Extend the full-drain model to 1800.025 s from the GPS loss edge.
    # R414 and all disabled parasitics are inside the preexisting 10 uA.
    bank=[lower(v,r,c,e,leak,paras,seconds=CHARGE,t_off=HOLD,rtc=rtc) for
          v,r,c,e,leak,paras,rtc in product((3.42,3.78),(171.,189.),
            (LOW,.423,.47,.611,HIGH),(0.,.30,.60,.80),(0.,13.,57.,123.,150.),
            (0.,10.),(18e-6,45e-6))]
    require(len(bank)==1600 and all(r["isolated_budget_ok"] for r in bank) and
            min(r["reserve_mV"] for r in bank)>52.5,"complete retention")
    # These rows are auditable worst conditions per store value and polarity.
    reduced=[min((d for d in bank if d["C_F"]==c and d["feed_V"]==v
                   and d["receiver_uA"]==rtc),key=lambda d:d["reserve_mV"])
             for c,v,rtc in product((LOW,.423,.47,.611,HIGH),(3.42,3.78),(18.,45.))]
    emit("r414-retention",reduced)
    print("Retention 1800.025 s",len(bank),"cases, worst mV",min(d["reserve_mV"] for d in bank))
    circuit,names,rows=deck()
    values=integration("bleed",circuit,names,spice,write)
    if values:
        for i,d in enumerate(rows):
            d.update(high_uA=values["hi"+str(i)],low_uA=values["lo"+str(i)],
                  at_25ms_uA=values["edge"+str(i)])
            b=bound(bleed=d["R414_ohm"])
            require(b["upper_25ms_uA"]>=d["high_uA"] and
                    b["lower_25ms_uA"]<=d["low_uA"],"SPICE leakage outside bound")
        emit("r414-spice",rows)
        print("R414 SPICE",len(rows),"upper/lower uA",
            max(r["high_uA"] for r in rows),min(r["low_uA"] for r in rows))
