"""R175 planning limits and heat budgets. No assumption of a specified RT spread."""
from itertools import product
from math import sqrt
from limits import FMIN, FMAX, FSW_KHZ, PROTECTION_A, R175_K
from report import require


def assess(emit):
    rt=[]
    for pct,delta,osc in product((.001,.001+.003125,.001+.003125+.005,.033),
                    (-1,1),(-.25,-.175,-.10,0.,.10,.175,.25)):
        ohm=1000.*R175_K*(1+delta*pct)
        f=15770.e3*(1.+osc)/ohm
        rt.append(dict(total_Rt_error_ppm=delta*pct*1.e6,R175_ohm=ohm,
             osc_error_fraction=osc,kHz=f,lower_kHz=f-FMIN,upper_kHz=FMAX-f,
             RT_power5p8V_mW=5.8**2*1e3/ohm,at125_mW=100.*(155.-125.)/85.,
             qualified_if_measured=FMIN<=f<=FMAX))
    fit=[d for d in rt if abs(d["osc_error_fraction"])<=.175]
    require(all(d["qualified_if_measured"] and d["RT_power5p8V_mW"]<d["at125_mW"] for d in fit)
            and any(not d["qualified_if_measured"] for d in rt),"RT range/gate")
    emit("rt-budget",rt)
    print("RT characteristic screen kHz",min(x["kHz"] for x in fit),max(x["kHz"] for x in fit))
    # Simultaneous on/off slopes incl. DCR and 2x silicon resistance.
    # Extrapolate copper heating and switching transition loss, then
    # invert the thermal and 80% load-efficiency requirements. Keep
    # a separate allowance for gate charge, recovery and core losses.
    rows=[]
    active=.6586+PROTECTION_A
    for t,f,vin,L,I in product((-40,25,125),(400.,FMIN,FSW_KHZ,FMAX),
                 (4.55,4.67,4.90,5.,5.10),(4.352,5.44,6.8,8.16),
                 (.020+PROTECTION_A,active,.99)):
        dcr,m={-40:(.015,.9),25:(.023,1.),125:(.0410935,2.)}[t]
        vout=3.3547
        on=vin-vout-(m*.093+dcr)*I
        off=vout+(m*.061+dcr)*I
        duty=off/(on+off)
        di=duty*on*1.e3/(f*L)
        irms2=I**2+di**2/12.
        loss=irms2*m*(duty*.093+(1-duty)*.061)
        coil=irms2*dcr
        peak=I+.5*di
        switching=.5*vin*peak*40.e-9*f*1000.
        total=loss+switching+coil
        prevent=.25*I*vout
        rows.append(dict(copper_C=t,f_kHz=f,Vin_V=vin,L_uH=L,dc_A=I,D=duty,
                ripple_A=di,nominal_10pct_mA=1000*(di-.25),min_TI_L_uH=.42*vout*1000/f,
                RMS_A=sqrt(irms2),peak_A=peak,min_A=I-di/2.,peak_spare_A=3.18-peak,
                valley_spare_A=.75+I-di/2.,on_spare_ns=duty*1e6/f-75.,
                off_spare_ns=(1-duty)*1.e6/f-100.,coil_dc_mW=coil*1e3,
                switches_mW=loss*1e3,transition40ns_mW=switching*1e3,
                remaining_eta80_mW=(prevent-total)*1e3,
                other_max_nJ_per_cycle=(prevent-total)*1e6/f))
    emit("rt-ripple",rows)
    nominal=next(x for x in rows if x["copper_C"]==25 and x["f_kHz"]==FSW_KHZ
              and x["L_uH"]==6.8 and x["Vin_V"]==5. and x["dc_A"]==active)
    require(nominal["nominal_10pct_mA"]>0 and any(x["nominal_10pct_mA"]<0 for x in rows)
        and all(min(x[k] for k in ("on_spare_ns","off_spare_ns","peak_spare_A","valley_spare_A"))>0
                for x in rows),"oscillator stresses")
    print("Nominal ripple mA",nominal["ripple_A"]*1000)
    thermal=[]
    for vin,f,rate,ns,theta,ambient in product((4.55,5.10),(400.,FMIN,FSW_KHZ,FMAX),
                 (0.,100.,400.,800.),(10.,40.,80.),(30.,60.,100.),(60.,)):
        edge=max((d for d in rows if d["Vin_V"]==vin and d["f_kHz"]==f
                  and d["dc_A"]==active),key=lambda x:x["switches_mW"]+
                    x["transition40ns_mW"]*ns/40.+x["coil_dc_mW"])
        fixed=edge["coil_dc_mW"]+edge["switches_mW"]
        a=edge["transition40ns_mW"]*ns/40.
        b=rate*f/1000.
        loss=(fixed+a+b)/1000.
        # Assign magnetic and all unspecified losses to the local heat source.
        est=ambient+theta*loss
        eta=active*3.3547/(active*3.3547+loss)
        thermal.append(dict(f_kHz=f,Vin_V=vin,ambient_C=ambient,local_K_per_W=theta,
               total_edge_ns=ns,added_nJ_cycle=rate,conduction_mW=fixed,transition_mW=a,
               additional_mW=b,assumed_total_W=loss,estimate_C=est,estimated_efficiency=eta,
               eta80_reserve_pp=(eta-.8)*100,case105_proxy_K=105-est,junction125_proxy_K=125-est,
               case_K_W_max=(105-ambient)/loss,junction_K_W_max=(125-ambient)/loss))
    emit("rt-thermal",thermal)
    fit=[r for r in thermal if r["f_kHz"]>=FMIN and r["added_nJ_cycle"]==100.
                   and r["total_edge_ns"]==40. and r["local_K_per_W"]==60.]
    require(min(min(d["case105_proxy_K"],d["eta80_reserve_pp"]) for d in fit)>0 and
            min(d["junction125_proxy_K"] for d in thermal)<0 and
            min(d["eta80_reserve_pp"] for d in thermal)<0,"thermal and efficiency controls")
    print("Thermal sensitivity case105 K and idealized efficiency",min(d["case105_proxy_K"] for d in fit),
          min(d["estimated_efficiency"] for d in fit))
