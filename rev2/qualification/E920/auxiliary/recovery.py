"""DISCHARGE load line, turn-off bias, inhibit time and automatic restart."""
from itertools import product
from math import exp,log
from limits import (C_STRESS,LINK_MAX,R165_ERROR,R165_EACH,SHUNT_HIGH,SHUNT_LOW)
from report import require
from handoff import CONFIG,evaluate,minimum_gate


def paired(emit,data):
    # Stack drift multiplicatively in the increasing direction. Stresses
    # are separate in the datasheets, simultaneous here by construction.
    margins=[]
    for value,tcr,solder,life,overload,shock,more,limit in (
        (4.7,100.,.02,.01,.01,.005,.00,R165_ERROR),
        (2.2,200.,.01+.05/2.2,.02+.05/2.2,.00,.0,.0,.12),
        (2.2,200.,.01+.05/2.2,.02+.05/2.2,.02+.05/2.2,.005+.05/2.2,.0,.12)):
        for sign in (-1,1):
            multiplier=1.
            for x in (.01,.000001*125*tcr,solder,life,overload,shock,more):
                multiplier*=1.+sign*x
            margins.append(dict(nominal_ohm=value,sign=sign,initial_pct=1.,TCR_ppm=tcr,span_K=125.,
                                solder_allowance_pct=solder*100.,life_pct=life*100.,overload_pct=overload*100.,
                                shock_pct=shock*100.,R_ohm=value*multiplier,drift_pct=100.*(multiplier-1.),
                                allocation_pct=100.*limit,spare_pct=100.*(limit-abs(multiplier-1.))))
    require(all(r["spare_pct"]>0 for r in margins if r["nominal_ohm"]==4.7) and
            min(r["spare_pct"] for r in margins)<0,"R165 and R184 life drift")
    emit("dump-drift",margins)
    out=[]
    for src in data:
        # Each return may take up to the full .122 ohm route allowance.
        # Common and branch contributions cannot simultaneously exceed
        # this sum on either path. For an imbalance bound, assign all the
        # copper loss to the other resistor and no common loss.
        active=src["onboard_uF"]<=C_STRESS and src["sd_uF"]<=34.788
        branches=R165_EACH*(1.-R165_ERROR),R165_EACH*(1.+R165_ERROR)+.122
        share=branches[1]/sum(branches)
        c=src["onboard_uF"]+src["sd_uF"]
        total=src["total_mJ"]
        r=SHUNT_HIGH+LINK_MAX+.044+.207+.02
        eq=13.e-6*r
        threshold=r*c*.001*log((3.46-eq)/(.30-eq))
        free=.15+.0001+8.16*src["IL_A"]*.001/.30+threshold
        weak=.15+.0001+threshold+src["magnetic_plus_overlap_mJ"]*r/(.30*(.30-eq))
        peak_branch=3.46**2/branches[0]
        full=3.46**2/SHUNT_LOW
        peak=3.46/SHUNT_LOW
        fet=full/4.
        # Pq = I * (V-I*R). Overall Q152 energy is bounded both by
        # total available energy and its dissipated fraction after
        # enhancement. First 150 us take maximum linear-mode power.
        e_fet=min(total,.150*fet+total*.75/(SHUNT_LOW+.75))
        e_branch=total*share
        # Credit neither the other resistor nor a thermally conductive
        # fixture when evaluating the worst residual and repeated events.
        prior_r=150*(.30**2/branches[0]+e_branch/(140.-free))
        prior_q=192*(.30**2/(4.*SHUNT_LOW)+e_fet/(140.-free))
        out.append(dict(required=active,onboard_uF=src["onboard_uF"],sd_uF=src["sd_uF"],
            IL_A=src["IL_A"],Rlo_ohm=SHUNT_LOW,Rhi_ohm=SHUNT_HIGH,peak_A=peak,peak_W=full,
            magnetic_plus_overlap_mJ=src["magnetic_plus_overlap_mJ"],total_mJ=total,
            discharging_ohm=r,freewheel_ms=free,freewheel_spare_us=1e3*(4.2-free),
            energy_only_ms=weak,energy_only_spare_us=1e3*(4.2-weak),
            worst_branch_fraction=share,branch_peak_A=3.46/branches[0],branch_peak_W=peak_branch,
            branch_mJ=e_branch,branch_mean140_mW=e_branch/.14,Q152_peak_W=fet,
            Q152_at750m_W=3.46**2*.75/(SHUNT_LOW+.75)**2,Q152_mJ=e_fet,Q152_mean140_mW=e_fet/.14,
            prior150K_W_C=prior_r,prior192K_W_C=prior_q,
            branch_Zth_limit_K_W=(125.-5.-60.-prior_r)/peak_branch,
            Q152_Zth_limit_K_W=(125.-5.-60.-prior_q)/fet,
            stuck_70C_2W_spare_W=2.-peak_branch))
    fit=[r for r in out if r["required"]]
    require(min(r["freewheel_spare_us"] for r in fit)>0 and
            min(r["energy_only_spare_us"] for r in fit)<0 and
            min(r["stuck_70C_2W_spare_W"] for r in fit)<0,"discharge ratings")
    emit("paired",out)
    print("Pair worst event",[(k,max(r[k] for r in fit)) for k in
         ("peak_A","branch_peak_W","branch_mJ","Q152_peak_W","Q152_mJ","freewheel_ms")])
    print("Pair thermal gates",[(k,min(r[k] for r in fit)) for k in
         ("branch_Zth_limit_K_W","Q152_Zth_limit_K_W","energy_only_spare_us")])


def reserve():
    """No credit for early loss of CORE, LDO dropout, hold or board loads."""
    # Bound all post-cutoff Y drain independently. Sense and gate resistor
    # currents use 5.1 V even while collapsing. Q153 fully on through
    # 150 us and worst subthreshold conductance plus leakage throughout.
    # U405 can remain on the entire time. Add one empty C409 fill on top
    # of a shorted storage capacitor at full current, plus a new post-Y
    # 10 mA uncertainty independent of R128. C175 gives no charge credit.
    g=max(evaluate(CONFIG,e,s)["off_conductance_uS"]
          for e in product((-1,1),repeat=4) for s in (-1,1))
    require(g<20.,"Q153 residual assumption")
    return dict(U405_max_mA=22.606,U151_off_mA=.100,U403_EN_mA=.010,
        R160_R161_mA=5.10/(7.271*.9935),C162_leak_mA=.470,RCB_static_mA=.030,
        other_C_mA=.100,R164_bias_mA=.011+.020*5.1,
        R164_gate150us_mA=5.10/(4.42*.9875)*150./4200.,
        R164_MR600us_mA=.031*5.10*600./4200.,uncertain_mA=10.)


def losses(emit):
    # Assign the entire 600us extra conductance debit to the collapse
    # before evaluating the final 4.2ms endpoint. run_gate independently
    # challenges the time-domain envelope with the 150us gate debit.
    demand=reserve()
    emit("residual-demand",[dict(component=k,allowance_mA=v,charge_uC=v*4.2) for k,v in demand.items()]+
         [dict(component="C409_one_fill",allowance_mA=3.78*7.332/4.2,charge_uC=3.78*7.332)])
    total=sum(demand.values())
    # C409 overlap and reverse charge are assigned in full after shutdown.
    # Continue to subtract the .93 A drop from Y through the end of support.
    # A hard X short instead discharges C162 through Rxy during the RCB
    # detection interval. Its reverse-current scale is a fault control.
    rows=[]
    for cap,cold,edge,reverse,current,cease,extra,stiff in product(
              (210.56,376.,470.),(.12,.15),(15.,30.,60.),(10.,20.,50.,100.),(0.,.062,.1,.5),
              (0.,1.,4.2),(0.,.001),(False,True)):
        tau=5.+reverse+1./.44
        initial=4.25-.125-.100
        q=.93*(50.+edge)
        qr=initial*(1.-exp(-tau/(cap*.141)))*cap if stiff else current*tau
        # Instantaneous current in turn-off drives the ESR challenge for
        # the X short. Reject that condition before any supporting claim.
        vr=initial/.141 if stiff else current
        cut=initial-(.93+vr)*cold-(q+qr)/cap
        post=(total-demand["U405_max_mA"]+extra*1e3)*4.2+cease*demand["U405_max_mA"]
        fill=(3.78*7.332 if cease else 0.)
        y=initial-.93*cold-(q+qr+post+fill)/cap
        gate=minimum_gate(y)
        fit=not stiff and edge<=30. and reverse==10. and cold==.12 and current<=.100 and not extra
        rows.append(dict(required=fit,hard_X=stiff,C162_uF=cap,ESR_ohm=cold,
            detector_us=50.,release_us=edge,RCB_us=reverse,before_us=tau,reverse_A=vr,
            reverse_uC=qr,at_cutoff_V=cut,cutoff_spare_mV=1e3*(cut-3.5),charger_ms=cease,
            recharge_uC=fill,additional_Y_mA=extra*1e3,post_uC=post,post_equiv_mA=(post+fill)/4.2,
            Y4200_V=y,minimum_gate_V=gate,gate_spare_mV=(gate-2.5)*1e3))
    emit("retained-load",rows)
    active=[r for r in rows if r["required"]]
    require(min(r["gate_spare_mV"] for r in active)>0 and
            min(r["cutoff_spare_mV"] for r in active)>0 and
            max(r["post_equiv_mA"] for r in active)>40. and
            any(r["gate_spare_mV"]<0 and not r["hard_X"] for r in rows)
            and any(r["gate_spare_mV"]<0 and r["hard_X"] for r in rows),"retained charge controls")
    print("Y released","max mA",max(r["post_equiv_mA"] for r in active),"min gate and cutoff mV",
          min(r["gate_spare_mV"] for r in active),min(r["cutoff_spare_mV"] for r in active))


def restart(emit):
    # U152.7 active-low fault pin drives U154.3 via its internal MR
    # pull-up. A valid fault has to reset U154's actual timer. A short
    # pulse or dropout of U151 alone is intentionally a negative control.
    sense=[]
    for drift,p,q,sign in product((.0035,.0065,.007,.015,.035),(-1,1),(-1,1),(-1,1)):
        a=6340.*(1.+p*drift)
        b=931.*(1.+q*drift)
        def trip(level):
            return level*(1.+a/b)+sign*.1e-6*a
        rise,fall=trip(.465),trip(.410)
        rise_hi,fall_hi=trip(.565),trip(.500)
        # Delay to fall out of specification and to a possible
        # autonomous silicon UVLO. Worst dropout assumes full load and
        # a new ESR hit even though the sensed Y voltage has already fallen.
        def after(mv):
            return ((fall-mv)/.93-.12)*210.56
        sense.append(dict(drift=drift,R160_ohm=a,R161_ohm=b,bias_uA=sign*.1,
             rise_lo=rise,rise_hi=rise_hi,fall_lo=fall,fall_hi=fall_hi,
             rise_lo_spare_mV=1e3*(rise-3.58798),rise_hi_spare_mV=1e3*(4.46642-rise_hi),
             fall_lo_spare_mV=1e3*(fall-3.164),fall_hi_spare_mV=1e3*(3.953-fall_hi),
             UVLO_2p5_us=after(2.5),rating_2p95_us=after(2.95),
             UVLO_versus_MR5_EN30_us=after(2.5)-5.-30.-5.,
             UVLO_versus_MR100_EN30_us=after(2.5)-100.-30.-5.,
             VIN_versus_MR5_EN15_us=after(2.95)-5.-15.-3.,
             VIN_versus_MR5_EN30_us=after(2.95)-5.-30.-5.))
    emit("SNS",sense)
    fit=[r for r in sense if r["drift"]<=.0065]
    for k in ("rise_lo_spare_mV","rise_hi_spare_mV","fall_lo_spare_mV",
              "fall_hi_spare_mV","UVLO_versus_MR5_EN30_us"):
        require(min(r[k] for r in fit)>0,k)
    require(min(r["VIN_versus_MR5_EN15_us"] for r in fit)>0 and
            min(r["VIN_versus_MR5_EN30_us"] for r in fit)<0 and
            min(r["UVLO_versus_MR100_EN30_us"] for r in sense)<0,"Y-only fault controls")

    rows=[]
    for v,rpu,leak,on,cp,blank,lock in product((4.25,5.10),(10e3,30e3),(5e-6,70e-6),
            (100.,1000.,1500.,2000.),(25.,200.),(1.,10.,25.,100.),(0.,2000.)):
        r=1./(1./rpu+1./on)
        high=v-rpu*leak
        low=(v/rpu+leak)*r
        dt=r*cp*1e-6*log((v-low)/(.8-low)) if low<.8 else 1e6
        release=rpu*cp*1e-6*log(high/(high-2.3)) if high>2.3 else 1e6
        good=on<=1500. and blank>=25. and leak<6e-6
        rows.append(dict(required=good,X_V=v,MR_series_ohm=rpu,pin_abs_uA=1.e6*leak,
               PG_ohm=on,MR_pF=cp,blank_us=blank,lock_us=lock,min_high_V=high,max_low_V=low,
               valid_high_mV=(high-2.3)*1000,valid_low_mV=(.8-low)*1000,
               sink_for_VIL_uA=1e6*((v-.8)/rpu+leak),sink_at_zero_uA=1e6*(v/rpu+leak),
               asserted_us=dt,released_us=release,MR_10us_spare_us=blank+lock-dt-10.))
    emit("MR",rows)
    good=[r for r in rows if r["required"]]
    for k in ("valid_high_mV","valid_low_mV","MR_10us_spare_us"):
        require(min(r[k] for r in good)>0 and min(r[k] for r in rows)<0,k)
    require(max(r["asserted_us"] for r in good)<1.5,"PG fall time")

    # When X falls below the specified U154 drive range, the fitted
    # divider must inhibit U151. Compare high-Z + leakage, normal VOL
    # and an actively driven upper clamp (weak shunt control).
    rows=[]
    for bias,e,f,sign in product((.30,.60,1.,1.3),(-1,1),(-1,1),(-1,1)):
        p,q,r=CONFIG[:3]
        p,q,r=p*(1+e*.033),q*(1+f*.033),r*(1.+sign*.033)
        for mode,leak in (("clamped",0.),("floating",10.),("floating",50.),("floating",100.)):
            a=10e-6
            b=2e-6
            if mode=="clamped":
                run=bias
                gate=(run*(q+r)+p*((a+b)*r+b*q))/(p+q+r)
                en=(run+a*(p+q)+b*p)*r/(p+q+r)
            else:
                if bias!=.3:continue
                en=(leak*1e-6+a+b)*r
                gate=en+(leak*1e-6+b)*q
                run=gate+leak*1e-6*p
            rows.append(dict(source=mode,R159=p,R166=q,R167=r,U154_leak_uA=leak,
                RUN_V=run,Q153_plus_GND_V=gate+.05,U151_EN_V=en,
                inhibited_mV=1000*(.90-en),trigger_qualified_mV=1000*(.30-run)))
    emit("unpowered",rows)
    require(min(r["inhibited_mV"] for r in rows)>0 and
            min(r["trigger_qualified_mV"] for r in rows if r["source"]=="floating" and r["U154_leak_uA"]<=50.)>0
            and min(r["trigger_qualified_mV"] for r in rows)<0,"partial RUN")

    # 1.9 mA at .5 V, typical in EN / UVLO discharge. This fitted
    # resistance is a discharge sensitivity, not a guaranteed time.
    rows=[]
    for c,v,mult,off in product((9.4,10.6),(1.1,1.5,3.),(1.,10.,100.,10000.,20000.),
             (0.,.005,.025,2.,140.,560.)):
        rc=.50/.0019*c*1e-6*mult
        delay=rc*log(v/.04)
        rows.append(dict(C153_nF=c,maxstart_V=v,pull_down_multiplier=mult,hold_ms=off,
                        needed_to_40mV_ms=delay,start_mV=v*1000.*exp(-off/rc),
                        delay_margin_ms=off-delay))
    emit("soft-reset",rows)
    require(min(r["delay_margin_ms"] for r in rows if r["hold_ms"]>=140. and
                r["pull_down_multiplier"]<=100.)>0 and
            min(r["delay_margin_ms"] for r in rows if r["hold_ms"]==140.)<0,"soft reset")
    print("Y-only fault UVLO lead",min(r["UVLO_versus_MR5_EN30_us"] for r in fit),
          "partial VIN",min(r["VIN_versus_MR5_EN30_us"] for r in fit),
          "MR minimum pulse spare",min(r["MR_10us_spare_us"] for r in good))
