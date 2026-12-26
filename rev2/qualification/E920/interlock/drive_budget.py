"""Reconcile cold reference charge, digital switching and concurrent veto demand.

All quantities are *increments* over the existing logger. Split operating
states explicitly. The forced overlap still contains mutually exclusive
clocking, veto, active recording, processor reset and a grounded divider.
"""
from itertools import product
from check import require,BASE
from csv import DictReader
from clock_route import CREDIT
from permission import RAW,SEL

TOP=3.49 # Also charge a 30mV feed mismatch above the 3.46 V logic ceiling.


def derive(emit):
    with (BASE/"spi-demand-HOLD.csv").open() as f:
        source=list(DictReader(f))
    # Preserve every prior simultaneous case. The 207 buffer and force-MR
    # terms in spi_power.py are controls. Import only route/clock charges.
    records=[r for r in source if r["R810_ohm"]=="7680" and r["tol_percent"]=="1.25"
              and r["MR_min_V"]=="0"]
    require(len(records)==60,"CAN & SD charge grid")
    profiles=[]
    for tag,delta,hot,extra,ctp in (
        ("rail",0.,0.,0.,0.),("25C",40.,40.,25.,0.),("85C",50.,50.,50.,0.),
        ("125C",75.,75.,125.,0.),("one-off-grid",75.,150.,125.,0.),
        ("trajectory",75.,250.,125.,.3),("two-edges",75.,300.,125.,1.),
        ("nonrail-100",100.,100.,125.,.05),("nonrail-150",150.,150.,125.,.2),
        ("LVC-one",75.,75.,250.,0.),("LVC-both",75.,75.,500.,0.),
        ("legacy-LVC",75.,500.,125.,0.)):
        profiles.append(dict(tag=tag,per_AUP_uA=delta,per_U805_uA=hot,per_LVC_uA=extra,
                             slow_fraction=ctp))
    # Digital H inputs normally tied to an adjacent rail. Include both
    # U807 controls, U808.A, U809.A, U1403.A and both U406 and U805 inputs on
    # the stressed basis. U803 D and U807 D are tied to +3V3 directly.
    # U803 CP and MR are directly driven to within 110 mV at 20 uA.
    # The 125 uA allocation per LVC input needs actual confirmation.
    # Test a full 500 uA on one input and on both as controls.
    seats=[]
    for p in profiles:
        m=6.*1.4+9.*.75+7.*p["per_AUP_uA"]+2.*p["per_U805_uA"]
        # Figure 13 ordinate is 0.3mA, typical only. Assign a second
        # 300 uA for an independent slow slope during the extra window.
        dynamic=300.*p["slow_fraction"]
        gps=TOP*1.e6/(110000.*.9875)+.3
        # Hold the full worst 1.8V U1404 draw twice at the operating
        # voltage. Charge the R831 into a dead short even on release,
        # plus a separate .5 µA for MR sourcing and contamination.
        monitor=10.+TOP*1.e6/(470000.*.975)+.5
        fixed=gps+monitor+179.+9.05+3.25+25.+m+2.*p["per_LVC_uA"]+dynamic
        seats.append(dict(**p,GPS_EN_uA=gps,U1404_uA=monitor,supply_base_uA=179.,other_edge_uA=9.05,U1402_uA=3.25,
            U202_uA=25.,AUP_uA=m,slow_overlap_uA=dynamic,increment_uA=fixed))
    emit("logic-temperature",seats)
    rows=[]
    for r,tol,active in product(records,(.0125,.025),(False,True)):
        clock=float(r["SD_MHz"])
        cap=float(r["per_part_pF"])
        can=float(r["SPI_MHz"])
        shift=TOP/3.46
        spi=float(r["increment_uA"])*shift
        sd=float(r["SD_active_uA"])*shift
        # R818 is already included in 'sd' at 55% high time. With the
        # switch blocked charge R818 to a full high level instead.
        no_credit=float(r["earlier_route_no_credit_uA"])*shift
        req=TOP*1.e6*(1./RAW+1./SEL)/.9875
        # Cold C810, unattenuated, no load-sharing credit.
        joint=TOP*1.e6/(33200.*.996875+10000.*.99765-.2)
        mr=205./45. if active else TOP*1.e6/45000.
        enable=15. if active else 297.
        arming=TOP*1.e6/(7680.*(1.-tol))
        veto=TOP*1.e6/(4530.*(1.-tol))
        idle=TOP*1.e6/(22600.*.9875)
        for p in seats:
            if p["tag"]!="125C" and (r["model"]!="coherent" or cap!=2. or can!=4.02):
                continue
            cost=req+joint+mr+enable+arming+spi+p["increment_uA"]
            live=cost+sd
            still=cost+veto+idle
            both=live+veto
            # CT soft-start capacitors are charged by regulated current
            # limits. Charge even C810, C816 and C1412 as direct bypasses.
            left=(233.392-233.391834)*1.e6-50.-float(r["launch_extra_pF"])
            rows.append(dict(tag=p["tag"],model=r["model"],tol=tol,running=active,SD_MHz=clock,
                CAN_MHz=can,parasitic_pF=cap,GPS_EN_pF=50.,launch_remaining_pF=left,
                request_uA=req,cold_uA=joint,MR_uA=mr,SENSOR_GOOD_uA=enable,R810_uA=arming,
                R811_uA=veto,SPI_uA=spi,SD_uA=sd,static_clock_uA=idle,other_uA=p["increment_uA"],
                disabled_spare_uA=3000.-(cost-spi-arming-req),enabled_spare_uA=3000.-live,static_spare_uA=3000.-still,
                overlap_3mA_spare_uA=3000.-both,overlap_4mA_spare_uA=4000.-both,
                reserve100_uA=4100.-both,reserve200_uA=4200.-both,
                no_credit_on_uA=3000.-cost-no_credit,no_credit_overlap_uA=4000.-cost-no_credit-veto,
                added_equal_AUP_uA=(3000.-max(live,still))/9.,
                two_LVC_each_max_uA=p["per_LVC_uA"]+(3000.-max(live,still))/2.,
                added_equal_pF=(3000.-max(live,still))/(TOP*can*2.1875)))
    emit("logic-demand",rows)
    selected=[r for r in rows if r["tag"]=="125C" and r["model"]=="coherent" and
              r["parasitic_pF"]<=2. and r["CAN_MHz"]<=4.02]
    service=[r for r in selected if r["running"]]
    quiet=[r for r in rows if r["tag"]=="rail" and not r["running"]]
    require(min(min(r["enabled_spare_uA"],r["static_spare_uA"]) for r in service)>20.
            and min(r["overlap_4mA_spare_uA"] for r in service)>0.
            and min(r["reserve200_uA"] for r in selected)>0.
            and min(r["overlap_4mA_spare_uA"] for r in selected)<0.
            and min(r["launch_remaining_pF"] for r in rows)>0.
            and min(r["overlap_3mA_spare_uA"] for r in quiet)<0.
            and min(r["disabled_spare_uA"] for r in selected)>20.
            and min(r["overlap_3mA_spare_uA"] for r in selected)<0.
            and min(r["overlap_4mA_spare_uA"] for r in rows if r["tag"]=="legacy-LVC")<0.
            and min(r["enabled_spare_uA"] for r in rows if r["tag"]=="LVC-both")<0.,
            "all loads, no LVC extra margin or rejected hypotheses")
    bias_current(emit,service,rows)
    print("fitted SPI+SD uA spare, veto, simultaneous 4 mA, launch spare pF",
          min(r["enabled_spare_uA"] for r in service),min(r["static_spare_uA"] for r in service),
          min(r["overlap_4mA_spare_uA"] for r in selected),min(r["launch_remaining_pF"] for r in rows))


def bias_current(emit,service,grid):
    # R831 opposes the entire excursion even if RUN_DIV is held in
    # short circuit. A sub-ground excursion is an explicit pressure.
    # C1415 is isolated by R831, so no bypass charge allowance is taken
    # twice. The 235 uF switched study also absorbs it in full directly.
    caps=[]
    base=1.e6*TOP/(470000.*.975)
    for drift,pin in product((.0125,.025,.035,.05,.10),(-.30,-.025,0.,.025,.30,.61,1.5)):
        lo=470000.*(1.-drift)
        pos=(TOP-pin)*1.e6/lo
        current=pos-base
        rev=max(0.,pin)*1.e6/lo
        stress=rev*4.2/78.
        left=min(r["launch_remaining_pF"] for r in grid)
        caps.append(dict(R831_drift=drift,pin_V=pin,pull_uA=pos,extra_uA=current,
                  reverse_uA=rev,additional_78uF_4200us_mV=stress,
                  dead_78uF_140ms_mV=rev*140./78.,
                  enabled_uA=min(r['enabled_spare_uA'] for r in service)-current,
                  veto_uA=min(r['static_spare_uA'] for r in service)-current,
                  simultaneous_uA=min(r['overlap_4mA_spare_uA'] for r in service)-current,
                  unisolated_launch_pF=left-27.54,
                  higher_charge_pF=(235.-233.392)*1.e6+left-78.50))
    emit("monitor-burden",caps)
    age_overlap(emit,caps,[p for p in grid if p["tag"]=="125C" and p["model"]=="coherent" and p["parasitic_pF"]<=2. and p["CAN_MHz"]<=4.02])
    inside=[r for r in caps if r["R831_drift"]<=.05]
    require(min(min(r['enabled_uA'],r['veto_uA']) for r in inside)>20.
        and min(r["simultaneous_uA"] for r in inside)>0.
        and min(r['higher_charge_pF'] for r in inside)>0.
        and min(r['unisolated_launch_pF'] for r in inside)<0.
        and min(r['veto_uA'] for r in caps)<20.,"R831 loading and charge pressures")


def age_overlap(emit,caps,grid):
    """Retain forced noncoincident terms alongside actual operating cases."""
    rows=[]
    baseline=TOP*1.e6/(33200*.996875+10000*.99765-.20)
    # Reuse the entire hot veto and simultaneous loading table. Oppose
    # both KOA resistors and both 10k series legs at their lowest values.
    # The 10k parts retain 125 K sensitivity even in the 80 K KOA column.
    peak_4p2=min(r["reserve200_uA"] for r in grid)
    regular=10000*.99765-.05
    for (tcr,span),(ppm,ohm),form,r in product(
            ((5.,125.),(10.,80.),(10.,125.)),
            ((2000.,.15),(3500.,.25),(4500.,.30)),("sum","product"),caps):
        if form=="sum":
            down=1.-(500.+tcr*span+ppm)*1.e-6
        else:
            down=(1.-.0005)*(1.-tcr*span*1.e-6)*(1.-ppm*1.e-6)
        charge=TOP*1.e6/(33200*down-ohm+regular)
        loss=charge-baseline
        socket=3.46*1.e6*(1./(40700*down-ohm+regular)+1./(1050.*.9875))+50.
        rows.append(dict(koa_ppm_K=tcr,span_K=span,extra_ppm=ppm,terminal_ohm=ohm,
            rule=form,R831_drift=r["R831_drift"],divider_V=r["pin_V"],
            cold_charge_uA=charge,cold_debit_uA=loss,
            run_uA=r["enabled_uA"]-loss,veto_uA=r["veto_uA"]-loss,
            overlap_4_uA=r["simultaneous_uA"]-loss,
            reset_4p2_uA=peak_4p2-loss-r["extra_uA"],socket_uA=socket,
            socket_spare_uA=3600.-socket))
    emit("monitor-combined",rows)
    normal=[p for p in rows if p["R831_drift"]<=.05]
    zero=[p for p in normal if p["divider_V"]>=0.]
    hot=[p for p in normal if p["koa_ppm_K"]==5.]
    worst=min(normal,key=lambda p:p["veto_uA"])
    require(len(rows)==630 and all(q["socket_spare_uA"]>0 and
        q["run_uA"]>20. and q["overlap_4_uA"]>0. and q["reset_4p2_uA"]>0.
        for q in normal),"aged simultaneous current")
    require(min(q["veto_uA"] for q in zero+hot)>20. and
        worst["divider_V"]==-.30 and worst["span_K"]==125. and
        worst["koa_ppm_K"]==10. and 19.<worst["veto_uA"]<20.,
        "retained subground pressure")
    print("Veto spare, 5ppm, active floor, forced 10ppm",min(q["veto_uA"] for q in hot),
        min(q["veto_uA"] for q in zero),worst["veto_uA"])
