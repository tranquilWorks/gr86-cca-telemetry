"""Reset, selector, latch and precondition checks for the fitted storage gate."""
from itertools import product
from math import log
from check import require
from permission import RAW,SEL,LINE,FRACTION


def driver(emit):
    data=[]
    # U1402 now watches a separate RUN feed. PG no longer carries its
    # pull-up or the permanently opposing sensor branch. Test those
    # earlier loads explicitly, including a total 19.6uA leakage stress.
    for v,leak,r508,opposed,prior in product((3.,3.11605,3.46),(13.,18.85,19.6,40.,100.),
                        (.033,.05),(.0,.020,.050),(False,True)):
        hi=v+opposed
        lo=v-opposed
        ground=opposed*.5
        up=4700.*(1.+r508)
        bottom=22600.*.9875
        pg=(lo/up-leak*1.e-6)/(1./up+1./bottom+(1./173700 if prior else 0.))
        mcu=pg-1033.*leak*1.e-6
        ceiling=hi*2.32/3.
        source=(1./(4700*(1.-r508)) + (1./45000+1./173700 if prior else 0.))
        i=hi*source+leak*1.e-6
        off=.36
        row=dict(V=v,PG_leak_uA=leak,opposed_V=opposed,ground_V=ground,
            R508_drift=r508,prior_logic=prior,PG_V=pg,GPIO48_V=mcu,
            PG_mcu_high_mV=1000*(mcu-.75*hi-ground),
            AUP_trigger_V=ceiling,PG_trigger_mV=1000*(pg-ceiling-ground),
            GPIO42_high_mV=1000*(.8*lo-ceiling-ground),
            PG_loss_mV=1000*(hi-pg+ground),
            GPIO42_loss_mV=1000*(hi-.8*lo+ground),
            PG_sink_uA=1e6*i,one_mA_margin_uA=1.e6*(.001-i),
            U809_sink_margin_uA=1.e6*(.0027-i),legacy_U405_low_mV=1000*(.4-off-ground),
            legacy_U405_high_mV=1000*(pg-1.65-ground),
            PG_mcu_low_mV=1000*(.25*lo-off-ground-1033.*leak*1.e-6),
            PG_fall_mV=1000*(.88-ground-off),U805_output_high_mV=1000*(lo-.11-2.-ground),
            U805_output_low_mV=1000*(.8-.11-ground),control_slack_uA=20.-5.-.75-.5,
            total_output_margin_V=lo-.22-2.*ground)
        data.append(row)
    emit("reset-logic",data)
    active=[q for q in data if not q["prior_logic"] and q["PG_leak_uA"]<=19.6 and
                             q["R508_drift"]<=.033 and q["opposed_V"]<=.020]
    limits=[k for k in active[0] if k.endswith(("_mV","_margin_uA","_slack_uA"))]
    require(min(q[k] for k in limits for q in active)>0. and
            any(q["PG_trigger_mV"]<0 for q in data if q["prior_logic"]) and
            any(q["PG_loss_mV"]>600. for q in active),
            "PG, charge-gate or logic input guard")
    print("Active U805 PG and GPIO42 minimum mV, max nonrail mV",
           min(q["PG_trigger_mV"] for q in active),min(q["GPIO42_high_mV"] for q in active),
           max(max(q["PG_loss_mV"],q["GPIO42_loss_mV"]) for q in active))
    # The dual AUP buffer replaces the older LVC. A sustained .11V
    # endpoint offset is checked above. AC edges are separate assumptions,
    # bounded at the driven pins, including source ramp and handoff.
    drive=[]
    for c,source,linear in product((5.,10.,15.,20.,25.,30.),(105.,200.,300.),(2.,5.,10.)):
        tau=c*source*.001
        local=tau/(.8-.11)+linear/1.2
        fall=(linear+tau*log((2.-.11)/(.8-.11)))/1.2
        rise=(linear+tau*log((2.89-.8)/(2.89-2.)))/1.2
        drive.append(dict(load_pF=c,Rout_ohm=source,edge_ns=linear,rise_ns_V=rise,
            fall_ns_V=fall,local_ns_V=local,edge_spare_ns_V=10.-max(local,fall,rise),
            endpoint_delay_ns=5.5 if c>15 else 4.8,
            assumed_increment_ns=5.9-(5.5 if c>15 else 4.8)))
    emit("reset-edges",drive)
    passing=[r for r in drive if r["load_pF"]<=15. and r["Rout_ohm"]<=200. and r["edge_ns"]<=5.]
    require(min(q["edge_spare_ns_V"] for q in passing)>0. and
            min(q["edge_spare_ns_V"] for q in drive)<0.,"driven AUP clearance")


def raw(emit):
    # The raw node is UPSTREAM of the 1k programming resistor. Test
    # fixtures, a populated C203 and an opposing pull explicitly.
    data=[]
    for v,probes,bias,(wire,cpu_pf),extra,(top,dt,d) in product(
            (.8,1.,1.2,1.5,1.7,1.8,2.376,2.7,3.,3.11605,3.46),
            (0.,100.,10.),(.0,5.,13.,15.5,25.),((15.,40.),(30.,50.),(40.,40.),(40.,50.),(80.,60.),(250.,250.)),
            (.0,1.),((10000.,.005,.005),(10000.,.0125,.0125),
                       (10000.,.033,.033),(12000.,.0125,.005),(12000.,.025,.025))):
        hi=v+.03
        lo=v-.03
        up=1./(top*(1.-dt))+(1.e-3/probes if probes else 0.)
        source=1./up
        series=1000.*(1.+d)
        leak=bias*1.e-6
        # Source current at the voltage extremes. Allow two additional
        # microamps at SEL1 plus .75 uA U406 and .5 uA surface leakage, opposed to low.
        current=(hi+leak*source)/(source+1000.*(1.-d))+3.25e-6
        raw=.25 if v>=1.5 else .20
        cpu=raw+(hi+leak*source-raw)*series/(source+series)+.03
        ceiling=2.e-3 if v>=2.7 else .4e-3 if v>=1.5 else 15.e-6
        # Independent A08 .60V ceiling and the device's low threshold.
        # Timing is referenced to the first settled .25V RAW plateau.
        limit=min(.60,.25*lo)
        fall=(series*(cpu_pf+extra*1.e6)*1.e-6*log((hi+.03-cpu)/(limit-cpu))
                if cpu<limit else 1.e6)
        on=lo-(leak+3.25e-6)*top*(1.+dt)-3.25e-6*series
        rise=(top*(1.+dt)+series)*(wire+cpu_pf+extra*1.e6)*1.e-6
        data.append(dict(logic_V=v,probe_pullup_k=probes,ESP_load_uA=bias,RAW_pF=wire,
              CT_at_EN_uF=extra,R201_ohm=top,R201_fraction=dt,R203_fraction=d,EN_pF=cpu_pf,A08_mV=1000*(.60-cpu),RAW_V=raw,sink_uA=current*1.e6,guaranteed_uA=ceiling*1.e6,
              rated_spare_uA=(ceiling-current)*1.e6,selector_off_mV=1000*(.45-raw-.03),
              low_EN_V=cpu,low_EN_spare_mV=1000*(limit-cpu),
              discharge_us=fall,high_RAW_V=on,
              U406_trigger_mV=1000*(on-.03-2.32*hi/3.),high_EN_spare_mV=1000*(on-.03-.75*hi),SEL1_high_mV=1000.*(on-.03-1.35),
              full_charge_tau_us=rise))
    emit("reset-output",data)
    bare=[r for r in data if r["ESP_load_uA"]<=15.5 and r["R201_ohm"]==12000. and r["R203_fraction"]==.005 and not r["probe_pullup_k"] and
          not r["CT_at_EN_uF"] and r["RAW_pF"]<=40.]
    rated=[r for r in bare if r["logic_V"]>=1.50]
    active=[r for r in rated if r["logic_V"]>=3.0]
    require(min(q["rated_spare_uA"] for q in rated)>0 and min(q["selector_off_mV"] for q in rated)>0
       and min(min(q["low_EN_spare_mV"],q["high_EN_spare_mV"],q["SEL1_high_mV"],q["U406_trigger_mV"]) for q in active)>0.
       and min(q["low_EN_spare_mV"] for q in rated if q["logic_V"]>=1.7)>0
       and any(q["low_EN_spare_mV"]<0 for q in rated if q["logic_V"]==1.5)
       and max(q["discharge_us"] for q in active)<.3 and
       min(q["A08_mV"] for q in active)>0 and
       any(q["A08_mV"]<0 for q in data if q["ESP_load_uA"]==15.5 and not q["probe_pullup_k"]
          and q["R203_fraction"]==.033) and
       min(q["rated_spare_uA"] for q in bare if q["logic_V"]==1.)<0 and
       any(q["discharge_us"]>100. for q in data if q["logic_V"]>=3. and q["CT_at_EN_uF"]),
       "open-drain reset and programming controls")
    print("Reset sink, CPU low mV",min(q["rated_spare_uA"] for q in rated),
          min(q["low_EN_spare_mV"] for q in active))


def sensors(emit):
    rows=[]
    # Independent KCL at both ends of the RESET/EN string. The pin
    # currents deliberately exceed data at nominal temperature.
    for v,d,rr,bleed,z,offset,extra in product((.8,1.,1.5,1.7,2.376,2.7,3.,3.11605,3.46),
               (.0125,.035),(12000.,14700.,20000.),(88700.,90900.),
               (.25,.40,1.e6),(.030,.050),(.1,.75,2.)):
        hi=v+offset
        lo=v-offset
        p=rr*(1.+d)
        q=180000.*(1.+d)
        b=bleed*(1.-d)
        sink=1.e-6*(.6+extra)
        ea=.5e-6
        good=(lo/p-sink-ea*b/(q+b))/(1./p+1./(q+b))
        en=(good-ea*q)*b/(q+b)
        low=bleed*(1.+d)
        top=180000.*(1.-d)
        free=(hi+p*sink+ea*(top+p))*low/(low+top)
        upper=min(free,(z+ea*top)*low/(top+low))
        pulse=hi/(rr*(1.-d))+sink+.5e-6
        peak=(hi+(p+top)*ea)/(rr*(1.-d)+top+bleed*(1.-d))+sink
        rows.append(dict(v=v,tol=d,R204=rr,R1406=bleed,OD_max_V=z,offset=offset,
             U1403_leak_uA=extra,SENSOR_GOOD_V=good,SENSOR_ENABLE_V=en,
             MR_drive_spare_mV=1000*(good-.7*hi-offset),
             AUP_high_mV=1000*(good-2.32*hi/3.-offset),
             enabled_mV=1000*(en-.83-offset),released_uA=1.e6*peak,
             pull_during_low_uA=1.e6*pulse,low_en_V=upper,low_mV=1000*(.67-upper-offset),
             MR_low_mV=1000*(lo*.25-z-offset),OD_POR_mV=1000*(.67-free-offset),
             AUP_low_mV=1000*(.88-z-offset)))
    emit("sensor-bounds",rows)
    chosen=[r for r in rows if r["R204"]==12000. and r["R1406"]==90900. and r["tol"]==.0125
              and r["offset"]==.03 and r["U1403_leak_uA"]<=.75]
    active=[r for r in chosen if r["v"]>=3. and r["OD_max_V"]==.40]
    cold=[r for r in chosen if r["v"]<=1.7 and r["OD_max_V"]>1.]
    require(min(q["enabled_mV"] for q in active)>0 and min(q["low_mV"] for q in cold)>0.
        and min(min(q["AUP_high_mV"],q["MR_drive_spare_mV"],q["MR_low_mV"]) for q in active)>0.
        and max(q["pull_during_low_uA"] for q in active)<310.
        and any(q["MR_low_mV"]<0 for q in chosen if q["v"]==1.7 and q["OD_max_V"]==.40),
        "SENSOR_GOOD and MR validity")
    print("Sensor EN and startup mV, active and held uA",min(q["enabled_mV"] for q in active),
        min(q["low_mV"] for q in cold),max(q["released_uA"] for q in active),
        max(q["pull_during_low_uA"] for q in active))


def control(emit):
    driver(emit)
    raw(emit)
    sensors(emit)
