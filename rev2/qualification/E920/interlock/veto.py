"""Installed R811 limits and adverse case transfer to ON and SEL."""
from itertools import product
from math import prod,log
from check import require

R=4530.
FRACTION=.0125
RMIN=R*(1-FRACTION)
RMAX=R*(1+FRACTION)
OLD=4855.1
HEAVY=4643.25


def verify(emit):
    cases=[]
    for (r,t),voltage,span,hist,method in product(
            ((4700,.033),(4640,.0125),(4640,.025),(4530,.0125),(4530,.025),(4420,.0125)),
            (3.,3.11605,3.46),(65.,100.,125.),(5700.,6000.,8700.),("add","product")):
        factors=(.001,25.e-6*span,hist*1.e-6)
        hi=r*(1+sum(factors) if method=="add" else prod(1+a for a in factors))+.14
        lo=r*(1-sum(factors) if method=="add" else prod(1-a for a in factors))-.14
        actual_hi=r*(1+t)
        actual_lo=r*(1-t)
        veto=voltage*1.e6/actual_lo
        drive=voltage*1.e6/(7680*.9875)
        on=(2.01+7.)*1.e-6*7680*1.0125
        loff=on+actual_hi*7.e-6
        high=2.-4.5*(drive+veto+10.)*1.e-6
        # Driven clock versus veto, measured lightest allowed MR during
        # service. Also carry through worst cold-charge demand at C810.
        cases.append(dict(nominal_ohm=r,load_fraction=t,voltage_V=voltage,TCR_span_K=span,
            TNPW_history_ppm=hist,method=method,TNPW_low_ohm=lo,TNPW_high_ohm=hi,
            absolute_allowance=.14,admit_low_ohm=actual_lo,admit_high_ohm=actual_hi,
            low_spare_ohm=lo-actual_lo,high_spare_ohm=actual_hi-hi,
            veto_uA=veto,current_change_uA=veto-voltage*1.e6/(4700*.967),
            combined_change_uA=drive+veto-voltage*1.e6*(1/(4700*.967)+1/(7150*.9875)),
            Qsource_spare_mA=24.-(drive+veto+10.)*.001,
            switch_spare_mA=25.-(drive+veto+10.)*.001,
            B_sink_spare_mA=4.-(veto+7.)*.001,off_SEL_spare_mV=1000*(.45-loff),
            on_SEL_spare_mV=1000*(high-actual_hi*7.e-6-1.2),
            max_dissipation_mW=voltage**2/actual_lo*1000,
            release_to_SEL_high_ns=(actual_hi+105)*25*.001*log((high-.175)/(high-1.2-actual_hi*7.e-6))))
    emit("veto",cases)
    selected=[x for x in cases if x["nominal_ohm"]==R and x["load_fraction"]==FRACTION and
              x["TNPW_history_ppm"]<=6000]
    require(all(x["current_change_uA"]<0 for x in cases if x["nominal_ohm"]==4640 and
                x["load_fraction"]==FRACTION),"prior veto direction")
    require(all(x["current_change_uA"]>0 and x["combined_change_uA"]<0 and min(v for k,v in x.items() if
            "_spare_" in k)>0 for x in selected) and
            any(x["high_spare_ohm"]<0 for x in cases if x["nominal_ohm"]==R and
                x["load_fraction"]==FRACTION and x["TNPW_history_ppm"]==8700),
            "TNPW veto installed")
    print("Veto installed minimum shares",
          *(min(r[k] for r in selected) for k in ("low_spare_ohm","high_spare_ohm","B_sink_spare_mA")))


def pressure(emit,full):
    from check import BASE
    from clear_spice import cases as sweep,solve
    from csv import DictReader

    def read(k):
        with (BASE/(k+"-HOLD.csv")).open() as file:
            return list(DictReader(file))

    physical=read("copper")
    def estimate(net):
        rows=[r for r in physical if r["net"]==net and r["fringe_ratio"]=="1.5"
              and float(r["probe_pF"])==0]
        require(len(rows)==1,"native capacitive path")
        return float(rows[0]["per_node_pF"])
    # Ceiling to the next 0.1 pF. Add another 0.5 pF of external loading
    # on the two floating nodes. Preserve the independent 25 pF original.
    from math import ceil
    on,bus,pg=(.1*ceil(10*estimate(key)) for key in
           ("SD_SWITCH_ON","SD_BUS_ON","CORE_RAILS_GOOD"))
    # Keep the full four-pin 3 pF planning row above. TS3USB221A-Q1
    # §6.5 gives 2.5 pF MAX for S at 2.5 V and 3.3 V with rail inputs.
    # Count the 0.5 pF difference once for U806 only. No reduction
    # to U802.4/U802.10 or U804.7, and no increase to the 25 pF gate.
    # Also challenge the full four-by-3 pF row with additional loading.
    actual=bus-(3.-2.5)
    require(on+.5<=25. and actual+.5<=25. and pg<170.,"measured-load planning")
    base=next(r for r in sweep() if r["logic_V"]==3.46 and r["mode"]=="injection"
            and r["precision"] and r["R810"]==7680 and r["upper_fraction"]==.0125)
    events=[]
    for voltage,rate,r811,(pgcap,mcu),(term,control,selectors) in product(
            (3.11605,3.46),(.02,.25),(RMAX,HEAVY,OLD),
            ((250,.01),(210,40.),(185,35.),(170,35.),(pg,40.)),
            (("copper",on,bus),("added",on+.5,actual+.5),
             ("four-plus",on+.5,bus+.5),("datasheet",on,actual),
             ("fixed",25.,25.),("SEL26",25.,26.),("SEL28",25.,28.),
             ("SEL30",25.,30.),("SEL32",25.,32.),("SEL35",25.,35.),
             ("SEL40",25.,40.),("both35",35.,35.))):
        events.append(dict(base,logic_V=voltage,rate_V_us=rate,R811_ohm=r811,
                    PG_pF=pgcap,MCU_pF=mcu,monitor_and_ON_pF=control,bus_pF=selectors,
                    extra_monitor_pF=round(25.-control,6),terminal=term))
    if full:
        calculated=[]
        for i in range(0,len(events),6):
            calculated+=solve([dict(r) for r in events[i:i+6]])
        emit("selector-load",calculated)
    rows=read("selector-load")
    require(len(events)==len(rows)==720 and all(
            (str(v)==r[k] if isinstance(v,(str,bool)) else abs(float(v)-float(r[k]))<1e-8)
            for event,r in zip(events,rows,strict=True) for k,v in event.items()),
            "selector injection grid")
    for level in (RMAX,HEAVY,OLD):
        subset=[r for r in rows if float(r["R811_ohm"])==level]
        fitted=[r for r in subset if r["terminal"] in ("copper","added","fixed","datasheet")]
        def spare(r):
            return min(1300.-1000*float(r["requested_us"]),2200.-1000*float(r["race_us"]))
        require(min(spare(r) for r in fitted)>0 and
                any(spare(r)<0 for r in subset if r["terminal"]=="SEL35"),"load challenge")
        extended=[r for r in subset if r["terminal"]=="four-plus"]
        print("Selector four 3p pins +0.5p independently, spare",level,min(spare(r) for r in extended))
        accepted=[r for r in fitted if r["terminal"]=="added"]
        print("R811 installed ON and SEL, added 0.5pF, spare ns",level,on,bus,
              min(spare(r) for r in accepted),min(spare(r) for r in fitted))
