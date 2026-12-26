"""Independent divider, timing-input, loading and partial-supply corners."""
from itertools import product
from math import exp,log
from check import require
from veto import R,RMIN,RMAX

VOLTAGES=(3.,3.11605,3.16,3.28,3.46)


def dividers(v,age=.006,offset=.005,prec=.001,network="fitted"):
    """Return minimum, maximum, and overdrive thresholds in volts."""
    oldlo=.00225+age
    oldhi=.004125+age
    tight=.00035+prec
    mid=.000725+prec
    # 50 milliohm absolute allowance at contact and measurement plane.
    def legs(a,t,b,u):
        return (1+(a*(1-t)-.05)/(b*(1+u)+.05),1+(a*(1+t)+.05)/(b*(1-u)-.05))
    if network=="fitted":
        def two(k):
            # Top two series parts independent. Charge 50 mOhm per leg,
            # plus 50 mOhm per 1000 ppm stress at R812 and R814.
            absolute=.10+.05*prec/.001
            fixed=.000350 if k==100000 else .001125
            return tuple(1+(k*(1+i*(fixed+prec))+10000*(1+i*tight)+i*absolute)/
                              (10000*(1-i*tight)-i*.05+
                               (14.3*(1-i*.0125)-i*.05 if k==100000 else 0.))
                         for i in (-1,1))
        a,ref=two(100000),two(33200)
        # R816 is the same KOA grade as R814. Keep the historical
        # 6000 ppm sweep and the explicit 2000 ppm service subset.
        absolute=.05+.05*age/.001
        b=legs(40700,.001125+age+(absolute-.05)/40700,10000,tight)
    elif network=="legacy100":
        a=legs(100000,mid,9090,mid)
        ref=legs(43200,mid,10000,tight)
        b=legs(36500,oldhi,9090,mid)
    elif network in ("legacy182","RT180"):
        a=legs(182000,oldhi,10000,tight) if network=="legacy182" else legs(180000,oldlo,10000,tight)
        ref=legs(36500,oldhi,4700,tight)
        b=legs(36500,oldhi,4990,mid)
    else:
        a=legs(100000,oldhi,6340 if network=="trial" else 4990,oldlo if network=="trial" else mid)
        ref=legs(180000,oldlo,27400,oldhi)
        b=legs(169000,oldhi,27400,oldhi)
    low=v/ref[1]-offset
    high=v/ref[0]+offset
    return low*a[0],(low-.010)*a[0],high*a[1],low*b[0],high*b[1],5.5*a[0]


def thresholds(emit):
    table=[]
    # All divider sensitivities are monotone in each leg. Evaluate both
    # opposing sign combinations, keeping A and B's shared reference.
    for (age,prec),offset,network,v in product(((0.,0.),(.002,.001),(.002,.002),(.004,.001),(.005,.001),
                        (.006,.001),(.006,.0015),(.006,.002),(.006,.0025),(.010,.001),(.015,.0015),(.030,.005)),(.002,.005,.010),
                        ("trial","4k99","RT180","legacy182","legacy100","fitted"),VOLTAGES):
        low,delayed,high,early,late,abs_input=dividers(v,age,offset,prec,network)
        table.append(dict(network=network,age_ppm=age*1e6,RNCF_ppm=prec*1e6,opposed_mV=offset*1e3,
            logic_V=v,warning_low_V=low,warning_10mV_OD_V=delayed,warning_high_V=high,
            service8_spare_mV=1000*(8-high),card_low_V=early,card_high_V=late,
            card_to_logic_max_mV=1000*(v-early),clamp300_spare_mV=1000*(.300-v+early),
            maximum_series_mOhm=1000*(v-late)/.1836,
            card206m5_spare_mV=1000*(v-late-.2065*.1836),equivalent_5V5_limit_V=abs_input))
    emit("trips",table)
    fitted=[r for r in table if (r["age_ppm"],r["RNCF_ppm"],r["opposed_mV"],r["network"])==
            (6000,1000,5,"fitted")]
    previous=[r for r in table if (r["age_ppm"],r["RNCF_ppm"],r["opposed_mV"],r["network"])==
              (6000,1000,5,"RT180")]
    require(min(r["service8_spare_mV"] for r in previous)>250. and
            min(r["warning_10mV_OD_V"] for r in previous)>6.095,
            "previous 180k control")
    require(len(fitted)==5 and min(r["service8_spare_mV"] for r in fitted)>90.
            and fitted[1]["warning_10mV_OD_V"]>6.76
            and min(r["card206m5_spare_mV"] for r in fitted)>15.
            and min(r["clamp300_spare_mV"] for r in fitted)>13.,"fitted sense margins")
    require(any(r["service8_spare_mV"]<0 for r in table if r["network"]=="4k99")
            and any(r["clamp300_spare_mV"]<0 for r in table if r["network"]=="trial"
                    and r["age_ppm"]==4000 and r["opposed_mV"]==5)
            and any(r["card206m5_spare_mV"]<0 for r in table if r["network"]=="fitted"),
            "divider challenges")
    full=[r for r in table if r["age_ppm"]==6000 and r["RNCF_ppm"]==2000 and
                   r["opposed_mV"]==5 and r["network"]=="fitted"]
    require(len(full)==5 and full[1]["warning_10mV_OD_V"]>6.76 and
            max(r["warning_high_V"] for r in full)<7.94 and
            min(r["equivalent_5V5_limit_V"] for r in full)>65.,
            "slow collapse and 8V service")
    require(any(r["logic_V"]==3.11605 and r["network"]=="legacy182" and
              r["warning_10mV_OD_V"]<6.4 for r in table),"lost slow collapse witness")
    print("Input warning V including 10mV OD at 3.11605",fitted[1]["warning_10mV_OD_V"],
          "highest static trip V",fitted[-1]["warning_high_V"])

    # The PG pin drives U805 and the ESP32 via R510. A floating GPIO42 is
    # evaluated both with and without a possible weak pull-up during reset.
    data=[]
    for v,leak,ru in product(VOLTAGES,(16.55,16.85,18.85,40.,100.),(1.e12,100000.,45000.,20000.)):
        rup=4700*1.033
        rdn=22600*.9875
        pg=(v/rup-leak*1e-6)/(1/rup+1/rdn+1/173700)
        reset=(v/ru+8e-6)/(1/ru+1/(22600*1.0125))
        # Two TMUX inputs at 2 uA each, one TS3 at 1 uA, the AUP at
        # 0.75 uA and comparator at 1 uA. Round 6.75 uA up to 7 uA.
        bus_leak=7.e-6
        on=(bus_leak+2.01e-6)*7680*1.0125
        bus=on+bus_leak*RMAX
        high=2.-4.5*(v/(7680*.9875)+v/RMIN+10e-6)
        data.append(dict(logic_V=v,PG_leak_uA=leak,GPIO42_pullup_ohm=ru,
            PG_high_V=pg,PG_MCU_spare_mV=1e3*(pg-.75*v-1033*leak*1e-6),
            PG_Schmitt_spare_mV=1e3*(pg-.7*v),PG_low_V=.175,PG_sink_mA=v*(1/4.5449+1/45.+1/173.7)+leak/1e3,
            reset_GPIO42_V=reset,selector4_low_mV=1e3*(.45-reset),clock_buffer_low_mV=1e3*(.8-reset),
            request_low_mV=1e3*(.45-.1*v),request_high_mV=1e3*(.8*v-.7*v),
            ON_off_spare_mV=1e3*(.35-on),SEL_off_spare_mV=1e3*(.45-bus),
            ON_high_spare_mV=1e3*(high-1.),SEL_high_spare_mV=1e3*(high-RMAX*bus_leak-1.2),
            veto_spare_mV=1e3*(.45-.175),veto_sink_mA=v*1000./RMIN+.006))
    emit("logic",data)
    require(all(min(a["PG_MCU_spare_mV"],a["PG_Schmitt_spare_mV"],a["selector4_low_mV"],
                    a["ON_off_spare_mV"],a["SEL_off_spare_mV"],a["SEL_high_spare_mV"])>0
                for a in data if a["GPIO42_pullup_ohm"]>=1e12 and a["PG_leak_uA"]==18.85)
            and any(a["selector4_low_mV"]<0 for a in data)
            and any(a["PG_MCU_spare_mV"]<0 for a in data),"logic and leakage")
    edge=[]
    for name,r,driver in (("unbuffered-PG",4000,0),("unbuffered-reset",22600*1.0125,0),
                          ("buffer",100,5),("buffer-high-Z",300,10)):
        for c in (5,15,25,50):
            rise=(driver+r*c*1e-3*log((3-.8)/(3-2)))/1.2
            fall=(driver+r*c*1e-3*log(2/.8))/1.2
            edge.append(dict(case=name,ohm=r,pF=c,driver_ns=driver,rise_ns_V=rise,fall_ns_V=fall,
                             spare_ns_V=10-max(rise,fall),max_local_ns_V=10-r*c*1e-3/.8))
    emit("edge",edge)
    require(all(a["spare_ns_V"]>0 for a in edge if a["case"]=="buffer")
            and any(a["spare_ns_V"]<0 for a in edge if a["case"]=="unbuffered-PG"),"edge limits")


def power(emit):
    data=[]
    for v,r808,r810,r811,icc in product(VOLTAGES,(4700,10000,14700,22000,22600),(6800,7500,7680,10000),(2200,4530,4640,4700),(0.,500.,750.)):
        # Both outputs fully asserted while B vetoes. This load outranks steady run.
        req=v/(r808*(.965 if r808==14700 else .9875 if r808==22600 else .967))*1e6
        pull=v/(r810*(.9875 if r810 in (7500,7680) else .967))*1e6
        clk=v/(22600*.9875)*1e6
        veto=v/(RMIN if r811==R else r811*.967)*1e6
        ref=v/(33200*.996875+20000*.99765-.25)*1e6
        buffer=2*icc+10+9.05
        other=70+70+4+35 # U802, U804, U803 and leakage allocation
        other+=3.25+v*1e6*(1/45000+1/173700) # supervisor.py
        logic=req+pull+veto+ref+buffer+other+clk
        # ±1.25% installed R809, R817 with independent 2,000 ppm drift.
        prior=v*(1/998.6+1/(40200*.989875+10000*.99765-.1))*1e6
        switched=50+v*(1/(1050*.9875)+1/(40700*.99375+10000*.99765-.35))*1e6
        data.append(dict(logic_V=v,R808=r808,R810=r810,R811=r811,nonrail_each_uA=icc,
            R808_uA=req,R810_uA=pull,R811_uA=veto,R818_uA=clk,R814_uA=ref,U805_uA=buffer,
            other_uA=other,peak_logic_uA=logic,logic_spare_uA=3000-logic,
            run_logic_uA=logic-veto,prior_socket_uA=prior,socket_bleed_uA=switched,bleed_spare_uA=3600-switched))
    emit("demand",data)
    fit=[r for r in data if r["R808"]==22600 and r["R810"]==7680 and r["R811"]==R and r["nonrail_each_uA"]<=500]
    require(min(r["logic_spare_uA"] for r in fit)>0 and min(r["bleed_spare_uA"] for r in fit)>0
            and any(r["logic_spare_uA"]<0 for r in data if r["R811"]==2200),"load additions")
    print("Supplemental load spares uA",min(r["logic_spare_uA"] for r in fit),
          min(r["bleed_spare_uA"] for r in fit))

    # Bound instantaneous C810 charging independently of its slow
    # differential ramp. No credit for the superimposed contradictory
    # logic states or the downstream divider attenuation of total charge.
    charge=[]
    for v,ceramic in product(VOLTAGES,(0.,150.,220.,470.,560.,1000.)):
        cold=v*1.e6/(33200*.996875+10000*.99765-.20)
        static=v*1.e6/(33200*.996875+20000*.99765-.25)
        current=cold-static
        fitted=next(q for q in fit if q["logic_V"]==v and q["nonrail_each_uA"]==500.)
        # Keep the larger nominal charge endpoint. This upper estimate
        # treats the entire added capacitor as if directly on the rail.
        extra=ceramic*1.56*1.e-6
        charge.append(dict(logic_V=v,nominal_pF=ceramic,R814_turn_on_uA=cold,
                      R814_steady_uA=static,extra_uA=current,
                      static_spare_uA=fitted["logic_spare_uA"]-current,
                      extra_uF=extra,added_nC=v*extra*1000.,
                      # Discharge without the logic rail. Use the entire
                      # charge at 670mV, including a full 25pF parasitic,
                      # with the hypothetical residual passed only to logic.
                      reverse_initial_uA=.670e6/(33200*.996875+10000*.99765-.20),
                      all_to_50uF_uV=.670*(ceramic*1.05+25.)/50.,
                      residual_25us_mV=670.*exp(-25./(8140.e-6*(ceramic*1.05+25.))),
                      charge_guard_pF=(232.456-232.4550072-extra)*1.e6))
    emit("ref-charge",charge)
    fit_cap=[q for q in charge if q["nominal_pF"]==470.]
    require(min(q["static_spare_uA"] for q in fit_cap)>13. and
            min(q["charge_guard_pF"] for q in fit_cap)>0. and
            max(q["all_to_50uF_uV"] for q in fit_cap)<7. and
            min(q["charge_guard_pF"] for q in charge)<0.,"C810 charging")
    print("Charging spare",min(q["static_spare_uA"] for q in fit_cap),
            "uA,",min(q["charge_guard_pF"] for q in fit_cap),"pF")
    # Sweep both rails with extra resolution on each side of the VDD=1.5V boundary.
    out=[]
    for mode,vf,overshoot in product(("direct","D802"),(.6,.9,1.2,1.6),(.0,.1,.3)):
        for state in ("logic-first","card-first","together"):
            cases=[]
            for mV in range(3461):
                v=mV*.001
                logic=3.46 if state=="card-first" else v
                card=3.46 if state=="logic-first" else v
                sig=max(logic,card)+overshoot
                vdd=logic if mode=="direct" else max(0.,max(logic,card)-vf)
                ceiling=3.6 if vdd<1.5 else min(2*vdd,5.5)
                cases.append((ceiling-sig,logic,card,vdd))
            margin,logic,card,vdd=min(cases)
            out.append(dict(supply=mode,VF_V=vf,overshoot_V=overshoot,first_to_decay=state,
                count=len(cases),worst_logic_V=logic,worst_card_V=card,worst_mux_V=vdd,
                spare_mV=1e3*margin,failures=sum(c[0]<-1e-12 for c in cases)))
    emit("steering",out)
    require(all(r["failures"]==0 for r in out if r["supply"]=="D802" and
                r["VF_V"]<=1.2 and r["overshoot_V"]<=.1)
            and any(r["failures"] for r in out if r["supply"]=="direct" and not r["overshoot_V"])
            and any(r["failures"] for r in out if r["supply"]=="D802"),"steering")
