"""Combine U804 static and pulse errors with the routed card timing screen."""
import csv
from itertools import product
from math import exp,log
from check import BASE,require
from phases import times


def read(key):
    with (BASE/(key+"-HOLD.csv")).open() as stream:
        return list(csv.DictReader(stream))


def divider(emit):
    pairs=read("parallel")
    def ct(net,other):
        return sum(float(r["image_proxy_pF"]) for r in pairs if r["net"]==net and r["neighbor"]==other)
    vr=ct("SD_REF","SD_BUS_ON")+ct("SD_REF","CORE_RAILS_GOOD")
    monitor=max(ct("SD_REF","INPUT_MON"),ct("INPUT_MON","SD_REF"))
    hv=ct("INPUT_MON","5V_VIN")
    require(vr>0 and monitor>0 and hv>=0,"crosstalk inventory")
    with (BASE.parent/"auxiliary/ground-veto-HOLD.csv").open() as stream:
        max_ground=max(abs(float(row[k])) for row in csv.DictReader(stream)
                       for k in ("warning_diff_mV","veto_diff_mV"))
    def impedance(a,b,z):
        high=(a-10000)*(1+z*.003125)+10000*(1+z*.00235)+z*.20
        return 1./(1./high+1./(b*(1+z*.00235)+z*.05))
    # Oppose two reference inputs and a signal input. Include a
    # simultaneous full transition on BOTH open-drain outputs. That can
    # occur during clearing, even though both are usually static at trip.
    ref=impedance(43200.,10000.,1)
    inn=9250.
    lo=impedance(43200.,10000.,-1)
    hi=ref
    combined=[]
    for ceramic,other,cmrr,leak,scale,extra in product((0.,68.,150.,220.,470.,560.,1000.),
                  (5.,10.,25.,50.),(50.,60.),(2.,20.),(1.,2.,4.),(0.,.005,.020,.100)):
        denominator=ceramic*.95+other
        rch=1.e-6*((ceramic*1.05+other)*hi+1.5*15450.)
        rcl=1.e-6*denominator*lo
        # Extra mutual capacitance challenges package and pad fields.
        # Bound the additional perturbation at INPUT_MON by the entire
        # 3.11605 to 3.46 V reference span, 70 mV VIN ripple and a
        # .25 V/us ramp. Treat its input capacitance as only 5 pF.
        c=scale*vr+extra
        cf=scale*monitor
        direct=3460.*c/(denominator+c)
        reflected=70.*cf/(denominator+cf)
        monitor_step=70.*cf/(5.+cf)+70.*scale*hv/(5.+scale*hv)
        slope=scale*inn*(.25*hv+.25/11.9*monitor)*.001
        vos=2.
        # Cross both published CMRR endpoints even at 3.3 V, and use
        # 80 dB open-drain PSRR over the full distance to 5 V.
        common=670.*10.**(-cmrr/20.)
        supply=.19
        bias=(2.*ref+inn)*leak*1e-6
        static=vos+common+supply+bias+max_ground
        mid=mid_effect(ct,scale,70.)
        pulse=direct+reflected+monitor_step+slope+mid
        reserve=5.-static-pulse
        allowed=5.-static-reflected-monitor_step-slope-mid
        extra_max=denominator*allowed/(3460.-allowed)-scale*vr if allowed>=0 else -1.
        selected=ceramic==470. and other<=25. and leak<=2. and scale<=2. and extra==0.
        # At start, a rising reference starts low. Bound marker error at
        # the end of the independent 20ms rail qualification interval.
        settle=rch*log(670./.001)
        combined.append(dict(selected=selected,C0G_pF=ceramic,parasitic_pF=other,CMRR_dB=cmrr,
            each_bias_nA=leak,geometry_factor=scale,extra_mutual_pF=extra,ref_out_proxy_pF=vr,
            ref_monitor_proxy_pF=monitor,HV_proxy_pF=hv,offset_mV=vos,common_mV=common,
            PSRR_mV=supply,pin_mV=bias,ground_mV=max_ground,static_mV=static,
            outputs_mV=direct,monitor_70mV_kick_mV=reflected+monitor_step,slew_mV=slope,
            midpoint_mV=mid,combined_mV=static+pulse,spare_mV=reserve,extra_mutual_limit_fF=extra_max*1.e3,
            tau_lo_us=rcl,tau_hi_us=rch,to_1uV_us=settle,qualified_us=20000.-settle))
    emit("reference-budget",combined)
    fit=[r for r in combined if r["selected"]]
    require(min(r["tau_lo_us"] for r in fit)>=3.60 and max(r["tau_hi_us"] for r in fit)<=4.25,
            "reference lag bounds")
    print("Shared threshold conditional spare mV",min(r["spare_mV"] for r in fit),
            "extra fF",min(r["extra_mutual_limit_fF"] for r in fit))
    require(min(r["spare_mV"] for r in fit)>0 and
            min(r["spare_mV"] for r in combined if r["C0G_pF"]==0.)<0 and
            min(r["spare_mV"] for r in combined if r["C0G_pF"]==150.)<0,"reference kick stresses")


def aperture(emit):
    loads=read("loads")
    data=[]
    def edges(cap,slow):
        vec=[times(v,drop,cap,slow,r,"clk") for v,r,drop in
             product((3.11605,3.46),(10.,50.),(0.,.05))]
        return min(x[0] for x in vec),max(x[1] for x in vec)
    for key,which,card,clk_ma,skew in product(("SD_CMD","SD_DAT0"),(0,1,2,3),
            (0.,5.,10.,15.),(15.,20.,25.),(2.,5.)):
        def total(net):
            cs=[float(r["total_pF"]) for r in loads if r["nets"].split()[0]==net and
                    float(r["extra_or_card_pF"])==card and int(r["case"])==which]
            require(len(cs)==1,"signal load key")
            return cs[0]
        clk=total("SD_CLK_MCU")
        dat=total(key)
        # Keep the fastest independent DATA path from the original sweep.
        # Use the full 40 pF constraint as a separate check in phases.py.
        ce,cl=edges(clk,clk_ma)
        ends=[times(v,d,c,i,z,"data") for v,d,c,i,z in product((3.11605,3.46),
                  (0.,.05),(16.,dat),(20.,25.),(10.,50.))]
        de,dl=min(x[0] for x in ends),max(x[1] for x in ends)
        for clock,h in ((10.,16.),(20.,8.)):
            lead=1000.*h/((2. if h==8. else 4.)*160.*1.005)
            period=1000./(clock*1.005)
            selected=which<=1 and card<=10 and clk_ma>=20 and skew==2.
            data.append(dict(selected=selected,net=key,charge_case=which,external_pF=card,
                limit_CLK_mA=clk_ma,skew_ns=skew,clock_MHz=clock,host_divider=h,
                CLK_pF=clk,CMD_or_DAT_pF=dat,CLK_early_ns=ce,CLK_late_ns=cl,DAT_early_ns=de,
                DAT_late_ns=dl,hold_spare_ns=lead+de-cl-5.-skew,
                setup_spare_ns=period-lead+ce-dl-5.-skew,
                line_load_spare_pF=40.-max(clk,dat)))
    emit("routed-aperture",data)
    fit=[r for r in data if r["selected"]]
    for k in ("hold_spare_ns","setup_spare_ns","line_load_spare_pF"):
        print("Routed slot",k,min(r[k] for r in fit))
        require(min(r[k] for r in fit)>0,k)
    require(min(r["hold_spare_ns"] for r in data)<0 and min(r["line_load_spare_pF"] for r in data)<0,
           "card and skew stresses")


def mid_effect(ct,factor,top_mV):
    # Each midpoint current is independent. Continuous service bounds
    # line edges by 70 mV superimposed on 0.25 V/us. The upper tap sees
    # <17% of a sustained full excursion; the terminal junction sees
    # <8.5%. The transfer test below challenges their phase difference.
    stem="/Storage/SD_Interlock/"
    mid=stem+"INPUT_MON_MID"
    vin=ct(mid,"5V_VIN")
    monitor=max(ct("INPUT_MON",mid),ct(mid,"INPUT_MON"))
    light=ct(stem+"MON_RETURN","LED_OIL_A")
    require(vin>=0 and monitor>0 and light>=0,"input midpoint traces")
    # Count all charge from the 5V_VIN coupler against the 16 pF end
    # of the loaded monitor. A current impulse at MON_RETURN reaches
    # R813 through a divider with R821, retaining <0.15% of charge.
    # Bound relative high-frequency travel at the internal junction
    # by 17% of the tap plus an extra 8.5% for the opposite endpoint.
    ref_link=ct(stem+"SD_REF_MID","SD_REF")
    # Include 70 mV of differential swing within the reference leg.
    kick=(top_mV*(vin+.255*monitor)+3460.*.0015*light)/16.+70.*ref_link/451.5
    slope=9250.*.001*.25*(vin+.255*monitor)
    return factor*(kick+slope)


def monitor_budget(emit):
    records=read("copper")
    names=("INPUT_MON",)+tuple("/Storage/SD_Interlock/"+net for net in
                ("INPUT_MON_MID","SD_REF_MID","MON_RETURN"))
    trials=[]
    for r in records:
        if r["net"] not in names:
            continue
        live=r["net"]=="INPUT_MON"
        copper=float(r["wire_budget_pF"])
        probe=float(r["probe_pF"])
        count=float(r["pin_count"])
        for scale,load,bypass in product((.98,1.,1.02),(.5,1.,1.5),(0.,.5,1.,2.)):
            v=16.*scale if live else 0.
            input_pf=load*count*float(r["per_pin_pF"])
            c=v+copper+probe+input_pf+bypass
            lo,hi=(16.,25.) if live else (.30,1.5)
            fit=probe==0. and load<=1. and bypass<=.5
            trials.append(dict(net=r["net"],C811_pF=v,wire_pF=copper,probe_pF=probe,
               device_pF=input_pf,other_pF=bypass,total_pF=c,lo_pF=lo,hi_pF=hi,
               spare_pF=min(hi-c,c-lo),selected=fit))
    emit("monitor-cap",trials)
    selected=[x for x in trials if x["selected"]]
    require({r["net"] for r in selected}==set(names) and
            min(r["spare_pF"] for r in selected)>0. and min(r["spare_pF"] for r in trials)<0,
            "monitor or midpoint charging")
    print("MON and midpoints pF spare",min(r["spare_pF"] for r in selected))
