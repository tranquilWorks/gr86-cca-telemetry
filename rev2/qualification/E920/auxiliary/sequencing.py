"""Recomputed RUN and discharge handoff, based on E912/tools/gates.py."""
from itertools import product
from storage import integration
from banks import integrated
from report import require
from interlock import installed, transactions
from math import exp, log

from limits import (SHUNT_LOW,SHUNT_HIGH,C_MAX,C_STRESS,CT_PF,CT_TOL,CFF_PF,EXTRA_CAP,LINK_MAX,V5_FIXED,V5_FULL,
                    MUX,PG_LEAK_UA,DWELL_MS,OFF_MS,WAIT_MS,SOCKET_WAIT_MS,PROTECTION_A,BLEED_MAX_A)


def check_gates(spice,write):
    from handoff import simulate
    simulate(spice,write)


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
        from handoff import minimum_gate
        gate=minimum_gate(end)
        out.append(dict(C162_uF=c,EN_us=t,net_post_mA=post*1000,at_cutoff_V=turn,
                        cutoff_reserve_mV=1000*(turn-3.5),at_4200us_V=end,
                        gate_floor_V=gate,gate_reserve_mV=1000*(gate-2.5),
                        both_ok=gate>=2.5 and turn>=3.5))
    emit("retained",out)
    fit=[r for r in out if r["EN_us"]<=30 and r["net_post_mA"]<=40]
    require(all(r["both_ok"] for r in fit) and any(not r["both_ok"] for r in out),"retained gate")
    print("C162 retained minima mV",min(r["cutoff_reserve_mV"] for r in fit),
          min(r["gate_reserve_mV"] for r in fit))


def c801_referee(emit):
    """KEMET C0805C106J8RACAUTO, 48 h referee, 3% loss per decade hour."""
    from balance import inventory
    from limits import C_PHYSICAL
    from math import log10
    # Keep prior 1 h and 100 h sensitivities intact. Reproduce the actual
    # 48 h reference directly and also by interpolation on the log-time axis.
    earlier=[]
    inventory(lambda key,values:earlier.extend(values))
    def identity(r):
        return tuple(r[k] for k in ("years","age_factor_others","bias22","bias801","bias_small"))
    pairs={(identity(r),r["reference_h"]):r for r in earlier}
    actual=[]
    for d in earlier:
        if d["reference_h"]!=1.:
            continue
        old=pairs[identity(d),100.]
        factor=1.-.03*log10(d["years"]*365.25*24./48.)
        c=10.*.95*.85*d["bias801"]*factor
        total=d["remote_uF"]-d["C801_uF"]+c
        independent=d["remote_uF"]+.5*log10(48.)*(old["remote_uF"]-d["remote_uF"])
        require(d["remote_uF"]<total<old["remote_uF"] and abs(independent-total)<1.e-9,
                "C801 48 h interpolation")
        actual.append(dict(years=d["years"],referee_h=48.,factor801=factor,
             age_factor_others=d["age_factor_others"],bias22=d["bias22"],
             bias801=d["bias801"],bias_small=d["bias_small"],local_uF=d["local_uF"],
             remote_at1h_uF=d["remote_uF"],remote_at100h_uF=old["remote_uF"],
             C801_uF=c,remote_at48h_uF=total,interpolation_uF=independent,
             local_margin_uF=d["local_margin_uF"],remote_margin_uF=total-38.))
    require(len(actual)==384 and min(r["remote_margin_uF"] for r in actual)<0 and
            max(min(r["local_margin_uF"],r["remote_margin_uF"]) for r in actual
                if r["years"]==10.)>0,"actual referee challenges")
    emit("C801-referee",actual)
    # Earlier than the tolerance referee the log-law extrapolation is
    # only a sensitivity. Do not rely on a waiting time after reflow.
    early=[]
    for elapsed,peak in product((1./60.,.25,1.,12.,48.,100.,87660.),(1.,1.07,1.1,1.25)):
        factor=1.-.03*log10(elapsed/48.)
        cap=10.*1.05*1.15*factor*peak
        high=C_PHYSICAL-12.65+cap
        early.append(dict(after_deaging_h=elapsed,referee_h=48.,gain=factor,bias_peak=peak,
                  C801_uF=cap,differential_uF=high,basic_spare_uF=C_PHYSICAL-high,
                  widened_spare_uF=C_MAX-high,full_spare_uF=C_STRESS-high,
                  remote_part_spare_uF=15.6-cap))
    require(min(r["basic_spare_uF"] for r in early if r["bias_peak"]==1.)<0.
            and min(r["widened_spare_uF"] for r in early)>0.
            and min(r["remote_part_spare_uF"] for r in early if r["bias_peak"]<=1.1)>0.
            and min(r["remote_part_spare_uF"] for r in early)<0.,"post-reflow controls")
    emit("C801-charge",early)


def capacitance(emit):
    c801_referee(emit)
    from switching import divider
    from report import rows
    nominal=rows("U151-capacitors.csv")
    caps=[]
    for model in ("E918","E920","117","three-remote"):
        groups={"3V3_SOURCE":{},"+3V3":{}}
        for row in nominal:
            ref=row["ref"]
            if ref=="C167":
                continue
            qty=22. if ref in ("C156","C204") else float(row["uF"])
            groups[row["net"]][ref]=qty
        if model!="E918" and EXTRA_CAP:
            groups["+3V3"]["logic-bypasses"]=EXTRA_CAP
        if model=="E920":groups["3V3_SOURCE"]["C179"]=22.
        if model=="three-remote":groups["+3V3"]["option"]=22.
        for net,group in groups.items():
            total=sum(group.values())
            tol=sum(q*(.95 if k=="C801" else .90 if q>=2 else .80) for k,q in group.items() if k!="logic-bypasses")
            high=sum(q*(1.265 if q>=2 else 1.56) for q in group.values())
            target=(53 if model=="E920" else 40) if net=="3V3_SOURCE" else 38
            for temp,age,bias in product((.85,1.),(.7,.85,.90,1.),(.40,.60,.75,.80,.85,.90,.95,1.)):
                eff=tol*temp*age*bias
                caps.append(dict(model=model,net=net,nominal_uF=total,low_uF=tol,thermal=temp,aging=age,bias=bias,
                  effective_uF=eff,required_bias25=25/(tol*temp*age),required_bias_target=target/(tol*temp*age),
                  margin25_uF=eff-25,target_uF=target,margin_target_uF=eff-target,
                  high_uF=high,stress_uF=total*1.56))
    emit("capacitors",caps)
    minima=[r for r in caps if r["model"]=="E920" and r["thermal"]==.85 and r["aging"]==.9 and r["bias"]==.95]
    require(len(minima)==2 and all(r["margin_target_uF"]>0 for r in minima),"conditional cap target")
    print("E920 bias fractions needed at cold/hot and 10% aging",*(r["required_bias_target"] for r in minima))
    control=[]
    for bot_ppm,trim,age in product((2,5),(True,False),(.0,.0005,.001,.0015,.002,.005)):
        def bound(sign):
            parallel=.5*(12700*(1+sign*(.000725+age))+.05*sign)
            main=2000*(1-sign*(.0001+.000125*bot_ppm+age))-.05*sign
            trim_i=1/(400000*(1-.033*sign)) if trim else 0.
            v=(.811 if sign>0 else .790)*(1+parallel*(1/main+trim_i))+150e-9*parallel*sign
            if bot_ppm==2 and trim:
                require(abs(v-divider(sign,age))<1e-12,"divider")
            return v
        lo,hi=[bound(i) for i in (-1,1)]
        control.append(dict(R155_ppm=5,R156_ppm=bot_ppm,bottom_trim=trim,life_drift_each_ppm=age*1e6,
               lower_V=lo,upper_V=hi,dc_low_mV=(lo-3.28)*1e3,ripple_lo_mV=(lo-.03-3.25)*1e3,
               ripple_high_mV=(3.46-.03-hi)*1e3,top_each_max_mW=(hi-.79)**2/12500.*1000,
               R156_max_mW=.811**2/1980.*1000,R174_max_uW=.811**2/.3868 if trim else 0.))
    require(any(r["dc_low_mV"]<0 for r in control),"lifetime adverse")
    emit("divider",control)
    seq=[]
    for model in ("E918","E920","117","three-remote"):
        local,remote=[next(r for r in caps if r["model"]==model and r["net"]==n)
                      for n in ("3V3_SOURCE","+3V3")]
        for cap,ms,late,sd in product(("nominal_uF","high_uF","stress_uF"),(.75,1.,1.5,1.6,2.2,2.475,4.,8.597),
                                      ("separate","shorted-enable","delayed"),(False,True)):
            # .25 A digital load already includes the receiver and radio
            # allowance. The new 3.6 mA bleed draws only with SD on.
            ctr=(2970. if model=="E918" else CT_PF+CFF_PF)*1.e-6*1.56
            summed=local[cap]+remote[cap]+ctr+34.788*sd
            startup=summed*3.46*.001/ms
            start_allowance=.25+(PROTECTION_A if model!="E918" else 0.)
            rail=start_allowance+startup+sd*(.18+.0036)
            ldo=.022606+BLEED_MAX_A if late!="separate" else .0005
            edge=.02772/(.1 if late=="shorted-enable" else 1.5) if late!="separate" else 0.
            total=V5_FIXED+ldo+edge+rail*3.46/(.8*4.55)
            seq.append(dict(model=model,C_profile=cap,cap_uF=summed,t_rise_ms=ms,sd_early=sd,
                gnss=late,U151_charge_A=startup,U151_total_A=rail,allow_U405_A=ldo+edge,
                V5_total_A=total,margin930_mA=(.930-total)*1000,HS_static_mA=(2.90-rail)*1000,
                max_supported_uF=((.930-V5_FIXED-ldo-edge)*.8*4.55/3.46-start_allowance)*ms*1000/3.46))
    emit("startup",seq)
    check={r["model"]:r["margin930_mA"] for r in seq if r["C_profile"]=="high_uF" and r["t_rise_ms"]==1.
           and not r["sd_early"] and r["gnss"]=="separate"}
    require(check["117"]>0>check["E920"] and check["three-remote"]<0,"one-ms startup controls")
    require(min(r["margin930_mA"] for r in seq if r["model"]=="E920" and r["t_rise_ms"]>=1.5
              and not r["sd_early"] and r["gnss"]=="separate")>0,"qualified charge")
    print("1 ms high-bank startup margin mA incl 10mA uncertainty",check)


def clocks(emit):
    data=[]
    # Qualified MR requests refresh U154's delay. A short reset without
    # dwell confers no assurance. C162 supported drive model is separate.
    for restart,reset,delay in product((1.,4.2,5.,140.,SOCKET_WAIT_MS,560.),(180.,420.),(1.,2.2,2.475,4.,8.597)):
        at_set=restart+1.+delay
        valid=max(at_set+5.,restart+13.78)  # 10.6 nF at 1 uA up to 1.30 V
        data.append(dict(off_ms=restart,U202_timeout_ms=reset,soft_ms=delay,
           full_output_ms=at_set,PG_latest_ms=at_set+5,SS_crossover_limit_ms=restart+13.78,
           earliest_U202_release_ms=restart+reset,spare_before_SD_ms=restart+reset-valid-20.,
           disabled_hold_margin_ms=restart-OFF_MS,socket_wait_margin_ms=restart-SOCKET_WAIT_MS,logic_decay_spare_ms=restart-4.2,
           earliest_write_model_ms=restart+reset+DWELL_MS+WAIT_MS,valid_delay=restart>=SOCKET_WAIT_MS and restart+reset>=valid+20))
    require(any(r["valid_delay"] for r in data) and not all(r["valid_delay"] for r in data),"restart control")
    emit("restart",data)
    # R508 / R509 PG pullup now drives U406.6. Retain the old direct control. Include simultaneous leakage
    # of both open drains, R510 host branch, EN and contamination.
    pg=[]
    for bias,v,draw in product((100.,150.,450.),(0.,.3,3.11605,3.46),(.3,1.,10.,16.55,16.85,18.85,PG_LEAK_UA,100.)):
        # U1402 asserting RESET through R1405 loads PG on release.
        # Count no favorable MR pull in the high case and oppose
        # discharge with 45k plus a held high SENSOR_ENABLE.
        high=(v/(4700*1.033)-draw*1e-6)/(1/(4700*1.033)+1/(22600*.9875)+1/173700)
        drive=1/(4700*.967)+1/45000+1/173700
        low=(v*drive+draw*1e-6)/(drive+1/(22600*1.0125)+1/bias)
        off=(v*drive+draw*1e-6)/(drive+1/(22600*1.0125))
        pg.append(dict(PG_sink_ohm=bias,rail_V=v,leak_uA=draw,high_V=high,low_V=low,
              strong_high_mV=(high-1.65)*1e3,EN09_margin_mV=(high-.90)*1e3,
              low_margin_mV=(.40-low)*1e3,pullup_mA=1000*(v-low)*drive,
              undriven_partial_V=off,off_margin_mV=(.40-off)*1e3,
              MCU75_margin_mV=(high-1.e-6*draw*1033-.75*v)*1000))
    require(all(r["low_margin_mV"]>0 and r["strong_high_mV"]>0 and r["MCU75_margin_mV"]>0 for r in pg
          if r["rail_V"]>3 and r["leak_uA"]<=PG_LEAK_UA and r["PG_sink_ohm"]<=150.),"power good")
    emit("pg",pg)
    # Rising threshold 3.07 × 1.015 × 1.025. Fall uses no hysteresis.
    data=[]
    from switching import divider
    for amps,ripple,e,age in product((.020,.190,.250,.250+PROTECTION_A,.470,.655,.6586,.6586+PROTECTION_A,.7736),(.002,.030,.06),(-1,1),(.001,.002)):
        base=divider(e,age)
        drop=amps*(LINK_MAX+1.393*(.012501902+.029852286))
        sense=base-drop-ripple-.005
        release=3.07*1.015*1.025
        data.append(dict(drift_ppm=age*1.e6,Vref_V=base,current_A=amps,swing_V=ripple,sense_V=sense,
                     acquire_margin_mV=1000*(sense-release),hold_margin_mV=1000*(sense-3.11605)))
    require(min(r["acquire_margin_mV"] for r in data if r["current_A"]<=.250+PROTECTION_A and r["swing_V"]<=.03)>0,
            "enable under allocated startup draw")
    emit("reset",data)

def pulse(emit):
    # Same energy-only sensitivity as E912 crm.py. Include independent
    # source allowance at HS limit and exact exposure at 0.3V.
    data=[]
    for local,card,imax in product((50.,78.,(126.50+EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6),C_MAX,207.682,C_STRESS,312.),
                                  (0.,34.632,34.788,54.632),(1.,2.77095,2.841,2.90,4.41,5.30)):
        r=4.7*1.06+.75+.122+LINK_MAX+.207
        rlo=4.7*.94
        c=local+card
        i=13e-6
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
    # Preserve the failed control with every load behind the complete
    # stack including U801. Physically C155/6/7/179 feed R165 directly.
    nominal=[r for r in data if r["onboard_uF"]<=C_STRESS and r["sd_uF"]<=35]
    require(min(r["freewheel_spare_us"] for r in nominal)<0 and
            min(r["energy_only_spare_us"] for r in nominal)<0,"energy separation")
    emit("pulse",data)
    shunt(emit)
    from recovery import paired
    paired(emit,data)
    print("R165 lumped all-path miss us",min(r["freewheel_spare_us"] for r in nominal),
          "max energy mJ",max(r["total_mJ"] for r in nominal))


def envelope(c0,cb,cs,rs,rb,rd,up):
    # With the SD switch stuck on, the linear network is cooperative.
    # w exp(-t/tau) is a voltage supersolution when G w >= C w/tau.
    # Approximate the slowest mode by positive iteration, then compute
    # a conservative tau directly from G w. No eigenvalue assumption.
    w=[1.,1.,1.]
    for _ in range(12):
        path=rs*(c0+cb*w[1]+cs*w[2])
        bus=path+rb*(cb*w[1]+cs*w[2])
        w=[1.,bus/path,(bus+rd*cs*w[2])/path]
    w0,w1,w2=w
    i1=(w1-w0)/rb
    i2=(w2-w1)/rd
    flux=(w0/rs-i1,i1-i2,i2)
    c=(c0,cb,cs)
    require(min(flux)>0 and min(w)>=1.,"passive discharge mode")
    tau=max(ci*wi/ii for ci,wi,ii in zip(c,w,flux))*1.000001
    check=min(ii-ci*wi/tau for ci,wi,ii in zip(c,w,flux))
    require(check>0.,"differential bound")
    # Maximum injection is simultaneous, but do not assign more than
    # the full system allocation to any one node. Inject jointly at
    # the furthest node for the stationary transfer bound.
    final=(rs+rb+rd)*up
    duration=tau*log(3.46*w2/(.30-final))
    return tau,w1,w2,check,final,duration


def shunt(emit):
    out=[]
    for name,bound in (("single-4R70",4.7*1.06+.75+.122),("single-2R20",2.20*1.12+.75+.122),
                          ("two-4R70",SHUNT_HIGH),("two-life",.5*4.7*1.12+.75+.122)):
      for source,remote,sd,il,t,off,ua,db,dc in product(
              (137.436,),(95.02,110.),(34.788,54.788),(2.90,4.41,5.3),
              (8.16,),(150.,200.),(13.,50.),(.044,.100),(.02,.06)):
        tau,b,c,delta,eq,dt=envelope(source,remote,sd,bound,LINK_MAX+db,.207+dc,ua*1.e-6)
        free=t*il/.30
        total=dt+off+.10+free
        good=remote<=95.02 and sd<=34.788 and off<=150. and ua<=13. and db<=.044 and dc<=.02
        out.append(dict(required=good and name=="two-4R70",boundary=good,topology=name,shunt_ohm=bound,source_uF=source,remote_uF=remote,sd_uF=sd,
              charge_uF=source+remote,IL_A=il,L_uH=t,strong_us=off,leak_uA=ua,
              bus_route_mOhm=1000*db,sd_route_mOhm=1000*dc,ratio_bus=b,ratio_card=c,
              differential_spare_A=delta,tau_us=tau,terminal_V=eq,freewheel_us=free,
              crossing_us=total,spare_us=4200.-total))
    require(min(r["spare_us"] for r in out if r["required"])>0 and
            min(r["spare_us"] for r in out)<0,"three-node release")
    emit("shunt",out)
    print("Three-node conditional R165 spare us",min(r["spare_us"] for r in out if r["required"]))


def discharge(emit,spice,write):
    # Time 0 = commanded shutdown. No credit for shunt before the
    # allotted 150 us plus 145 us freewheel exposure. Independent branch
    # state and time-varying backfeed can outlast active gate support.
    variants=[
        # profile, R to logic, clamp, on until, Rbleed, precharge, injection, card uF
        ("isolated",1e12,0.,.0,1063.125,3.46,13.,34.788),
        ("pullups",4835.,.0,.0,1063.125,3.46,13.,34.788),
        ("pullups-silicon",4835.,.25,.0,1063.125,3.46,13.,34.788),
        ("internal-pulls",2417.5,.0,.0,1063.125,3.46,13.,34.788),
        ("active-card",50.,.25,.0,1063.125,3.46,13.,34.788),
        ("sd-off",1e12,.0,.0,1063.125,0.,13.,34.788),
        ("prebias",4835.,.0,.0,1063.125,1.5,13.,34.788),
        ("prior-body",1.,.55,.0,1.e12,3.46,13.,34.788),
        ("no-bleed",4835.,.0,.0,1.e12,3.46,13.,34.788),
        ("still-on",4835.,.0,4.2,1063.125,3.46,13.,34.788),
        ("opens-early",4835.,.0,.4,1063.125,3.46,13.,34.788),
        ("opens-late",4835.,.0,2.,1063.125,3.46,13.,34.788),
        ("short-drive",4835.,.0,.0,1063.125,3.46,13.,34.788),
        ("external-500u",4835.,.0,.0,1063.125,3.46,500.,34.788),
        ("extra20u",4835.,.0,.0,1063.125,3.46,13.,54.788),
        ("passive-330",4835.,.0,.0,340.89,3.46,13.,34.788)]
    variants.extend([("opens-"+str(t),4835.,.0,t,1063.125,3.46,13.,34.788)
                     for t in (.003,.010,.020,.050,.1,.3,.6,1.,2.5,4.,4.21)])
    lines=["E920 logic and SD independent discharge with a conservative freewheel wait",
           ".options method=gear reltol=.00002 abstol=1e-11"]
    cases=[]
    names=[]
    nominal=list(product((50.,78.,C_MAX,207.682,C_STRESS),variants))
    pair=[(SHUNT_HIGH,"two-4R70",local,rec) for local,rec in nominal]
    for bound,hardware in ((5.854,"single-4R70"),(3.336,"single-2R20"),(3.504,"two-life")):
        pair.extend((bound,hardware,local,rec) for local,rec in nominal
                    if local in (50.,C_STRESS) and rec[0] in ("internal-pulls","isolated","still-on","opens-late"))
    for bound,hardware,local,rec in pair:
        j=len(cases)
        label,r,threshold,on,bleed,init,ua,cap=rec
        t=1. if label=="short-drive" else 4.2
        # The full current stress waits 150 us + 145 us for demagnetization.
        # Local capacitor bank is electrically ahead of R153 and R177.
        near=min(137.436,local*.5) if local<120 else local-95.02
        # Output of Bpin points into logic. Bdrv is a bilateral enabled
        # channel. No credit for active reverse cutoff while ON is high.
        lines.extend([f"Cl{j} a{j} 0 {near}u IC=3.46",
          f"Cb{j} l{j} 0 {local-near}u IC=3.46",f"Rb{j} a{j} l{j} {LINK_MAX+.044}",
          f"Cs{j} s{j} 0 {cap}u IC={init}",
          f"R154x{j} l{j} 0 1033",f"R809x{j} s{j} 0 {bleed}",
          f"Vg{j} g{j} 0 PWL(0 0 .295m 0 .2951m 1 {t}m 1 {t+.0001}m 0)",
          f"Vsw{j} w{j} 0 PWL(0 {int(on>0)} {on+.00001}m {int(on>0)} {on+.00011}m 0)",
          f"Bdump{j} a{j} 0 I=v(g{j})*v(a{j})/{bound:.6f}",
          f"Bpin{j} s{j} l{j} I=max(0,v(s{j})-v(l{j})-{threshold})/{r}",
          f"Bdrv{j} s{j} l{j} I=v(w{j})*(v(s{j})-v(l{j}))/.227",
          f"Ileak{j} 0 l{j} {ua}u",
          f"Bx{j} x{j} 0 V=max(0,v(s{j})-v(l{j})-{threshold})/{r}",
          f"Bworst{j} y{j} 0 V=max(v(a{j}),v(l{j}))",
          f".meas tran end{j} FIND v(y{j}) AT=4.2m",
          f".meas tran worst{j} MAX v(y{j}) FROM=4.2m TO=560m",
          f".meas tran sd{j} FIND v(s{j}) AT=4.2m",
          f".meas tran sdr{j} FIND v(s{j}) AT=140m",
          f".meas tran rebound{j} MAX v(s{j}) FROM=140m TO=560m",
          f".meas tran high{j} MAX v(x{j}) FROM=0 TO=140m",
          f".meas tran rest{j} MAX v(y{j}) FROM=140m TO=560m",
          f".meas tran premature{j} MAX v(y{j}) FROM=80m TO=560m",
          f".meas tran latearm{j} MAX v(y{j}) FROM=130m TO=560m",
          f".meas tran arm{j} MAX v(y{j}) FROM=150m TO=560m",
          f".meas tran rapid{j} FIND v(l{j}) AT=1m",
          f".meas tran late{j} FIND v(l{j}) AT=5m"])
        cases.append(dict(topology=hardware,shunt_max_ohm=bound,case=label,local_uF=local,source_uF=near,bus_uF=local-near,card_uF=cap,series_ohm=r,clamp_V=threshold,
                  channel_ms=on,sd_bleed_ohm=bleed,sd_start_V=init,external_uA=ua,gate_end_ms=t))
        names.extend(k+str(j) for k in ("end","worst","sd","sdr","rebound","high","rest","premature","latearm","arm","rapid","late"))
    deck="\n".join(lines+[".tran 10u 560.001m 0 10u uic",".end",""])
    readings=integration("shutdown",deck,names,spice,write)
    if readings:
        for j,row in enumerate(cases):
            def get(k):
                return readings[k+str(j)]
            row.update(logic80_max_V=get("premature"),logic130_max_V=get("latearm"),
                       restart_margin_mV=1000*(.10-get("rest")),logic140_max_V=get("rest"),logic150_max_V=get("arm"),logic1_V=get("rapid"),logic4p2_V=get("end"),logic5_V=get("late"),logic_max_V=get("worst"),
                       SD4p2_V=get("sd"),SD140_V=get("sdr"),SD140_to560max_V=get("rebound"),IO_max_mA=get("high")*1000,
                       logic_margin_mV=1000*(.30-get("worst")),SD4p2_margin_mV=1000*(.30-get("sd")),
                       SD140_margin_mV=1000*(.30-max(get("sdr"),get("rebound"))))
        emit("shutdown",cases)
        good=[r for r in cases if r["topology"]=="two-4R70" and (r["case"] in ("isolated","pullups","prebias","still-on","internal-pulls","pullups-silicon") or r["case"].startswith("opens-"))]
        require(min(r["logic_margin_mV"] for r in good)>0 and min(r["SD140_margin_mV"] for r in good)>0,
                "functional off interval")
        require(min(r["restart_margin_mV"] for r in good)>0 and
                max(r["logic80_max_V"] for r in good)>.1 and
                max(r["logic140_max_V"] for r in cases if r["topology"]=="single-4R70")>.1,
                "prebias/early reset tests")
        print("Logic worst residual at re-arm",max(r["logic140_max_V"] for r in good))
        require(min(r["logic_margin_mV"] for r in cases)<0 and min(r["SD140_margin_mV"] for r in cases)<0,
                "shutdown negative controls")
        print("R165 nominal and pullup cases logic margin mV",min(r["logic_margin_mV"] for r in good),
              "SD 140 margin mV",min(r["SD140_margin_mV"] for r in good))
    else:
        # A non-SPICE invocation only recomputes deck and deterministic
        # envelopes. Emitted solver samples require --spice to compare.
        print("Use --spice to regenerate or compare shutdown-HOLD.csv")

def sd_power(emit):
    # Direct 1.05 k discharge has an independent supply-off path. Powered
    # load release must not re-enable U801 or parasitically feed C803.
    cases=[]
    for c,r,dwell,source in product((12.,22.1,34.632,34.788,54.632),(340.89,1063.125,1067.),
                (4.2,100.,140.,SOCKET_WAIT_MS,500.),(0.,13.,200.,320.)):
        eq=r*source*1e-6
        v=eq+(3.46-eq)*exp(-dwell*1e3/(r*c))
        time=r*c*.001*log((3.46-eq)/(.30-eq)) if eq<.30 else ""
        cases.append(dict(rail_uF=c,resistance_ohm=r,off_ms=dwell,feed_uA=source,
              time_to300_ms=time,voltage_V=v,margin_mV=(.30-v)*1000,high_current_mA=3460/r))
    emit("sd-off",cases)
    require(all(r["margin_mV"]>0 for r in cases if r["rail_uF"]<=34.788 and r["feed_uA"]<=13
            and r["off_ms"]>=140.) and any(r["margin_mV"]<0 for r in cases if r["off_ms"]>=140.),"SD guard")
    inrush=[]
    for (chip,nom),factor,c,multiple,wait in product((("TPS22917",1000.),("TPS22917",2200.),
              ("TPS22917",2400.),("TPS22917",2500.),("TPS22917",6600.),
              ("TPS22917",9400.)),(.94,.98,1.,1.02,1.06),(12.,22.1,34.632,34.788,54.632),
              (.5,1.,2.),(20.,65.,90.,WAIT_MS)):
        ct=nom*factor
        rise,delay=(1.6,3.8) if chip=="TPS22917" else (.96,2.)
        edge=ct*rise*multiple
        # 10-90% ramp conservatively scaled to 0-100%. Explicitly
        # evaluate a 240mA CPU and all 230mA auxiliary consumers.
        rush=c*3.46/edge
        # Include R816 + R817 socket sensing in addition to the R809 bleed.
        bleed=.000050+3.46*(1./(1050*.9875)+1./(40200*.989875+10000*.99765-.19)) if chip=="TPS22917" else 0.
        require(bleed<=.0036,"combined switched load")
        rest=.240+.230+bleed+.005+PROTECTION_A
        a=V5_FULL+(rest+rush)*3.46/(.8*4.55)
        b=V5_FULL+(rest+rush+.180)*3.46/(.8*4.55)
        inrush.append(dict(switch=chip,nominal_pF=nom,CT_factor=factor,CT_pF=ct,C_SD_uF=c,rate_multiplier=multiple,wait_ms=wait,
                t90_us=delay*ct*multiple,t10_to90_us=edge,settle_spare_ms=wait-delay*ct*multiple*.001,
                charge_mA=1000*rush,normal_mA=a*1e3,spare_mA=1000*(.93-a),
                plus_180mA_margin_mA=1000*(.93-b)))
    fitted=[r for r in inrush if r["switch"]=="TPS22917" and r["nominal_pF"]==CT_PF
            and 1-CT_TOL<=r["CT_factor"]<=1+CT_TOL and r["wait_ms"]==WAIT_MS and r["C_SD_uF"]<=34.788]
    require(fitted and min(r["settle_spare_ms"] for r in fitted)>0 and
            min(r["plus_180mA_margin_mA"] for r in fitted)>0,"SD start")
    print("Steady transfer arithmetic SD start",min(r["plus_180mA_margin_mA"] for r in fitted),
          "mA, 90% time margin",min(r["settle_spare_ms"] for r in fitted),"ms")
    emit("sd-start",inrush)
    require(any(r["plus_180mA_margin_mA"]<0 for r in inrush if r["switch"]=="TPS22917"),"overlap control")
    # C802 is referenced to VIN for TPS22917. The SD bleed must not be
    # tied to QOD. R808 and R810 are independent 53.6k and 7.68k pulldowns. Reject stray MCU
    # and fixture pull-ups exceeding this independent off-state budget.
    guard=[]
    for vin,leak,drive in product((0.,.30,3.,3.46),(.01,1.,3.,4.,10.),(0.,.05)):
        off=drive+leak*.01033
        guard.append(dict(input_V=vin,unwanted_uA=leak,offset_V=drive,floating_ON_V=off,
                     off_margin_mV=(.35-off)*1000,logic_high_assumption_V=vin*.75,
                     high_margin_mV=(vin*.75-1.)*1000,R808_mA=vin/(53.6*.9875),R810_mA=vin/(7.68*.9875),R811_veto_mA=vin/(4.53*.9875),
                     R810_prior_mA=vin/(7.15*.9875),R811_prior_mA=vin/(4.7*.967),
                     fitted_ON_V=drive+leak*.00759375))
    emit("sd-control",guard)


def power(emit,spice,write):
    capacitance(emit)
    integrated(emit)
    clocks(emit)
    initial(emit)
    transactions(emit)
    installed(emit)
    pulse(emit)
    sd_power(emit)
    discharge(emit,spice,write)

def initial(emit):
    # Prebias test independent of any assumed sink capability. The only
    # unconditional path taken here is R154 on +3V3. Prebias retained
    # after a failed dump is explicitly ineligible even if FPWM might
    # later remove it. 3.46 V forbidden startup is a stress stimulus.
    from switching import divider
    data=[]
    for start,delay,cap,load,edge,age in product((.0,.10,.11,.30,1.5,3.1,3.46),
             (1.,5.,140.),(50.,78.,C_MAX,C_STRESS),(.0,.250+PROTECTION_A),(1.,2.2,2.475,4.,8.597),(.001,.002)):
        q=1e-6*11
        r=1033.
        target=divider(-1,age)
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
        ripple=(5.1-top)*top/(5.1*.385*4.352)
        peak=amps+.5*ripple
        # A buck cannot instantaneously clear this IL on load release.
        # Propose voltage guard from conversion of all magnetic energy
        # to local C (zero loss, no further sourcing).
        store=25. if cap==50 else 40. if cap==78. else 53.
        kick=(divider(1,age)**2+coil*peak*peak/store)**.5
        data.append(dict(drift_ppm=age*1.e6,prebias_V=start,wait_ms=delay,local_uF=cap,startup_load_A=load,soft_ms=edge,
             residual_V=initial,meets_off=initial<=.30 and delay>=140.,restart=initial<=.10 and delay>=140.,model_takeover_ms=t1 if not over else "",
             passive_overrun_mV=over*1000,acquire_floor_mV=1000*(target-.03-.005-load*.167-3.07*1.015*1.025),
             ideal_peak_A=peak,IL_margin_A=2.90-peak,no_more_energy_peak_V=kick,
             energy_only_spare_mV=(3.46-kick)*1000))
    require(any(r["passive_overrun_mV"]>0 for r in data) and
            all(r["acquire_floor_mV"]>0 for r in data if r["meets_off"]),"prebias challenge")
    emit("prebias",data)
