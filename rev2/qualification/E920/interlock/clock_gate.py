"""Dedicated clock transfer, active-low shunt and controller phase challenge.

Positive margins are conditional model results. A threshold recrossing before
the final aperture closes or a pulse during partial bias still requires capture.
"""
from itertools import product
from math import log
from check import require
from off_clock import bound
from phases import times
from limits_io import charge_ns

V=3.46
R822_HI=150.*1.033
R822_LO=150.*.967
RON_HI=16.
R=R822_HI+RON_HI
LIMIT=80.


def discharge(emit):
    # New contact is guaranteed neither make-before-break nor break-before-
    # make. Assume full initial high at engagement, and no bleed assistance.
    # Charge and paired host transitions are independent pressure terms.
    rows=[]
    for cl,cx,q,rail in product((5.,7.,8.5677,12.,16.,25.,40.),(.13,.57,1.01,4.),
                                (0.,1.,2.,10.),(2.3,2.7,3.,3.46)):
        z=bound(R,cl,cx,q,20.,rail)
        fall=z["guaranteed_VIL_ns"]
        # Through .25*rail a rising host contributes at most Cx*dV/dt.
        # Bound applies after the opening kick, while shunt is conducting.
        # At/below VIL the vector field cannot re-enter the uncertain band
        # if injection + Cx*dV/dt remains below the pull current there.
        rising=(.25*rail/R-.000020)*1000/cx
        z.update(max_host_V_ns=rising,slope3_spare_V_ns=rising-3.,
                contact30_spare_ns="" if fall is None else LIMIT-30.-fall,
                contact50_spare_ns="" if fall is None else LIMIT-50.-fall,
                serial73_spare_ns="" if fall is None else LIMIT-73.-fall,
                negative_to300mV_V=.30-z["kick_V"]-z["step_V"]-z["steady_bias_V"],
                negative_to500mV_V=.50-z["kick_V"]-z["step_V"]-z["steady_bias_V"])
        rows.append(z)
    emit("clock-clamp",rows)
    chosen=[r for r in rows if r["cross_pF"]<=1.01 and r["open_pC"]<=2.
                        and r["card_load_pF"]>=7.]
    require(all(r["finite_VIL_bound"] and r["contact50_spare_ns"]>0 and
            r["slope3_spare_V_ns"]>0 for r in chosen) and any(
            r["serial73_spare_ns"]<0 for r in chosen) and any(
            not r["finite_VIL_bound"] for r in rows),"shunt transfer controls")
    # Oppose all capacitances across each continuous interval. The first
    # section includes the high-step case, the last has the slowest tau.
    bins=[]
    for c0,c1 in ((7.,12.),(12.,20.),(20.,40.)):
      for cx,q in ((.13,1.),(.13,2.),(1.01,2.),(1.01,10.)):
        tau=R*(c1+cx)*.001
        kick=q/c0
        step=V*cx/(c0+cx)
        bias=R*20.e-6
        limit=.25*2.3-bias-step
        t=tau*log((V+kick)/limit)
        bins.append(dict(CL_min_pF=c0,CL_max_pF=c1,Cx_max_pF=cx,kick_max_pC=q,
                tau_max_ns=tau,kick_max_V=kick,step_max_V=step,asymptote_to_VIL_V=limit,
                contact_to_VIL_ns=t,selector_to_VIL_ns=50.+t,spare_ns=LIMIT-50.-t,
                possible_negative_V=-kick-step-bias,
                negative_to300mV_V=.30-kick-step-bias))
    emit("clock-clamp-envelope",bins)
    nominal=[r for r in bins if r["Cx_max_pF"]==.13 and r["kick_max_pC"]==1.]
    require(min(r["spare_ns"] for r in bins)>0 and
            min(r["negative_to300mV_V"] for r in nominal)>0 and
            min(r["negative_to300mV_V"] for r in bins)<0,"clock continuous envelope")
    print("Clock engagement 80ns spare, slope3 spare, qualified negative allowance",
          min(r["spare_ns"] for r in bins),min(r["slope3_spare_V_ns"] for r in chosen),
          min(r["negative_to300mV_V"] for r in nominal))


def pressure(emit):
    # Off leakage is specified at VCC=0 only. Never extrapolate it, ON
    # resistance or selector priority through a brown region. Partial rails
    # record demands to measure even where the eventual endpoint is benign.
    rows=[]
    for vdd,sel in product((0.,.3,1.,1.7,2.299,2.3,2.5,2.7,2.85,3.,3.46,3.6),
                            (0.,.45,.575,1.8,2.,2.3895,3.46,3.5)):
        usable=2.3<=vdd<=3.6
        state=("unpowered" if vdd==0 else "partial" if not usable else
               "sink" if sel<=.25*vdd else "host" if sel>=.46*vdd else "undefined")
        timing=("2V5" if 2.3<=vdd<=2.75 else "3V3" if 2.97<=vdd<=3.6 else "uncatalogued")
        rows.append(dict(socket_V=vdd,selector_V=sel,enable_V=0.,state=state,timing=timing,
                  selector_low_spare_V=.25*vdd-sel if usable else "",
                  selector_high_spare_V=sel-.46*vdd if usable else "",
                  CTRL_abs_spare_V=7.-sel,host_data_recommended_spare_V=5.5-V if usable else "",
                  data_off_limit_uA=2. if vdd==0 else "",
                  opposing_SEL_limit_uA=1. if vdd in (0.,2.7,3.6) else ""))
    emit("clock-supply",rows)
    require(all(r["state"]=="sink" for r in rows if r["selector_V"]<=.45 and
                r["socket_V"]>=2.3) and all(r["state"]=="host" for r in rows if
                r["selector_V"]>=1.8 and r["socket_V"]>=2.3) and
                any(r["state"]=="partial" for r in rows),"clock rail regions")
    loads=[]
    for source,cl,cap,r807,drive,overlap in product((2.7,3.11605,3.46),(7.,40.),
                    (5.,7.77,34.788),(4.7,10.,22.,47.),(20.,25.,40.,400.),(0.,23.,50.,80.)):
        # Do not add overlap current a second time to the initial cap
        # discharge. At fixed V the pull path draws no more than V/R.
        shunt=source/R822_LO
        short=min(.001*drive,source/(R822_LO+.967*r807))
        charge=min(.001*drive,source/(10.+.967*r807))
        q=cl*source*.001+short*overlap
        energy=source*q
        # Simultaneous removal of card power and host. No credit for U801,
        # media standby or charge storage on D802. 1.8 V selection latency
        # is measured including any undefined selector and OE behavior.
        sag=.1836*.080/cap
        loads.append(dict(pin_V=source,clock_pF=cl,socket_uF=cap,R807_ohm=r807,
             drive_mA=drive,pressure_ns=overlap,shunt_initial_mA=shunt*1.e3,
             contact_overlap_mA=short*1.e3,charge_peak_mA=charge*1.e3,
             ON_current_abs_spare_mA=(.120-max(shunt,charge))*1.e3,
             pulse_nC=q,upper_energy_nJ=energy,R822_peak_mW=1e3*source*shunt,
             loss_sag_mV=sag*1e3,VCC_to_2V3_mV=1e3*(source-sag-2.3)))
    emit("clock-overlap",loads)
    selected=[r for r in loads if r["R807_ohm"]==47. and r["drive_mA"]<=40.]
    require(all(r["ON_current_abs_spare_mA"]>=79.99 and r["VCC_to_2V3_mV"]>0
            for r in selected) and any(r["ON_current_abs_spare_mA"]<0 for r in loads),
            "clock current and storage")

def variants(emit):
    rows=[]
    for name,series,ron,switch_early,switch_late in (
            ("passive190",22.,4.5,0.,0.),
            ("TS3-short",4.7,16.,0.,0.),("TS3-4R7-20",4.7,20.,0.,0.),
            ("TS3",10.,16.,0.,0.),("TS3-10R-20",10.,20.,0.,0.),
            ("TS3-edge",10.,16.,0.,.2),("TS3-22R",22.,16.,0.,0.),
            ("TS3-22R-edge",22.,16.,0.,.2),("TS3-22R-20",22.,20.,0.,0.),
            ("TS3-22R-25",22.,25.,0.,0.),("TS3-15R",15.,16.,0.,0.),
            ("TS3-47R",47.,16.,0.,0.),("TS3-47R-20",47.,20.,0.,0.),
            ("TS3-47R-25",47.,25.,0.,0.),("TS3-47R-skew",47.,16.,0.,.2),
            ("TS3-27R",27.,16.,0.,0.),("TS3-33R",33.,16.,0.,0.),
            ("LVC1G08",10.,0.,1.,6.5)):
        # The LVC comparison is favorable to the actively gated variant:
        # ideal launch into its input and no added charge at the gate.
        for (hz,h),cap,skew,phase in product(((.3216,10),(10.05,16),(20.1,8)),
                                      (32.,38.,40.),(2.,5.),(90.,180.)):
            master_period=h/160./1.005*1000.
            lead=master_period*phase/360.
            period=1000./hz
            early=1.e6
            late=late_rise=0.
            case=None
            for v,drop,cl,ro,i in product((3.11605,3.46),(0.,.05),(16.,cap),(10.,50.),(20.,25.)):
                ratio=(v-drop)/v
                for latest,fraction,polarity in ((False,.25*ratio,"E"),
                              (True,1.-.25*ratio,"fall"),(True,.625*ratio,"rise")):
                    ri=ro+series*(1.033 if latest else .967)+(ron if latest else 0.)
                    leakage=.55 if latest else -.55
                    peak=v-.001*leakage*ri
                    t=charge_ns(peak,v*fraction/peak,cl,ri,i-leakage)
                    if not latest:
                        early=min(early,t+switch_early)
                    else:
                        if polarity=="rise":
                            late_rise=max(late_rise,t+switch_late)
                        if t+switch_late>late:
                            late=t+switch_late
                            case=(v,drop,cl,ro,i,polarity)
            data=[times(v,drop,cl,i,ro,"data") for v,drop,cl,ro,i in
                  product((3.11605,3.46),(0.,.05),(16.,40.),(10.,50.),(20.,25.))]
            de=min(x[0] for x in data)
            dl=max(x[1] for x in data)
            rx=late+dl+skew+(14. if hz>1. else 50.)
            rows.append(dict(case=name,host_lead_deg=phase,frequency_MHz=hz,clock_pF=cap,
               skew_ns=skew,series_ohm=series,Ron_max_ohm=ron,extra_late_ns=switch_late,
               CLK_early_ns=early,CLK_late_ns=late,CLK_rise_late_ns=late_rise,datum_early_ns=de,
               datum_late_ns=dl,lead_ns=lead,hold_ns=lead+de-late-5.-skew,
               rising_hold_ns=lead+de-late_rise-5.-skew,setup_ns=period-lead+early-dl-5.-skew,
               next_rx_ns=period-rx,half_rx_ns=period/2-rx,late_corner=str(case)))
    emit("clock-variants",rows)
    main=[r for r in rows if r["host_lead_deg"]==90. and r["skew_ns"]==2.]
    selected=[r for r in rows if r["case"].startswith("TS3-47R") and r["skew_ns"]==2.
                    and r["host_lead_deg"]==(180. if r["frequency_MHz"]==20.1 else 90.)]
    require(min(min(r[k] for k in ("hold_ns","setup_ns","next_rx_ns")) for r in selected)>0
            and min(r["half_rx_ns"] for r in selected)<0 and all(
            min(r["hold_ns"] for r in main if r["case"]==case)<0
            for case in ("LVC1G08","TS3-10R-20","TS3-edge","TS3-22R")),
            "clock circuit pressure controls")
    print("TS3 hold/setup/next/half",*(min(r[k] for r in selected)
                 for k in ("hold_ns","setup_ns","next_rx_ns","half_rx_ns")))


def verify(emit):
    discharge(emit)
    pressure(emit)
    variants(emit)
    installed(emit)
    sampling(emit)
    reopening(emit)

def installed(emit):
    from math import exp,prod
    # TNPW 0603, 25 ppm/K, 0.1%, offset over 125 K. Compare 0.6% load-life
    # and 0.2% reflow/environment allowance compounded independently.
    initial=prod(1+x for x in (.001,25.e-6*125,.006,.002))-1
    require(initial<.0125,"R809 installed allocation")
    row=[]
    for ohm,duty,leak,tol,delay in product((1000.,1010.,1020.,1050.),
                         (0.,50.,100.,200.),(0.,11.,13.,25.,100.),
                         (.0024,.006,.0125,.025,.033),(140.,150.)):
        a,b=ohm*(1-tol),ohm*(1+tol)
        sense_lo=40200*.989875+10000*.99765-.19
        sense_hi=40200*1.010125+10000*1.00235+.19
        u=1e6*V*(1/a+1/sense_lo)+duty
        def residual(z):
            eq=z*leak*1.e-6
            return eq+(V-eq)*exp(-delay*1000/(z*34.788))
        isolated=residual(b)
        parallel=residual(1./(1/b+1/sense_hi))
        row.append(dict(ohm=ohm,U806_uA=duty,injection_uA=leak,installed_fraction=tol,
               life_stack_fraction=initial,delay_ms=delay,max_demand_uA=u,
               spare_uA=3600.-u,above20_uA=3580.-u,R809_hot_mW=V*V*1000/a,
               residual_V=isolated,sense_included_V=parallel,
               prior_zero_criterion_mV=70.-isolated*1e3 if leak==0 else "",
               prior_11_criterion_mV=81.-isolated*1e3 if leak==11. else "",
               prebias_spare_mV=100.-isolated*1.e3,off_spare_mV=300.-isolated*1.e3))
    emit("clock-bleed",row)
    chosen=[r for r in row if r['ohm']==1050. and r['U806_uA']<=50. and
                r['injection_uA']<=13. and r['installed_fraction']<=.0125]
    require(all(r['above20_uA']>0 and r['prebias_spare_mV']>0 for r in chosen) and
            any(r['above20_uA']<0 for r in row) and any(r['prebias_spare_mV']<0 for r in row)
            and min(r['prior_zero_criterion_mV'] for r in chosen if not r['injection_uA'])<0,
            "socket discharge preservation")
    # CRCW 0603, 100 ppm/K, opposed reflow/drift excursions and +125 K
    # initial offset. Bound power with every joule of line energy assigned
    # to R807. R822 sees the isolated residue plus an 80 ns overlap pulse.
    output=[]
    for part,ohm,tol,t,v,cl,f in product(("clock","sink"),(4.7,10.,22.,47.,150.),
                (.033,.05,.10),(70,105,125,140),(3.,3.46),(16.,40.),(.3216,10.05,20.10)):
        if (part=="sink")!=(ohm==150.):continue
        low=ohm*(1-tol)
        max_current=min(.040,v/(10.+low)) if part=="clock" else v/low
        charge_loss=cl*f*1.e-6*v*v
        pulse=v*max_current*80.+.001*cl*v*v
        rated=(.33 if part=="sink" else .10)*max(0.,(155.-t)/(155.-70.))
        # Allow one discharge each way on every 140 ms cycle.
        normal=2*pulse*1e-9/.140+(charge_loss+(v/22317.5+.00002)**2*ohm*(1+tol)
                                    if part=="clock" else 20e-6**2*ohm*(1+tol))
        output.append(dict(part=part,ohm=ohm,tolerance=tol,temp_C=t,V=v,CL_pF=cl,f_MHz=f,
                      upper_current_mA=max_current*1000,pulse80_nJ=pulse,
                      switched_max_mW=normal*1000,screen_mW=rated*1000,
                      normal_spare_mW=(rated-normal)*1e3,
                      stuck_high_spare_mW=(rated-v*v/low)*1e3))
    emit("clock-components",output)
    require(min(r["normal_spare_mW"] for r in output)>0 and
            min(r["stuck_high_spare_mW"] for r in output if r["part"]=="sink")<0,
            "terminal heating and stuck-high fault")
    print("Switched spare, residual spare and stuck-high control",min(r["spare_uA"] for r in chosen),
            min(r["prebias_spare_mV"] for r in chosen),
            min(r["stuck_high_spare_mW"] for r in output if r["part"]=="sink"))


def sampling(emit):
    # An aperture rather than an assignment of DIN bit ownership. Output
    # valid 0..14 ns and 0..50 ns. Examine both initial controller indexing
    # conventions. No uncharacterized GPIO-matrix latency is credited in
    # the default model. A physical witness must confirm the sampling edge.
    state=[]
    for (khz,h),ppm,C,phase,skew in product(((320,10),(10000,16),(20000,8)),
                                (-5000.,5000.),(24.,32.,38.,40.),(0,90,180,270),(2.,5.)):
        t=1e6/(khz*(1+ppm*1.e-6))
        ht=1e6/(160000*(1+ppm*1.e-6))*h
        valid=50. if khz<400 else 14.
        def edges(line):
            x=[times(v,drop,c,i,r,line) for v,drop,c,i,r in
                  product((3.11605,3.46),(0.,.05),(16.,C),(20.,25.),(10.,50.))]
            return min(j[0] for j in x),max(j[1] for j in x)
        ce,cl=edges("clk")
        de,dl=edges("data")
        earliest=ce+de
        latest=cl+valid+dl
        aperture=phase/360.*ht
        # If DIN is recognized one source-clock period before the nominal
        # next edge, the 270-degree control advances sampling by ht/4.
        for placement,capture in (("advance",t+(aperture-ht if phase else 0.)),
                    ("delay",t+aperture),("first",aperture or ht)):
            state.append(dict(kHz=khz,host_divider=h,ppm=ppm,load_pF=C,DIN_degrees=phase,
                    edge=placement,uncertainty_ns=skew,card_period_ns=t,host_period_ns=ht,
                    earliest_ns=earliest,latest_ns=latest,capture_ns=capture,
                    setup_available_ns=capture-latest-skew,
                    hold_available_ns=earliest+t-capture-skew,
                    hold_instant_card_drive_ns=ce+t-capture-skew,
                    skew_for_setup_ns=capture-latest,skew_for_hold_ns=earliest+t-capture,
                    maximum_width_for_centered_sample_ns=earliest+t-latest-2*skew))
    emit("clock-din",state)
    base=[r for r in state if r["edge"]=="advance" and r["uncertainty_ns"]==2.]
    early=[r for r in base if r["DIN_degrees"]==270]
    default=[r for r in base if r["DIN_degrees"]==0]
    require(min(r["setup_available_ns"] for r in default)>0 and
            min(r["hold_available_ns"] for r in default)<0 and
            all(min(r[k] for k in ("setup_available_ns","hold_instant_card_drive_ns"))>0
                for r in early) and
            any(r["setup_available_ns"]<0 for r in base if r["DIN_degrees"]==180),
            "incoming edge timing ambiguity")
    print("DIN0 setup/hold. 270 advanced setup/hold",*(min(r[k] for r in group)
                for group in (default,early) for k in ("setup_available_ns","hold_available_ns")))


def reopening(emit):
    from math import exp
    # During a frozen power loss SEL must remain low. Reassertion is a
    # distinct event, possibly a new clock. Simulate a repeated ambiguous
    # interval and prove that high host drive cannot safely reconnect.
    # Card starts at 0 through R822. Include an initially charged,
    # otherwise isolated host stub with no active pull-down.
    rows=[]
    for ch,cc,q,host,lag in product((5.,8.,12.,20.),(7.,15.,25.,40.),(-2.,0.,2.,10.),
                          (0.,.3,1.,3.46),(0.,25.,50.,100.,1000.,10000.)):
        # Opposed clock pulls, current allowance independent of the off test.
        high=(ch*host+q)/(ch+cc)
        tail=12.5e-6*22882.5
        low=tail+(high-tail)*exp(-lag/(22.726*(ch+cc)))
        rows.append(dict(host_pF=ch,card_pF=cc,opening_pC=q,host_initial_V=host,
                     elapsed_ns=lag,shared_start_V=high,isolated_host_V=low,
                     Vil_spare_V=.25*2.7-max(high,low),
                     lower_abs300_spare_V=.30+min(high,low),
                     minimum_VIL_if_host_remains_high_V=.25*2.7-host))
    emit("clock-reconnect",rows)
    held=[r for r in rows if r["host_initial_V"]<=.30 and abs(r["opening_pC"])<=2.]
    require(min(r["Vil_spare_V"] for r in held)>0 and
            min(r["lower_abs300_spare_V"] for r in held)>0 and
            any(r["Vil_spare_V"]<0 for r in rows),"clock bias versus chatter")
