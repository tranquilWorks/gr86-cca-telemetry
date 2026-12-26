"""Test isolated clock bias, interrupted card traffic and retained-rail timing."""
from itertools import product
from math import exp, log
from check import require
from veto import RMIN


def clock(emit):
    off=[]
    for rpd,rail,cap,source in product((1.e12,103300.,22882.5,22317.5),(0.,.3,2.7,3.,3.46),
                                      (5.,15.,25.,40.),(0.,2.5,10.,12.5,21.,40.)):
        final=source*1e-6*rpd
        tau=rpd*cap*1e-6
        allowed=min(.3,.25*rail) if rail>=2.7 else .3
        def delay(v):
            return tau*log((3.46-final)/(v-final)) if final<v else ""
        off.append(dict(ohm=rpd,rail_V=rail,cap_pF=cap,total_source_uA=source,
                        linear_equilibrium_before_clamps_V=final,series_RC_us=tau,
                        spare_to_300mV_mV=(.30-final)*1e3,
                        static_low_mV=1e3*(.25*rail-final) if rail>=2.7 else "",
                        limit_uA=1e6*allowed/rpd,us_to_300mV=delay(.3),
                        us_to_VIL=delay(.25*rail) if rail>=2.7 else "",
                        final_within_limits=final<=allowed))
    emit("clock-off",off)
    chosen=[r for r in off if r["ohm"]==22882.5 and r["total_source_uA"]<=12.5]
    require(all(r["final_within_limits"] for r in chosen) and
            any(not r["final_within_limits"] for r in off if r["ohm"]==103300.
                and r["total_source_uA"]<=12.5),"floating clock control")
    print("R818 minimum 300mV spare mV",min(r["spare_to_300mV_mV"] for r in chosen),
          "release from high within us",max(r["us_to_300mV"] for r in chosen))

    # Clock transitions can couple through an open analog switch. A positive
    # and negative displacement step alternates with every half-period. Apply
    # a one-time control edge charge injection on the worst rising edge.
    rows=[]
    for freq,cross,load,charge,leak in product((.32,10.,20.),(.01,.1,.3,1.,4.),(5.,10.,25.,40.),
                                                (0.,2.,10.),(2.5,12.5)):
        r=22882.5
        base=r*leak*1e-6
        period=1000./freq
        step=cross*3.46/(cross+load)
        kick=charge/(cross+load)
        tau=(cross+load)*r*.001
        a=exp(-.5*period/tau)
        # Recurrence x=(x*a-step)*a+step has fixed point step/(1+a).
        crest=step/(1+a)
        peak=base+step+kick
        rows.append(dict(f_MHz=freq,assumed_cross_pF=cross,receiving_pF=load,
              kick_pC=charge,source_uA=leak,static_V=base,first_peak_V=peak,
              worst_negative_V=base-step-kick,steady_peak_V=base+crest,steady_min_V=base-crest,
              below_VIL_at2p7_mV=1e3*(.675-peak),off_rail_spare_mV=1e3*(.3-peak),
              required_cross_below_VIL_pF=((.675-base)*load-charge)/(3.46-.675+base)))
    emit("clock-kick",rows)
    require(any(r["below_VIL_at2p7_mV"]<0 for r in rows) and
            any(r["below_VIL_at2p7_mV"]>0 and r["off_rail_spare_mV"]<0 for r in rows),
            "clock feedthrough sensitivity")

    # Charge dynamic costs to the enabled state, not to R811 when the
    # socket is still held isolated. The DC table contains both pull loads.
    from clock_route import CREDIT
    loads=[]
    for freq,cap,duty,edges,rf in product((.32,10.,20.,.3216,10.05,20.10),(3.3,6.,8.,10.),(.45,.5,.55,1.),
                                           (0.,1.,2.),(.9875,1.0125)):
        static=3.46e6/(22600*rf)
        wire=CREDIT if edges>=1. else 0.
        gross=3.46*freq*(cap*edges+(1.5 if edges>=1. else 0.))
        switch=gross-3.46*freq*wire
        # Clock rising edges each cycle. Additional data and CMD toggling
        # at one rising edge every other cycle each gives two in aggregate.
        total=static*duty+switch
        # Recover the active-state headroom separately. The B veto releases
        # before enabled clocking. A falling PG may briefly overlap both.
        other=(3.46e6/(22600*.9875)+3.46e6/(7680*.9875)+
               3.46e6/(33200*.996875+20000*.99765-.25)+1010.+179.+9.05+3.25+3.46e6*(1/45000+1/173700))
        veto=3.46e6/RMIN
        loads.append(dict(f_MHz=freq,cap_each_pF=cap,duty=duty,
                         aggregate_rises_per_cycle=edges,pull_factor=rf,
                         R818_high_uA=static,R818_mean_uA=static*duty,
                         prior_copper_uA=gross,added_switching_uA=switch,total_added_uA=total,
                         CLK_high_loss_mV=(47*1.033+16.)*static*.001,
                         logic_fixed_excluding_clock_uA=other,
                         active_spare_uA=3000-total-other,
                         R814_ramp_spare_uA=3000-total-other-3.46e6*(
                             1/(33200*.996875+10000*.99765-.20)-1/(43200*.997275+10000*.99765-.1)),
                         veto_overlap_spare_uA=3000-total-other-veto))
    emit("clock-cost",loads)
    selected=[d for d in loads if d["duty"]<=.55 and d["cap_each_pF"]<=6.]
    require(min(d["active_spare_uA"] for d in selected)>0 and
            min(d["R814_ramp_spare_uA"] for d in selected)>0
            and min(d["active_spare_uA"] for d in loads)<0
            and min(d["veto_overlap_spare_uA"] for d in selected)<0,"traffic load sensitivity")
    print("Enabled switching logic spare uA",min(d["active_spare_uA"] for d in selected))


def partial(emit):
    # Use actual U202 lowest threshold, allow 5% further fall before detection.
    # Charge to the shunt at all times, even before its gate first becomes valid.
    data=[]
    for bank,current,r,release in product((25.,50.,78.,91.,162.579179,162.735179,190.565007,197.055007,197.979179,198.135179,207.682,232.456,207.994,232.768,208.15,232.924,208.306,233.080,208.462,233.236,208.618,233.392),
                        (.25,.6616,.6626,.718,1.,1.5),(1.936,2.068,2.162,3.41,4.416,5.962,6.,6.271),(0.,1.,5.,25.,100.)):
        rst=3.07*.985*.95
        bleed=22600*1.0125
        req_final=8e-6*bleed
        gpio_us=bleed*25*1e-6*log((3.46-req_final)/(.45-req_final))
        def at(v):
            return r*bank*log((rst+r*current)/(v+r*current))
        cmd=50.+release+gpio_us+.08
        active=bank>=91. and current<=.718 and release<=5. and r in (2.162,3.41)
        former=bank>=78. and current<=.6616 and release<=5. and r>=4.416
        data.append(dict(fitted=active,prior=former,bank_uF=bank,load_A=current,shunt_ohm=r,detect_V=rst,
                detect_max_us=50.,ESP_release_us=release,GPIO_to_VIL_us=gpio_us,
                selector4_open_us=cmd,comparator_valid_until_us=at(1.65),
                reset_detector_valid_until_us=at(1.7),spare_to_1p65_us=at(1.65)-cmd,
                spare_to_1p7_us=at(1.7)-cmd,release_assumption_unverified=True))
    emit("partial",data)
    require(any(r["spare_to_1p65_us"]<0 for r in data)
            and all(r["spare_to_1p65_us"]>0 for r in data if r["prior"] or r["fitted"])
            and all(r["spare_to_1p7_us"]>0 for r in data if r["fitted"])
            and any(r["spare_to_1p65_us"]<0 for r in data if r["bank_uF"]==78 and r["ESP_release_us"]==5.
                 and r["shunt_ohm"]==1.936 and r["load_A"]==.6616),"partial power controls")

    fault=[]
    for logic,card,q,request,supplied in product((0.,.3,.8,1.2,1.6,1.65,2.5,3.),
              (0.,.3,1.5,2.7,3.46),(0,1),(0,1),(0,1)):
        vmux=(max(logic,card)-.9 if supplied else logic)
        vmux=max(vmux,0.)
        armed=logic*q
        cmd=logic*request
        # Active-above-H, uncertain between L and H. Treat every uncertain
        # selector as conducting for this fault test. A powered-off device
        # may take longer than the SEL path to reach high impedance.
        could_switch=cmd>.45 and armed>.35
        could_connect=cmd>.45 and armed>.45
        injection=max(0.,card-logic-.30)/(50+4.5)
        reverse=max(0.,logic-card-.30)/(50+4.5)
        fault.append(dict(logic_V=logic,socket_V=card,request=request,Q=q,steered=supplied,
            mux_V=vmux,modeled_logic_valid=logic>=1.65,
            selector4_low=cmd<=.45,ON_may_rise=could_switch,signals_may_connect=could_connect,
            nominal_active=vmux>=1.5,
            SD_into_host_if_fault_mA=1000*injection if could_connect else 0.,
            host_into_SD_if_fault_mA=1000*reverse if could_connect else 0.,
            needs_partial_test=0<logic<1.65 or 0<vmux<1.5))
    emit("illegal-states",fault)
    require(any(r["signals_may_connect"] and r["needs_partial_test"] and
                r["SD_into_host_if_fault_mA"]>25. for r in fault),"indeterminate drive")
