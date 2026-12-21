"""Recomputed RUN and discharge handoff, based on E912/tools/gates.py."""
from itertools import product
from storage import integration
from report import require
from math import exp, log

CT_PF=2500.


def generate():
    lines=["E918 R164 and opposed RUN handoff",
           ".options method=gear reltol=.0002",
           "Vbias hold 0 3.5"]
    names=[]
    cases=[]
    for j,(hi,sign,vg,cap,vhi,load) in enumerate(product((False,True),(-1,1),(.4,1.),(1300,2600),(3.001,5.10),(1000,2800))):
        cases.append((hi,sign,vg,cap,vhi,load))
        # Opposing high levels and 100 pF combined enable loading.
        # Usual weak RUN and opposing leakage. Allow 10 uA at Q152 plus
        # 1 uA budget. Allow 2 uA at Q153 including external leakage.
        lines += [f"Vraw{j} src{j} 0 PWL(0 .30 10u .30 10.02u {vhi} 85u {vhi} 85.02u .30)",
          f"Vctl{j} ctrl{j} 0 PWL(0 1 85u 1 85.02u {1e-6 if hi else 1})",
          f"Vg{j} r{j} 0 {-sign*.05}",
          f"Bo{j} 0 raw{j} I=v(ctrl{j})*max(-50u,min(800u,(v(src{j})-v(raw{j}))/40))",
          f"Cout{j} raw{j} 0 20p",
          f"R159x{j} raw{j} far{j} 1034",
          f"R166x{j} far{j} en{j} 2272.6",
          f"R167x{j} en{j} 0 4544.9",
          f"Cen{j} en{j} 0 100p",
          f"Ien{j} en{j} 0 {-1.1 if sign>0 else 1.3}u",
          f"Igate{j} r{j} far{j} {sign*2}u",
          f"Cgs{j} far{j} r{j} {load}p",
          f"Cgd{j} far{j} ds{j} 100p",
          f"Bchannel{j} ds{j} r{j} I=v(ds{j},r{j})*(2e-8+min(2,250u/{vg}*exp(min(12,(v(far{j},r{j})-{vg})/.035))))",
          f"R164x{j} hold ds{j} 7024.4",
          f"Cd{j} ds{j} r{j} {cap}p",
          f"Id{j} ds{j} r{j} {11*sign}u",
          f"Bdiff{j} vb{j} 0 V=v(ds{j},r{j})",
          f"Bgate{j} gate{j} 0 V=v(far{j},r{j})",
          f".meas tran high{j} FIND v(en{j}) AT=84u",
          f".meas tran en{j} WHEN v(en{j})=1.425 RISE=1",
          f".meas tran stop{j} WHEN v(en{j})=.90 FALL=1",
          f".meas tran inhibit{j} WHEN v(vb{j})=.3 FALL=1",
          f".meas tran release{j} WHEN v(vb{j})=.3 RISE=1",
          f".meas tran gate{j} WHEN v(gate{j})=.55 FALL=1",
          f".meas tran strong{j} WHEN v(vb{j})=2.5 RISE=1"]
        names.extend(k+str(j) for k in ("high","en","stop","inhibit","release","gate","strong"))
    return "\n".join(lines+[".tran 50n 300u 0 50n",".end",""]),names,cases

def check_gates(spice, write):
    deck,names,cases=generate()
    vals=integration("run",deck,names,spice,write)
    if not vals:
        return
    records=[]
    for j,(hi,sign,vg,cap,vhi,load) in enumerate(cases):
        def get(field):
            return vals[field+str(j)]
        overlap=max(get("inhibit")-get("en"),get("stop")-get("release"))*1e6
        gate=get("gate")*1e6-85
        en=get("stop")*1e6-85
        strong=get("strong")*1e6-85
        records.append(dict(open=hi,sign=sign,threshold=vg,shared_pF=cap,VOH=vhi,
            Cgate_pF=load,EN_high=get("high"),overlap_us=overlap,gate_us=gate,
            to_EN_low_us=en,strong_us=strong,remaining_EN_us=30-en))
    for cap,load in product((1300,2600),(1000,2800)):
        for highz in (False,True):
            grp=[x for x in records if x["shared_pF"]==cap and x["Cgate_pF"]==load and x["open"]==highz]
            print("Gate shared pF / logic pF / Z",cap,load,highz,"max us",
                *(round(max(x[k] for x in grp),3) for k in ("overlap_us","to_EN_low_us","gate_us","strong_us")),
                "min EN window us",round(min(x["remaining_EN_us"] for x in grp),3))
    require(all(r["overlap_us"]<.1 and r["EN_high"]>1.65 for r in records),"handoff")
    require(max(x["to_EN_low_us"] for x in records)<30,"late gate")
    require(max(x["strong_us"] for x in records)<150,"shunt latency")
    require(min(r["remaining_EN_us"] for r in records)<25,
            "weak RUN control")
    require(min(r["remaining_EN_us"] for r in records if r["Cgate_pF"]==1000 and not r["open"])>0,
            "weak driver allocation")


def headroom(emit):
    # Gate support during complete loss of the upstream supply.
    # 210.56 uF is a historical C162 stress, 376 uF initial minimum.
    # Reserve the entire sense and cutoff budget at 930 mA before
    # crediting the lower post-cutoff draw. Use the same ESR drop.
    out=[]
    for c,t,post in product((210.56,376.,470.),(30.,40.,60.),(.010,.025,.040,.060,.10)):
        start=4.25-.125-.100
        turn=start-.93*(.12+(50+t)/c)
        # Post-cutoff includes U151 shutdown, U405, R164, R160 and
        # gate charge. No credit for input ceramics or ESR recovery.
        end=turn-post*4200/c
        gate=end-.05-11e-6*7024.4
        out.append(dict(C162_uF=c,EN_us=t,net_post_mA=post*1000,at_cutoff_V=turn,
                        cutoff_reserve_mV=1000*(turn-3.5),at_4200us_V=end,
                        gate_floor_V=gate,gate_reserve_mV=1000*(gate-2.5),
                        both_ok=gate>=2.5 and turn>=3.5))
    emit("retained",out)
    fit=[r for r in out if r["EN_us"]<=30 and r["net_post_mA"]<=40]
    require(all(r["both_ok"] for r in fit) and any(not r["both_ok"] for r in out),"retained gate")
    print("C162 retained minima mV",min(r["cutoff_reserve_mV"] for r in fit),
          min(r["gate_reserve_mV"] for r in fit))


def capacitance(emit):
    from experiment import divider
    from report import rows
    nominal=rows("U151-capacitors.csv")
    caps=[]
    for model in ("E917","E918","four-local","three-remote"):
        groups={"3V3_SOURCE":{},"+3V3":{}}
        for row in nominal:
            ref=row["ref"]
            if ref=="C167" and model!="E917":
                continue
            qty=22. if model!="E917" and ref in ("C156","C204") else float(row["uF"])
            groups[row["net"]][ref]=qty
        if model=="E917":
            groups["+3V3"]["C169"]=.1
        if model=="four-local":groups["3V3_SOURCE"]["option"]=22.
        if model=="three-remote":groups["+3V3"]["option"]=22.
        for net,group in groups.items():
            total=sum(group.values())
            tol=sum(q*(.95 if k=="C801" else .90 if q>=2 else .80) for k,q in group.items())
            high=sum(q*(1.265 if q>=2 else 1.56) for q in group.values())
            target=40 if net=="3V3_SOURCE" else 38
            for temp,age,bias in product((.85,1.),(.7,.85,.90,1.),(.40,.60,.75,.80,.85,.90,.95,1.)):
                eff=tol*temp*age*bias
                caps.append(dict(model=model,net=net,nominal_uF=total,low_uF=tol,thermal=temp,aging=age,bias=bias,
                  effective_uF=eff,required_bias25=25/(tol*temp*age),required_bias_target=target/(tol*temp*age),
                  margin25_uF=eff-25,target_uF=target,margin_target_uF=eff-target,
                  high_uF=high,stress_uF=total*1.56))
    emit("capacitors",caps)
    minima=[r for r in caps if r["model"]=="E918" and r["thermal"]==.85 and r["aging"]==.9 and r["bias"]==.95]
    require(len(minima)==2 and all(r["margin_target_uF"]>0 for r in minima),"conditional cap target")
    print("E918 bias fractions needed at cold/hot and 10% aging",*(r["required_bias_target"] for r in minima))
    control=[]
    for top_ppm,trim,age in product((2,5),(True,False),(.0,.0005,.001,.002,.005)):
        lo,hi=[divider(i,top_ppm,trim,age) for i in (-1,1)]
        control.append(dict(R155_ppm=top_ppm,bottom_trim=trim,life_drift_each_ppm=age*1e6,
               lower_V=lo,upper_V=hi,dc_low_mV=(lo-3.28)*1e3,ripple_lo_mV=(lo-.03-3.25)*1e3,
               ripple_high_mV=(3.46-.03-hi)*1e3,R155_max_mW=(hi-.985)**2/4670.*1000,
               R156_max_mW=1.015**2/1980.*1000,R174_max_uW=1.015**2/.967 if trim else 0.))
    require(any(r["dc_low_mV"]<0 for r in control),"lifetime adverse")
    emit("divider",control)
    seq=[]
    for model in ("E917","E918","four-local","three-remote"):
        local,remote=[next(r for r in caps if r["model"]==model and r["net"]==n)
                      for n in ("3V3_SOURCE","+3V3")]
        for cap,ms,late,sd in product(("nominal_uF","high_uF","stress_uF"),(.75,1.,1.6,2.2),
                                      ("separate","shorted-enable","delayed"),(False,True)):
            # .25 A digital load already includes the receiver and radio
            # allowance. The new 3.6 mA bleed draws only with SD on.
            ctr=(CT_PF+470.)*1.e-6*1.56 if model!="E917" else 0.
            summed=local[cap]+remote[cap]+ctr+34.476*sd
            startup=summed*3.46*.001/ms
            rail=.25+startup+sd*(.18+(.0036 if model!="E917" else 0.))
            ldo=.022606 if model=="E917" or late!="separate" else .0005
            edge=.02772/(.1 if late=="shorted-enable" else 1.5) if late!="separate" else 0.
            total=.100+ldo+edge+rail*3.46/(.8*4.55)
            seq.append(dict(model=model,C_profile=cap,cap_uF=summed,t_rise_ms=ms,sd_early=sd,
                gnss=late,U151_charge_A=startup,U151_total_A=rail,allow_U405_A=ldo+edge,
                V5_total_A=total,margin930_mA=(.930-total)*1000,HS_static_mA=(3.18-rail)*1000,
                max_supported_uF=((.930-.100-ldo-edge)*.8*4.55/3.46-.25)*ms*1000/3.46))
    emit("startup",seq)
    check={r["model"]:r["margin930_mA"] for r in seq if r["C_profile"]=="high_uF" and r["t_rise_ms"]==1.
           and not r["sd_early"] and r["gnss"]=="separate"}
    require(check["E918"]>0>check["four-local"] and check["three-remote"]<0,"inrush choice")
    print("1 ms high-bank startup margin mA incl 10mA uncertainty",check)


def clocks(emit):
    data=[]
    # Qualified MR requests refresh U154's delay. A short reset without
    # dwell confers no assurance. C162 supported drive model is separate.
    for restart,reset,delay in product((1.,4.2,5.,140.,560.),(180.,420.),(1.,2.2)):
        at_set=restart+1.+delay
        valid=max(at_set+5.,restart+11.)  # PG and FPWM changeover
        data.append(dict(off_ms=restart,U202_timeout_ms=reset,soft_ms=delay,
           full_output_ms=at_set,PG_latest_ms=at_set+5,FPWM_latest_ms=restart+11.,
           earliest_U202_release_ms=restart+reset,spare_before_SD_ms=restart+reset-valid-20.,
           disabled_hold_margin_ms=restart-140.,logic_decay_spare_ms=restart-4.2,
           earliest_write_model_ms=restart+reset+20.,valid_delay=restart>=140 and restart+reset>=valid+20))
    require(any(r["valid_delay"] for r in data) and not all(r["valid_delay"] for r in data),"restart control")
    emit("restart",data)
    # R508 / R509 PG pullup drives U405.3. Include simultaneous leakage
    # of both open drains, R510 host branch, EN and contamination.
    pg=[]
    for bias,v,draw in product((100.,150.,450.),(0.,.3,3.11605,3.46),(.3,1.,10.,100.)):
        high=(v/(4700*1.033)-draw*1e-6)/(1/(4700*1.033)+1/(22000*.967))
        low=(v/(4700*.967)+draw*1e-6)/(1/(4700*.967)+1/(22000*1.033)+1/bias)
        off=(v/(4700*.967)+draw*1e-6)/(1/(4700*.967)+1/(22000*1.033))
        pg.append(dict(PG_sink_ohm=bias,rail_V=v,leak_uA=draw,high_V=high,low_V=low,
              strong_high_mV=(high-1.65)*1e3,EN09_margin_mV=(high-.90)*1e3,
              low_margin_mV=(.40-low)*1e3,pullup_mA=1000*(v-low)/(4700*.967),
              undriven_partial_V=off,off_margin_mV=(.40-off)*1e3,
              MCU75_margin_mV=(high-1.e-6*draw*1033-.75*v)*1000))
    require(all(r["low_margin_mV"]>0 and r["strong_high_mV"]>0 and r["MCU75_margin_mV"]>0 for r in pg
          if r["rail_V"]>3 and r["leak_uA"]<=10 and r["PG_sink_ohm"]<=150.),"power good")
    emit("pg",pg)
    # Rising threshold 3.07 × 1.015 × 1.025. Fall uses no hysteresis.
    data=[]
    from experiment import divider
    for amps,ripple,e in product((.020,.190,.250,.470,.655,.770),(.002,.030,.06),(-1,1)):
        base=divider(e)
        drop=amps*(.054+1.393*(.012501902+.029852286))
        sense=base-drop-ripple-.005
        release=3.07*1.015*1.025
        data.append(dict(Vref_V=base,current_A=amps,swing_V=ripple,sense_V=sense,
                     acquire_margin_mV=1000*(sense-release),hold_margin_mV=1000*(sense-3.11605)))
    require(min(r["acquire_margin_mV"] for r in data if r["current_A"]<=.250 and r["swing_V"]<=.03)>0,
            "enable under allocated startup draw")
    emit("reset",data)

def pulse(emit):
    # Same energy-only sensitivity as E912 crm.py. Include independent
    # source allowance at HS limit and exact exposure at 0.3V.
    data=[]
    for local,card,imax in product((50.,78.,(126.50+(CT_PF+470.)*1.e-6),(161.94+(CT_PF+470.)*1.e-6*1.56),(197.34+(CT_PF+470.)*1.e-6*1.56),312.),
                                  (0.,34.476,54.476),(1.,2.77095,2.841,4.41)):
        r=4.7*1.06+.75+.176+.207
        rlo=4.7*.94
        c=local+card
        i=11e-6
        eq=i*r
        threshold=r*c*.001*log((3.46-eq)/(.30-eq))
        extra=.0005*8.16*imax**2+3.46*imax*.0001
        free=.15+.0001+8.16*imax*.001/.30+threshold
        energy=.15+.0001+threshold+extra*r/(.30*(.30-eq))
        stored=.0005*c*3.46**2+extra+i*3.46*4.2
        power=3.46**2/rlo
        tail=.30**2/rlo
        prior=150*(tail+stored/(140.-energy))
        data.append(dict(onboard_uF=local,sd_uF=card,IL_A=imax,peak_A=3.46/rlo,peak_W=power,
             SW_freewheel_required_V=0.,magnetic_plus_overlap_mJ=extra,total_mJ=stored,
             no_later_pulses_freewheel_ms=free,freewheel_spare_us=(4.2-free)*1e3,
             energy_only_ms=energy,energy_only_spare_us=(4.2-energy)*1e3,
             tail_W=tail,mean140_mW=stored/.14,prior150K_W_C=prior,
             required_Zth_at_energy_ms_K_per_W=(125.-5.-60.-prior)/power,
             Q152_peak_W=3.46**2/(4*rlo),stuck_R165_W=power))
    nominal=[r for r in data if r["onboard_uF"]<=198 and r["sd_uF"]<=35]
    require(min(r["freewheel_spare_us"] for r in nominal)>0 and min(r["freewheel_spare_us"] for r in data)<0
            and min(r["energy_only_spare_us"] for r in nominal)<0,"energy separation")
    emit("pulse",data)
    print("R165 conditional freewheel spare us",min(r["freewheel_spare_us"] for r in nominal),
          "max energy mJ",max(r["total_mJ"] for r in nominal))


def discharge(emit,spice,write):
    # Time 0 = commanded shutdown. No credit for shunt before the
    # allotted 150 us plus 121 us freewheel exposure. Independent branch
    # state and time-varying backfeed can outlast active gate support.
    variants=[
        # profile, R to logic, clamp, on until, Rbleed, precharge, injection, card uF
        ("isolated",1e12,0.,.0,1033.,3.46,11.,34.476),
        ("pullups",4835.,.0,.0,1033.,3.46,11.,34.476),
        ("pullups-silicon",4835.,.25,.0,1033.,3.46,11.,34.476),
        ("internal-pulls",2417.5,.0,.0,1033.,3.46,11.,34.476),
        ("active-card",50.,.25,.0,1033.,3.46,11.,34.476),
        ("sd-off",1e12,.0,.0,1033.,0.,11.,34.476),
        ("prebias",4835.,.0,.0,1033.,1.5,11.,34.476),
        ("prior-body",1.,.55,.0,1.e12,3.46,11.,34.476),
        ("no-bleed",4835.,.0,.0,1.e12,3.46,11.,34.476),
        ("still-on",4835.,.0,4.2,1033.,3.46,11.,34.476),
        ("opens-early",4835.,.0,.4,1033.,3.46,11.,34.476),
        ("opens-late",4835.,.0,2.,1033.,3.46,11.,34.476),
        ("short-drive",4835.,.0,.0,1033.,3.46,11.,34.476),
        ("external-500u",4835.,.0,.0,1033.,3.46,500.,34.476),
        ("extra20u",4835.,.0,.0,1033.,3.46,11.,54.476),
        ("passive-330",4835.,.0,.0,340.89,3.46,11.,34.476)]
    lines=["E918 logic and SD independent discharge with a conservative freewheel wait",
           ".options method=gear reltol=.00002 abstol=1e-11"]
    cases=[]
    names=[]
    for local,rec in product((50.,78.,(161.94+(CT_PF+470.)*1.e-6*1.56),(197.34+(CT_PF+470.)*1.e-6*1.56)),variants):
        j=len(cases)
        label,r,threshold,on,bleed,init,ua,cap=rec
        t=1. if label=="short-drive" else 4.2
        # Two nodes: worst path lumped into shunt resistance and remote path.
        # Output of Bpin points into logic. Bdrv is a bilateral enabled
        # channel. No credit for active reverse cutoff while ON is high.
        lines.extend([f"Cl{j} l{j} 0 {local}u IC=3.46",
          f"Cs{j} s{j} 0 {cap}u IC={init}",
          f"R154x{j} l{j} 0 1033",f"R809x{j} s{j} 0 {bleed}",
          f"Vg{j} g{j} 0 PWL(0 0 .271m 0 .2711m 1 {t}m 1 {t+.0001}m 0)",
          f"Vsw{j} w{j} 0 PWL(0 {int(on>0)} {on+.00001}m {int(on>0)} {on+.00011}m 0)",
          f"Bdump{j} l{j} 0 I=v(g{j})*v(l{j})/5.908",
          f"Bpin{j} s{j} l{j} I=max(0,v(s{j})-v(l{j})-{threshold})/{r}",
          f"Bdrv{j} s{j} l{j} I=v(w{j})*(v(s{j})-v(l{j}))/.207",
          f"Ileak{j} 0 l{j} {ua}u",
          f"Bx{j} x{j} 0 V=max(0,v(s{j})-v(l{j})-{threshold})/{r}",
          f".meas tran end{j} FIND v(l{j}) AT=4.2m",
          f".meas tran worst{j} MAX v(l{j}) FROM=4.2m TO=140m",
          f".meas tran sd{j} FIND v(s{j}) AT=4.2m",
          f".meas tran sdr{j} FIND v(s{j}) AT=140m",
          f".meas tran high{j} MAX v(x{j}) FROM=0 TO=140m",
          f".meas tran rapid{j} FIND v(l{j}) AT=1m",
          f".meas tran late{j} FIND v(l{j}) AT=5m"])
        cases.append(dict(case=label,local_uF=local,card_uF=cap,series_ohm=r,clamp_V=threshold,
                  channel_ms=on,sd_bleed_ohm=bleed,sd_start_V=init,external_uA=ua,gate_end_ms=t))
        names.extend(k+str(j) for k in ("end","worst","sd","sdr","high","rapid","late"))
    deck="\n".join(lines+[".tran 10u 140.001m 0 10u uic",".end",""])
    readings=integration("shutdown",deck,names,spice,write)
    if readings:
        for j,row in enumerate(cases):
            def get(k):
                return readings[k+str(j)]
            row.update(logic1_V=get("rapid"),logic4p2_V=get("end"),logic5_V=get("late"),logic_max_V=get("worst"),
                       SD4p2_V=get("sd"),SD140_V=get("sdr"),IO_max_mA=get("high")*1000,
                       logic_margin_mV=1000*(.30-get("worst")),SD4p2_margin_mV=1000*(.30-get("sd")),
                       SD140_margin_mV=1000*(.30-get("sdr")))
        emit("shutdown",cases)
        good=[r for r in cases if r["case"] in ("isolated","pullups","prebias","still-on")]
        require(min(r["logic_margin_mV"] for r in good)>0 and min(r["SD140_margin_mV"] for r in good)>0,
                "functional off interval")
        require(min(r["logic_margin_mV"] for r in cases)<0 and min(r["SD140_margin_mV"] for r in cases)<0,
                "shutdown negative controls")
        print("R165 nominal and pullup cases logic margin mV",min(r["logic_margin_mV"] for r in good),
              "SD 140 margin mV",min(r["SD140_margin_mV"] for r in good))
    else:
        # A non-SPICE invocation only recomputes deck and deterministic
        # envelopes. Emitted solver samples require --spice to compare.
        print("Use --spice to regenerate or compare shutdown-HOLD.csv")

def sd_power(emit):
    # Direct 1 k discharge has an independent supply-off path. Powered
    # load release must not re-enable U801 or parasitically feed C803.
    cases=[]
    for c,r,dwell,source in product((12.,22.1,34.476,54.476),(340.89,1033.,1067.),
                (4.2,100.,140.,500.),(0.,11.,200.,320.)):
        eq=r*source*1e-6
        v=eq+(3.46-eq)*exp(-dwell*1e3/(r*c))
        time=r*c*.001*log((3.46-eq)/(.30-eq)) if eq<.30 else ""
        cases.append(dict(rail_uF=c,resistance_ohm=r,off_ms=dwell,feed_uA=source,
              time_to300_ms=time,voltage_V=v,margin_mV=(.30-v)*1000,high_current_mA=3460/r))
    emit("sd-off",cases)
    require(all(r["margin_mV"]>0 for r in cases if r["rail_uF"]<=34.476 and r["feed_uA"]<=11
            and r["off_ms"]>=140.) and any(r["margin_mV"]<0 for r in cases if r["off_ms"]>=140.),"SD guard")
    inrush=[]
    for (chip,nom),factor,c,multiple,wait in product((("TPS22918",1000.),("TPS22917",1000.),
              ("TPS22917",2200.),("TPS22917",2400.),("TPS22917",2490.),("TPS22917",2500.)),(.94,.95,.98,.99,1.,1.01,1.02,1.05,1.06),
              (12.,22.1,34.476,54.476),(.5,1.,2.),(5.,20.)):
        ct=nom*factor
        rise,delay=(1.6,3.8) if chip=="TPS22917" else (.96,2.)
        edge=ct*rise*multiple
        # 10-90% ramp conservatively scaled to 0-100%. Explicitly
        # evaluate a 240mA CPU and all 230mA auxiliary consumers.
        rush=c*3.46/edge
        bleed=3.46/967. if chip=="TPS22917" else 0.
        rest=.240+.230+bleed
        a=.122606+(rest+rush)*3.46/(.8*4.55)
        b=.122606+(rest+rush+.180)*3.46/(.8*4.55)
        inrush.append(dict(switch=chip,nominal_pF=nom,CT_factor=factor,CT_pF=ct,C_SD_uF=c,rate_multiplier=multiple,wait_ms=wait,
                t90_us=delay*ct*multiple,t10_to90_us=edge,settle_spare_ms=wait-delay*ct*multiple*.001,
                charge_mA=1000*rush,normal_mA=a*1e3,spare_mA=1000*(.93-a),
                plus_180mA_margin_mA=1000*(.93-b)))
    fitted=[r for r in inrush if r["switch"]=="TPS22917" and r["nominal_pF"]==CT_PF
            and .98<=r["CT_factor"]<=1.02 and r["wait_ms"]==20 and r["C_SD_uF"]<=34.476]
    require(fitted and min(r["settle_spare_ms"] for r in fitted)>0 and
            min(r["spare_mA"] for r in fitted)>0,"SD start")
    emit("sd-start",inrush)
    require(any(r["plus_180mA_margin_mA"]<0 for r in inrush if r["switch"]=="TPS22917"),"overlap control")
    # C802 is referenced to VIN for TPS22917. The SD bleed must not be
    # tied to QOD. R808 is the external ON pulldown. Reject stray MCU
    # and fixture pull-ups exceeding this independent off-state budget.
    guard=[]
    for vin,leak,drive in product((0.,.30,3.,3.46),(.01,1.,3.,4.,10.),(0.,.05)):
        off=drive+leak*.1033
        guard.append(dict(input_V=vin,unwanted_uA=leak,offset_V=drive,floating_ON_V=off,
                     off_margin_mV=(.35-off)*1000,logic_high_assumption_V=vin*.75,
                     high_margin_mV=(vin*.75-1.)*1000,R808_mA=vin/96.7))
    emit("sd-control",guard)


def power(emit,spice,write):
    capacitance(emit)
    clocks(emit)
    initial(emit)
    transactions(emit)
    pulse(emit)
    sd_power(emit)
    discharge(emit,spice,write)

def initial(emit):
    # Prebias test independent of any assumed sink capability. The only
    # unconditional path taken here is R154 on +3V3. Prebias retained
    # after a failed dump is explicitly ineligible even if FPWM might
    # later remove it. 3.46 V forbidden startup is a stress stimulus.
    from experiment import divider
    data=[]
    for start,delay,cap,load,edge in product((.0,.11,.30,1.5,3.1,3.46),
             (1.,5.,140.),(50.,78.,(161.94+(CT_PF+470.)*1.e-6*1.56),(197.34+(CT_PF+470.)*1.e-6*1.56)),(.0, .250),(1.,2.2)):
        q=1e-6*11
        r=1033.
        target=divider(-1)
        eq=q*r
        tau=cap*.001*r
        initial=eq+(start-eq)*exp(-delay/tau)
        retained=eq+(initial-eq)*exp(-1./tau)
        # Reference ramps from 0, source-only soft start. Before the
        # crossing, the prebias decays through R154. Monotone bisection
        # locates the earliest crossover with zero external load.
        t0=0.
        t1=edge
        def v(t):
            return max(0.,eq+(retained-eq)*exp(-t/tau))
        for _ in range(40):
            middle=.5*(t0+t1)
            if target*middle/edge<v(middle):
                t0=middle
            else:
                t1=middle
        over=max(v(edge)-target,0.)
        # Allocate full 250mA at the end of a fast ramp. Reserve all
        # slope current even with non-zero precharge.
        coil=8.16
        top=3.46
        amps=load+cap*.001*top/edge
        ripple=(4.55-top)*top/(4.55*.36*4.352)
        peak=amps+.5*ripple
        # A buck cannot instantaneously clear this IL on load release.
        # Propose voltage guard from conversion of all magnetic energy
        # to local C (zero loss, no further sourcing).
        store=25. if cap==50 else 40.
        kick=(divider(1)**2+coil*peak*peak/store)**.5
        data.append(dict(prebias_V=start,wait_ms=delay,local_uF=cap,startup_load_A=load,soft_ms=edge,
             residual_V=initial,meets_off=initial<=.30 and delay>=140.,model_takeover_ms=t1 if not over else "",
             passive_overrun_mV=over*1000,acquire_floor_mV=1000*(target-.03-.005-load*.113-3.07*1.015*1.025),
             ideal_peak_A=peak,IL_margin_A=3.18-peak,no_more_energy_peak_V=kick,
             energy_only_spare_mV=(3.46-kick)*1000))
    require(any(r["passive_overrun_mV"]>0 for r in data) and
            all(r["acquire_floor_mV"]>0 for r in data if r["meets_off"]),"prebias challenge")
    emit("prebias",data)


def transactions(emit):
    # Independent electrical eligibility oracle. Synthetic times exercise
    # continuous validity, re-qualification and deadline logic only.
    def eligible(events):
        enabled=None
        attempts=0
        permitted=True
        by_deadline=False
        early=None
        for t,kind in events:
            if kind in ("UV","PG-low","reset","rail-loss","contact","abort","fault"):
                enabled=None
            elif kind=="rails":
                if enabled is None:enabled=t
            elif kind in ("SD-on","retry","traffic","sync"):
                margin=-float("inf") if enabled is None else t-enabled-20.
                early=margin if early is None else min(early,margin)
                permitted=permitted and margin>=0
                if kind in ("SD-on","retry"):attempts+=1
                if kind=="sync":by_deadline=t<=5000.
        return permitted and by_deadline and attempts>0,attempts,("no-qualification" if early== -float("inf") else early)
    cases=[
        ("cold",True,[(180,"rails"),(201,"SD-on"),(226,"traffic"),(861,"sync")]),
        ("hot-retry",True,[(180,"rails"),(201,"SD-on"),(226,"fault"),(750,"rails"),(771,"retry"),(880,"sync")]),
        ("prebias",False,[(180,"rails"),(200,"reset"),(201,"SD-on"),(400,"sync")]),
        ("early",False,[(180,"rails"),(199.99,"SD-on"),(600,"sync")]),
        ("contact",False,[(180,"rails"),(201,"SD-on"),(230,"contact"),(250,"traffic"),(630,"sync")]),
        ("PG",False,[(180,"rails"),(201,"SD-on"),(230,"PG-low"),(250,"rails"),(269.99,"retry"),(630,"sync")]),
        ("late",False,[(180,"rails"),(201,"SD-on"),(230,"fault"),(4000,"rails"),(4030,"retry"),(5000.01,"sync")])]
    data=[]
    for case,want,t in cases:
        passed,count,spare=eligible(t)
        require(passed==want,case)
        data.append(dict(case=case,stimulus=" ".join(str(u)+"/"+s for u,s in t),
                         attempts=count,dwell_spare_ms=spare,deadline_spare_ms=5000-t[-1][0],accepted=passed))
    emit("eligibility",data)
