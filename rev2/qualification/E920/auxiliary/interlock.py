"""Independent electrical transaction boundaries. Real worker execution is tested separately."""
from itertools import product
from math import log
from report import require
from limits import (DWELL_MS,SOCKET_WAIT_MS,WAIT_MS,CT_PF,CT_TOL,MUX,PG_LEAK_UA,
                    LINK,LINK_MIN,LINK_MAX,PROTECTION_A)


def installed(emit):
    """Oppose both main legs. Reconstruct reference bounds by direct divider current."""
    from switching import divider
    records=[]
    for phase,extra in (("initial",0.),("solder",500.),("plus-load",1000.),
                        ("plus-damp",1500.),("plus-cycling",2000.),("beyond",5000.)):
        for sign,trim in product((-1,1),(.007125,.033)):
            total=100+2*125+extra
            delta=total*1.e-6
            rtop=(12700.+sign*((delta+.000375)*12700.+.05))/2
            rbot=2000.-sign*(delta*2000+.05)
            shunt=4e5*(1-sign*trim)
            ref=.790 if sign<0 else .811
            flow=ref/rbot+ref/shunt+sign*150.e-9
            v=ref+flow*rtop
            target=divider(sign,age=extra*1.e-6,trim_error=trim)
            require(abs(v-target)<1.e-12,"independent divider")
            records.append(dict(stack=phase,sign=sign,initial_ppm=100,upper_thermal_ppm=625,lower_thermal_ppm=250,
                opposing_stress_ppm=extra,total_upper_ppm=total+375,total_lower_ppm=total,tracking_credit_ppm=0.,
                contact_mOhm=50.,trim_ppm=trim*1e6,R155_ohm=2*rtop,R157_ohm=2*rtop,R156_ohm=rbot,R174_ohm=shunt,
                top_each_mW=.5e3*flow**2*rtop,R156_mW=1.e3*ref**2/rbot,R174_uW=1.e6*ref**2/shunt,
                FB_nA=sign*150.,Vref_V=ref,source_V=v,low30_mV=(v-.03-3.25)*1e3,
                high30_mV=(3.46-v-.03)*1e3,feedback_fraction=ref/v))
    emit("installed",records)
    selected=[d for d in records if d["stack"]=="plus-load" and d["trim_ppm"]==33000]
    require(len(selected)==2 and min(min(d["low30_mV"],d["high30_mV"]) for d in selected)>17,
            "divider budget")
    print("Installed divider at 1725/1350 ppm + contact V",*(d["source_V"] for d in selected))

    extended=[d for d in records if d["stack"]=="plus-cycling" and d["trim_ppm"]==33000]
    require(len(extended)==2 and min(min(d["low30_mV"],d["high30_mV"]) for d in extended)>15.,
           "extended divider budget")
    print("Installed divider at 2725/2350 ppm + contact V",*(d["source_V"] for d in extended))

    # WSLP0603 resistance-to-solder, load-life, bias humidity and contact stack.
    # Stresses share the same absolute term and are summed arithmetically.
    link=[]
    for k,other,amps,f in product((65.,100.,125.),(0.,.001,.003),
                            (.250,.6586,.6586+PROTECTION_A,.800,1.,2.9,3.18,4.41,5.3),(-1,1)):
        def individual(r):
            drift=r*(.01+k*75.e-6)+(.005*r+.0005)*2+(.01*r+.0005)+.001
            return r+f*drift
        a,b=individual(.100),individual(.033)
        # The additional inter-pad copper always increases the drop.
        ohms=a+b+other
        p=amps**2*ohms
        link.append(dict(T_span_K=k,extra_mOhm=other*1e3,sign=f,R153_mOhm=a*1e3,R177_mOhm=b*1e3,series_mOhm=ohms*1e3,
              A=amps,drop_mV=1e3*amps*ohms,loss_mW=p*1e3,continuous_margin125_mW=1e3*(.4*45/100-amps**2*max(a,b)),
              heat_1ms_mJ=p,meets_link=LINK_MIN<=ohms<=LINK_MAX))
    require(all(d["meets_link"] and d["continuous_margin125_mW"]>0
                for d in link if d["extra_mOhm"]<=1. and d["A"]<=1.)
            and any(not d["meets_link"] for d in link)
            and any(d["continuous_margin125_mW"]<0 for d in link),"series link")
    emit("link",link)


def transactions(emit):
    """Synthetic independent timing checks. Input instants are measured relative to F1.
    Uncertainty applies separately at both edges. Rail evidence includes PG, RUN,
    analog limits, releases and charging. An interruption voids the generation.
    """
    def sample(label,*,good=460.,seat=1060.,off=926.,command_off=920.,power=1100.,
               access=1212.,ble=1500.,sync=2400.,end=4600.,sample=1100.,
               valid=True,overlap=False,older=False,uncertainty=.05,
               vcard=.10,vlogic=.11,injection=False):
        on=min(power,access)
        t90=CT_PF*(1+CT_TOL)*.0038*2
        errors=2.*uncertainty
        checks=dict(qualified=valid and on>=good+DWELL_MS+errors,contact=power-seat-errors>=30.,
            discharged=off>=command_off and power-off-errors>=SOCKET_WAIT_MS and max(vcard,vlogic)<=.30,
            no_injection=not injection,settled=access>=power+max(WAIT_MS,t90)+errors,
            same_generation=sample>=good and not older,
            uninterrupted=not overlap and access<sync and sync+errors<end,
            ble_deadline=0<=ble<=5000.-errors,sync_deadline=0<=sync<=5000.-errors)
        result=all(checks.values())
        return dict(case=label,rails_since_ms=good,seated_since_ms=seat,command_off_ms=command_off,
            actual_off_ms=off,SD_power_ms=power,access_ms=access,BLE_ms=ble,sync_ms=sync,
            end_ms=end,uncertainty_ms=uncertainty,rail_margin_ms=on-good-DWELL_MS-errors,
            off_margin_ms=power-off-SOCKET_WAIT_MS-errors,access_margin_ms=access-power-WAIT_MS-errors,
            slow_t90_margin_ms=access-power-t90-errors,BLE_margin_ms=5000.-ble-errors,
            durable_margin_ms=5000.-sync-errors,**checks,eligible=result)
    data=[sample("cold"),sample("return",good=1060.),
          sample("after-two-invalidations",good=2070.,seat=2070.,command_off=1600.,off=1608.,
                 power=2140.,sample=2140.,access=2252.,sync=4500.),
          sample("analog-early",good=1092.),sample("short-rail",good=1080.),
          sample("PG-low",valid=False),sample("bounce",seat=1074.),
          sample("off-from-request",off=972.),sample("145ms-not-150",off=955.),
          sample("90ms-not-110",access=1191.),sample("legacy-delay",access=1122.),
          sample("early-lease",sample=420.),sample("stale-after-pulse",older=True),
          sample("during-sync",overlap=True),sample("PG-low-tail",end=2282.),
          sample("prebias-card",vcard=.302),sample("prebias-reset",vlogic=.302),
          sample("pin-current",injection=True),sample("late-sync",sync=4999.95,end=5200.),
          sample("late-BLE",ble=4999.95),sample("past-limit",sync=7085.,end=7400.)]
    require(all(row["eligible"]==(i<3) for i,row in enumerate(data)),"transaction controls")
    emit("eligibility",data)
    warning(emit)
    signals(emit)


def warning(emit):
    """Use warning threshold relative to the regulator output that establishes it.
    Warning arrival and last-command budgets carry sign. A negative number means the
    specified operating floor can be lost before software sees an edge.
    """
    from switching import divider
    data=[]
    for rail,voltage,floor,ratio,pg_delay in (
          ("3V3",divider(-1),3.25,.91,30.),("3V3",divider(1),3.25,.95,10.),
          ("3V3",divider(-1,.002),3.25,.91,30.),("3V3",divider(1,.002),3.25,.95,10.),
          ("5V",4.96,4.9005,.86,220.),("5V",5.04,4.9005,.93,80.),
          ("3V3-fast-supervisor-trial",3.3547,3.25,3.275/3.3547,1.),
          ("5V-fast-supervisor-trial",5.,4.9005,4.93/5.,1.)):
        for slew,queue in product((.0001,.001,.01,.035,.102),(0.,1.,20.,100.,1000.)):
            trip=ratio*voltage
            warning=(trip-floor)/slew-pg_delay
            budget=warning-queue
            data.append(dict(rail=rail,start_V=voltage,floor_V=floor,threshold=ratio,
                trip_V=trip,debounce_us=pg_delay,slew_mV_us=slew*1e3,
                warning_before_floor_us=warning,latency_through_last_command_us=queue,
                last_command_margin_us=budget,sufficient=budget>=0.,
                required_early_trip_V=floor+slew*(pg_delay+queue),
                release_spare_mV=(voltage-trip)*1e3))
    require(not any(d["sufficient"] for d in data if "trial" not in d["rail"]) and
            any(d["sufficient"] for d in data) and
            any(not d["sufficient"] for d in data if "trial" in d["rail"]),"late PG")
    emit("warning",data)


def signals(emit):
    """Driven and tri-stated pins can still couple the two rails via protection diodes.
    Include the three isolated channels on the fitted TMUX1511. No unverified injection current is accepted.
    """
    data=[]
    for card,logic in ((3.46,.30),(3.,.0),(1.8,0.),(.30,.0),(0.,3.46),(1.8,3.46)):
        for threshold in (.0,.25,.5):
            forward=max(0.,card-logic-threshold)
            reverse=max(0.,logic-card-threshold)
            for tag,r,count,locked in (
                    ("CMD-DAT0-pullups",9670.,2,False),("driven-DAT0",50.,1,False),
                    ("driven-CLK",50.+22.*.967,1,False),("driven-CMD",50.,1,False),
                    ("TMUX1511-PG-low-powered",0.,3,True),("TMUX1511-off",0.,3,True)):
                isolated=.1 if tag.endswith("powered") else 2.
                outward=count*(isolated if locked and forward else 0. if locked else forward*1.e6/r)
                inward=count*(isolated if locked and reverse else 0. if locked else reverse*1.e6/r)
                if tag in ("driven-CLK",): outward=0.
                if tag in ("CMD-DAT0-pullups","driven-DAT0"):inward=0.
                data.append(dict(case=tag,implemented=locked==MUX,logic_V=logic,SD_V=card,
                     clamp_V=threshold,count=count,path_ohm=r,SD_to_host_uA=outward,
                     host_to_SD_uA=inward,off_leak_sensitivity_uA=isolated if locked else "",
                     transfer_unproven=bool(outward or inward)))
    require(any(d["SD_to_host_uA"]>40000. for d in data if not d["implemented"]) and
            any(d["host_to_SD_uA"]>40000. for d in data if not d["implemented"]),"active SD injection controls")
    emit("pin-transfer",data)
    # Sensitivity of the earlier direct selector option. On the current card U803
    # and U804.1 instead share PG and U804.7 controls the signal selectors.
    # Use this only to stress PG loading and reject unguarded direct drive.
    trial=[]
    for v,c,sink,phase in product((.3,3.11605,3.46),(25.,100.,250.),(100.,150.),(0.,.080,4.)):
        leakage=PG_LEAK_UA*1.e-6
        hi=(v/(4700*1.033)-leakage)/(1/(4700*1.033)+1/(22600*.9875))
        lo=(v/(4700*.967)+leakage)/(1/(4700*.967)+1/(22600*1.0125)+1/sink)
        # First-order high-to-low crossing of the guaranteed VIL=0.45 V.
        delay=sink*(c+9.)*1.e-6*log((hi-lo)/(.45-lo)) if hi>.45>lo else 0.
        trial.append(dict(direct_PG_fitted=False,rail_V=v,cap_pF=c+9.,PG_sink_ohm=sink,leak_uA=leakage*1.e6,
            high_V=hi,MCU_high_mV=(hi-leakage*1033-.75*v)*1e3,
            mux_high_mV=(hi-1.2)*1.e3,mux_low_mV=(.45-lo)*1e3,
            low_V=lo,PG_cross_us=delay,bus_break_us=phase,total_after_PG_us=delay+phase,
            current_into_25mA_sensitivity_mA=max(0.,(3.46-.25)/(50+4.5)-.025)*1e3,
            added_CLK_10_90_ns=2.2*(50+22+4.5)*6*.001))
    emit("isolation-option",trial)


def binding(emit,root):
    """Compatibility check only. The compiled fixture owns event ordering."""
    import re
    from report import HERE
    source=HERE.parent/"firmware-source"/"firmware"/"rev1"/"cca_telemetry"/"src"
    board=(source/"board.h").read_text()
    worker=(source/"recording"/"recorder.cpp").read_text()
    gate=(source/"recording"/"media_gate.h").read_text()
    data=[]
    for net,field in (("CORE_GOOD_MCU","coreRailsGood"),("SD_POWER_EN","sdEnable"),
                      ("SD_CD_N","sdDetectN"),("SD_CLK_MCU","sdClock"),
                      ("SD_CMD","sdCommand"),("SD_DAT0","sdData0")):
        mcu=[p for n in root.iter("net") if n.get("name")==net for p in n.iter("node") if p.get("ref")=="U201"]
        io=re.findall(r"\b"+field+r"\s*=\s*(\d+)\b",board)
        require(len(io)==len(mcu)==1 and mcu[0].get("pinfunction")=="IO"+io[0],("GPIO mismatch",field))
        data.append(dict(net=net,pad="U201."+mcu[0].get("pin"),parameter=field,GPIO=io[0]))
    emit("logger-pins",data)
    def duration(text,name):
        values=re.findall(r"\b"+name+r"\s*=\s*(\d+)\b",text)
        require(len(values)==1,("missing timing",name))
        return int(values[0])
    power=duration(gate,"readyMs")
    off=duration(worker,"socketDischargeMs")
    require(power==WAIT_MS and off>=SOCKET_WAIT_MS,"media delay constants")
    edges=[]
    for event,ms,floor in (("seat",30.,30.),("rails",30.,DWELL_MS),
                 ("discharge",float(off),SOCKET_WAIT_MS),("access",float(power),WAIT_MS)):
        for ppm,edge in product((250.,500.,5000.),(.010,1.,3.,20.)):
            budget=(ms+2.)/(1.+ppm*1.e-6)-1.-2.*edge
            edges.append(dict(event=event,nominal_ms=ms,guard_ms=2.,early_tick_ms=1.,
                    oscillator_ppm=ppm,edge_error_ms=edge,interval_floor_ms=budget,
                    requirement_ms=floor,margin_ms=budget-floor))
    require(min(r["margin_ms"] for r in edges if r["edge_error_ms"]==.010 and
                r["oscillator_ppm"]==250.)>0 and min(r["margin_ms"] for r in edges)<0,"edge sensitivity")
    emit("logger-delays",edges)
