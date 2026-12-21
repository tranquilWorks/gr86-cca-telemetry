"""Bound the two pull resistors together at independent signs and loading."""
from csv import DictReader
from itertools import product
from check import BASE,require
from clear_spice import cases,solve

OPTIONS=(7150,7320,7500,7590,7680,7700,7710,7715,7720,7725,7730,7750,7800,7820,7830,7840,7850,7870,8000,8200)
ADVERSE=((7150,4640,.0125),(7500,4530,.0125),(7500,4530,.025),(7680,4530,.025),(8000,4530,.025))
TAIL_NS=11. # Independent upper bound on the loaded monitor timing debit in mounted.py.


def read(name):
    with (BASE/(name+"-HOLD.csv")).open() as f:
        return list(DictReader(f))


def stimuli(kind):
    base=next(r for r in cases() if r["logic_V"]==3.46 and r["mode"]=="injection"
              and r["precision"] and r["R810"]==7500 and r["upper_fraction"]==.0125)
    def record(on,bus,a,b,ton,tsel,rate):
        return dict(base,rate_V_us=rate,R811_ohm=bus*(1+b),PG_pF=250,MCU_pF=.01,
                    monitor_and_ON_pF=ton,bus_pF=tsel,extra_monitor_pF=25.-ton,
                    R810=on,upper_fraction=a)
    if kind=="pull-window":
        for on,a,b,(ton,tsel),rate in product(OPTIONS,(.0125,.025),(.0125,.025),
                                              ((25.,25.),(23.,25.)),(.00025,.02,.25)):
            yield record(on,4530,a,b,ton,tsel,rate)
    else:
        require(kind=="pull-drive","unknown pull test")
        for (on,bus,a),ton,tsel,rate in product(ADVERSE,(5.,8.,10.,14.,20.,23.,25.,26.,30.),
                                           (5.,10.,15.,20.,24.,25.,26.,30.),(.02,.25)):
            yield record(on,bus,a,a,ton,tsel,rate)


def acquire(kind,emit,full,count):
    tests=list(stimuli(kind))
    if full:
        rows=[]
        for j in range(0,len(tests),6):
            rows.extend(solve([dict(q) for q in tests[j:j+6]]))
        emit(kind,rows)
    stored=read(kind)
    require(len(stored)==len(tests)==count and all(
        str(v)==row[k] if isinstance(v,(str,bool)) else abs(float(v)-float(row[k]))<1e-8
        for test,row in zip(tests,stored,strict=True) for k,v in test.items()),kind+" grid")
    return [{k:float(v) for k,v in row.items() if k not in ("mode","precision","sensor_delay")}
            for row in stored]


def margins(rows):
    # ON may be later than SEL when the receiver alone is lightly loaded.
    # Include the same propagation guard after the later endpoint.
    held=max(r["requested_us"]+max(0.,r["ON_low_us"]-r["SEL_clear_us"]) for r in rows)
    race=max(r["race_us"]+max(0.,r["ON_floating_low_us"]-r["SEL_float_us"]) for r in rows)
    return 1300.-1000.*held-TAIL_NS,2200.-1000.*race-TAIL_NS


def demand():
    # Derive the 3 mA witnesses from the simultaneous pressure study at
    # the fitted low resistances, upper logic rail and upper clock rates.
    origin=[r for r in read("veto-demand") if r["R811_ohm"]=="4530" and
            r["fraction"]=="0.0125" and float(r["MR_min_V"])==2.3895 and
            float(r["SD_MHz"])==20.10 and float(r["SPI_MHz"])==4.02]
    require(len(origin)==1,"simultaneous pull basis")
    ach,dch,och=(float(origin[0][k]) for k in
        ("enabled_spare_uA","static_spare_uA","overlap_4mA_uA"))
    lows=[r for r in read("spi-demand") if r["model"]=="coherent" and
          float(r["R810_ohm"])==7500 and float(r["tol_percent"])==1.25 and
          float(r["per_part_pF"])==2 and float(r["SD_MHz"])==20.10 and
          float(r["SPI_MHz"])==4.02 and float(r["MR_min_V"])==0.]
    require(len(lows)==1,"overlap with MR low")
    mr_low=float(lows[0]["overlap_4mA_spare_uA"])
    def model(on,bus,a,b):
        dc=3.46e6*(1/(on*(1.-a))-1/(7500*.9875))
        db=3.46e6*(1/(bus*(1.-b))-1/(4530*.9875))
        return ach-dc,dch-dc-db,och-dc-db,mr_low-dc-db
    return model


def assess(emit,full):
    window=acquire("pull-window",emit,full,480)
    drive=acquire("pull-drive",emit,full,720)
    fit=[r for r in read("partial") if r["fitted"]=="True"]
    usable=min(float(r["spare_to_1p7_us"]) for r in fit)
    model=demand()
    results=[]
    def add(label,group,on,bus,a,b):
        ho=on*(1.+a)
        hs=bus*(1.+b)
        under=margins(group)
        clock,idle,burst,low=model(on,bus,a,b)
        released=max(max(r["ON_floating_low_us"],r["SEL_float_us"]) for r in group)
        off=(2.01+7.)*1e-6*ho
        offsel=off+7.e-6*hs
        results.append(dict(study=label,ON_ohm=on,SEL_ohm=bus,ON_allowance=a,SEL_allowance=b,
              held_spare_ns=under[0],race_spare_ns=under[1],
              latest_ON_minus_SEL_ns=max(1000*(r["ON_floating_low_us"]-r["SEL_float_us"]) for r in group),
              floating_latest_us=released,residual_to_1p7_us=usable-released-.080,
              off_ON_margin_mV=1000*(.35-off),off_SEL_margin_mV=1000*(.45-offsel),
              extra_ON_50uA_margin_mV=1000*(.35-off-.00005*ho),
              clock_spare_uA=clock,veto_spare_uA=idle,overlap_4mA_spare_uA=burst,MR_low_4mA_spare_uA=low,
              timing_clear=min(under)>0,demand_20uA_clear=min(clock,idle)>20))
    for on,a,b in product(OPTIONS,(.0125,.025),(.0125,.025)):
        group=[r for r in window if r["R810"]==on and r["upper_fraction"]==a and
               abs(r["R811_ohm"]-4530*(1+b))<1e-8]
        require(len(group)==6,"window corners")
        add("window",group,on,4530,a,b)
    for on,bus,a in ADVERSE:
        group=[r for r in drive if r["R810"]==on and r["upper_fraction"]==a]
        add("5-25pF",[r for r in group if max(r["monitor_and_ON_pF"],r["bus_pF"])<=25.],on,bus,a,a)
        add("5-30pF",group,on,bus,a,a)
    emit("pull-decision",results)
    for t in (.0125,.025):
        caseset=[r for r in results if r["study"]=="window" and
                 r["ON_allowance"]==r["SEL_allowance"]==t]
        last=max(r["ON_ohm"] for r in caseset if r["timing_clear"])
        require(last==(7830 if t==.0125 else 7715) and
                all(r["timing_clear"]==(r["ON_ohm"]<=last) for r in caseset),
                "tested R810 ceiling")
    chosen=[r for r in results if r["ON_ohm"]==7500 and r["study"]!="5-30pF"]
    require(len(chosen)==6 and all(r["timing_clear"] and
            r["demand_20uA_clear"]==(min(r["ON_allowance"],r["SEL_allowance"])<.025) and
            min(r["clock_spare_uA"],r["veto_spare_uA"],r["overlap_4mA_spare_uA"],r["MR_low_4mA_spare_uA"],
                r["off_ON_margin_mV"],r["off_SEL_margin_mV"])>0 and
            r["extra_ON_50uA_margin_mV"]<0 and r["residual_to_1p7_us"]>2.8 for r in chosen),
            "joint resistance margins")
    require(any(r["study"]=="5-25pF" and r["ON_ohm"]==7500 and r["latest_ON_minus_SEL_ns"]>20.
                for r in results) and any(r["study"]=="5-30pF" and r["ON_ohm"]==7500 and
                not r["timing_clear"] for r in results),"independent node load")
    fixed=read("fixed-marker")
    groups={}
    tags=("R812_ppm","R814_ppm","R811_hi_ohm","PG_pF","MCU_pF","MON_pF","MID_pF")
    for event in fixed:
        groups.setdefault(tuple(map(float,(event[k] for k in tags))),[]).append(event)
    marks=[]
    for key,events in groups.items():
        tier="stress"
        if key[0]==key[1]==2000 and key[2]==4586.625 and key[5]==25:
            tier="extra" if key[3:5]==(250,40) else "admitted"
        metrics=("held_fixed_spare_ns","race_fixed_spare_ns","held_nocredit_ns","race_nocredit_ns")
        margins_at_marker={k:min(float(r[k]) for r in events)-TAIL_NS for k in metrics}
        marks.append(dict(zip(tags,key,strict=True),tier=tier,count=len(events),
                          tail_ns=TAIL_NS,**margins_at_marker))
    emit("pull-marker",marks)
    normal=[e for e in marks if e["tier"]=="admitted"]
    require(len(marks)==112 and all(e["count"]==30 for e in marks) and len(normal)==4 and
            min(min(e["held_nocredit_ns"],e["race_nocredit_ns"]) for e in normal)>0 and
            any(e["held_nocredit_ns"]<0 for e in marks if e["tier"]=="extra"),
            "fixed marker and terminal tail")
    print("No-credit marker margins with terminal tail ns",
          *(min(e[k] for e in normal) for k in ("held_nocredit_ns","race_nocredit_ns")))
    print("Worst pull timing and current margins at simultaneous 2.5% stress",
          *(min(r[k] for r in chosen) for k in ("held_spare_ns","race_spare_ns","veto_spare_uA")))
