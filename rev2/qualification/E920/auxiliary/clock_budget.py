"""Independent RT, loss, temperature and efficiency sensitivity for TPS57112C-Q1."""
from itertools import product
from math import sqrt
from limits import FMIN,FMAX,FSW_KHZ,PROTECTION_A,R175_K
from report import require
from switching import divider


def assess(emit):
    # Yageo RT series rev 17. Six separate .5% + .05 ohm exposures.
    # Sum independently and include contact, temperature and initial limits.
    installed=[]
    for rt,n,span in product((16500.,19100.,180000.,232000.),(0,1,2,4,5,6,7),(65.,100.,125.)):
        drift=.001+span*25.e-6+n*(.005+.05/rt)+.05/rt
        installed.append(dict(R_ohm=rt,count=n,span_K=span,drift_ppm=drift*1.e6,
                   min_ohm=rt*(1-drift),max_ohm=rt*(1+drift),
                   installed33_spare_ppm=(.033-drift)*1e6,installed35_spare_ppm=(.035-drift)*1e6))
    emit("rt-life",installed)
    require(min(d["installed35_spare_ppm"] for d in installed if d["count"]<=6)>0 and
            min(d["installed33_spare_ppm"] for d in installed if d["count"]==6)<0 and
            min(d["installed35_spare_ppm"] for d in installed)<0,"RT exposure stack")
    # The data-sheet range applies to exactly 400k. Eq 9 at 400k gives
    # only 447.08 kHz, versus 500 kHz in the table. Carry both centers,
    # plus a straight inverse extrapolation. No guarantee at another RT.
    rt=[]
    for resistor,delta,error,osc,jitter in product((232.,400.),(-1,1),(.001,.004125,.009125,.033,.035,.05),
                       (.8,1.,1.2),(-.02,-.01,0.,.01,.02)):
        r=resistor*(1.+delta*error)
        for model,typ in (("Eq9",131904./r**.9492),("anchor",500.*(400./r)**.9492),
                     ("inverse",500.*400./r)):
            center=typ*osc
            f=center*(1.+jitter)
            selected=resistor==R175_K and error<=.035 and abs(jitter)<=.01
            rt.append(dict(model=model,trial=resistor,RT_kOhm=r,error_ppm=1.e6*delta*error,
                 osc_factor=osc,modulation=jitter,center_kHz=center,edge_kHz=f,
                 lower_spare_kHz=f-FMIN,upper_spare_kHz=FMAX-f,selected=selected,
                 within_simulation=FMIN<=f<=FMAX,mean_within_station=580.<=center<=1075.,
                 RT_power6V_mW=36./r,at125_mW=125.*30./85.))
    fit=[d for d in rt if d["selected"]]
    require(all(d["within_simulation"] and d["mean_within_station"] and
            d["at125_mW"]>d["RT_power6V_mW"] for d in fit) and
            any(not d["within_simulation"] for d in rt),"RT envelope")
    emit("rt-budget",rt)
    print("RT screen kHz",min(x["edge_kHz"] for x in fit),max(x["edge_kHz"] for x in fit))
    # Section 8.2.2.9. Replace DC with RMS current for switch conduction,
    # take the maximum of both switch resistances at temperature, include
    # gate charge, dead time and quiescent current. Keep both the data-sheet
    # DC approximation and peak-current commutation sensitivity.
    rows=[]
    active=.6586+PROTECTION_A
    for t,f,vin,L,sign,current,age in product((-40,25,125),(385.,400.,FMIN,FSW_KHZ,625.,1075.,FMAX),
                 (4.55,4.67,4.90,5.,5.10),(4.352,5.44,6.8,8.16),(-1,0,1),
                 (.004,.020,.020+PROTECTION_A,.068+.003,.253,active,.6626,.718,.99),(.001,.002)):
        dcr,hs,ls={-40:(.015,.012,.013),25:(.023,.012,.013),125:(.0410935,.030,.030)}[t]
        vout=divider(sign,age)
        on=vin-vout-(hs+dcr)*current
        off=vout+(ls+dcr)*current
        duty=off/(on+off)
        di=duty*on*1.e3/(f*L)
        irms2=current**2+di**2/12.
        loss=irms2*(duty*hs+(1-duty)*ls)
        coil=irms2*dcr
        peak=current+.5*di
        formula=loss+f*.000001*(current*(.7*60.+.5*vin*8.)+vin*4.)+vin*.000515
        # For reverse valleys use |IL|max during both switching and dead
        # time. Worst nominal 750 uA spec is at 25 C. Stress 1.5 mA.
        core=loss+coil+vin*.0015+f*.000001*(peak*.7*60.+4.*vin)
        sw=.5*vin*peak*40.e-6*f
        # Conversion efficiency excludes downstream series resistors.
        # DC power is defined at the 3V3_SOURCE node in the Y model.
        total=core+sw+.0001*f
        budget=.25*current*vout
        rows.append(dict(drift_ppm=age*1e6,copper_C=t,f_kHz=f,Vin_V=vin,Vout_V=vout,L_uH=L,dc_A=current,D=duty,
                ripple_A=di,ripple_vs_2A=di*.5,RMS_A=sqrt(irms2),peak_A=peak,min_A=current-di/2.,
                peak_spare_A=2.9-peak,valley_spare_A=.75+current-di/2.,on_spare_ns=duty*1e6/f-135.,
                off_spare_ns=(1-duty)*1.e6/f-100.,coil_dc_mW=coil*1e3,switches_mW=loss*1e3,
                IC_estimate_mW=formula*1e3,all_but_edge_and_extra_mW=core*1e3,
                transition40ns_mW=sw*1e3,loss_plus100nJ_mW=total*1e3,
                remaining_eta80_mW=(budget-total)*1e3,other_max_nJ_per_cycle=(budget-core-sw)*1e6/f,
                incremental_Y_at80_mA=1e3*(total-budget)/vin))
    # Keep all corner calculations reproducible, with the most adverse
    # row per endpoint in the report. Per-load charge and peak ripple use
    # different corners. This also avoids a large redundant flat table.
    slim=[]
    for f,load in sorted(set((r["f_kHz"],r["dc_A"]) for r in rows)):
        same=[r for r in rows if r["f_kHz"]==f and r["dc_A"]==load]
        for name,agg in (("ripple_A",max),("peak_A",max),("min_A",min),
                ("on_spare_ns",min),("off_spare_ns",min),("IC_estimate_mW",max),
                ("remaining_eta80_mW",min),("incremental_Y_at80_mA",max)):
            slim.append(dict(extreme=name,cases=len(same),**agg(same,key=lambda r:r[name])))
    emit("rt-ripple",slim)
    for current,allowance in ((.004,35.),(.020,35.),(.071,23.)):
        require(max(r["incremental_Y_at80_mA"] for r in rows if abs(r["dc_A"]-current)<1e-8)
            <allowance,"Y surcharge")
    rated=[r for r in rows if r["dc_A"]>=.253]
    require(all(min(x[k] for k in ("on_spare_ns","off_spare_ns","peak_spare_A","valley_spare_A"))>0
                for x in rows) and all(x["remaining_eta80_mW"]>0 for x in rated),"clock stresses")
    print("Worst ripple A",max(q["ripple_A"] for q in rows),"Y surcharge mA",
          max(q["incremental_Y_at80_mA"] for q in rows))
    thermal=[]
    for vin,f,extra,edge,theta,ambient in product((4.55,5.10),(385.,400.,FMIN,FSW_KHZ,625.,FMAX),
                   (0.,100.,400.,800.),(8.,40.,80.),(43.8,60.,100.),(60.,)):
        r=max((d for d in rows if d["Vin_V"]==vin and d["f_kHz"]==f and d["dc_A"]==active),
                key=lambda x:x["all_but_edge_and_extra_mW"]+x["transition40ns_mW"]*edge/40.)
        fixed=r["all_but_edge_and_extra_mW"]
        a=r["transition40ns_mW"]*edge/40.
        b=extra*f/1000.
        loss=(fixed+a+b)/1000.
        # Assign magnetic and all unspecified losses to the local heat source.
        estimated=ambient+theta*loss
        eta=active*r["Vout_V"]/(active*r["Vout_V"]+loss)
        thermal.append(dict(f_kHz=f,Vin_V=vin,ambient_C=ambient,local_K_per_W=theta,
               total_edge_ns=edge,added_nJ_cycle=extra,conduction_gate_dead_Iq_mW=fixed,transition_mW=a,
               additional_mW=b,assumed_total_W=loss,estimate_C=estimated,estimated_efficiency=eta,
               eta80_reserve_pp=(eta-.8)*100,case105_proxy_K=105-estimated,junction125_proxy_K=125-estimated,
               case_K_W_max=(105-ambient)/loss,junction_K_W_max=(125-ambient)/loss))
    emit("rt-thermal",thermal)
    fit=[r for r in thermal if r["added_nJ_cycle"]==100. and r["total_edge_ns"]==40. and r["local_K_per_W"]==60.]
    require(min(min(d["case105_proxy_K"],d["eta80_reserve_pp"]) for d in fit)>0 and
            min(d["junction125_proxy_K"] for d in thermal)<0 and
            min(d["eta80_reserve_pp"] for d in thermal)<0,"thermal and efficiency controls")
    print("Thermal sensitivity case105 K and efficiency",min(d["case105_proxy_K"] for d in fit),
          min(d["estimated_efficiency"] for d in fit))
