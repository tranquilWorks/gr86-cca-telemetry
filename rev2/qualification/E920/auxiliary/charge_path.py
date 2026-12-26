"""Transient pressure at the TPS70936 input and the added series resistor."""
from itertools import product
from math import exp,log
from report import require


def assess(emit):
    life(emit)
    high=.022606+.0015
    rows=[]
    for lead,cap,Y,limit,extra,use in product((0.,.15,2.97,3.,3.30,3.63,3.70,4.,4.7),
              (3.30,7.70,11.20,15.40,22.,34.32,49.92,68.64),(4.55,4.60,4.67,4.70,5.10),(.150,.200,.320,.500,.525),
              (.0,.002,.02,.08,.12),((.0,.4),(3.2,25.),(10.,250.),(27.72,1500.))):
        # Conservative rectangular duration from a pure capacitive
        # charge deficit. Keep the full steady current simultaneously.
        q,gap=use
        a=limit-high
        length=q/a
        tau=cap*(lead+extra)
        branch=a*(1.-exp(-length/tau)) if tau else a
        d=extra/(lead+extra) if tau else 0.
        i=high+branch*(1.-d)+d*a
        # R at DC, series capacitor ESR as a divider at a step.
        loaded=Y-high*lead
        dip=(i-high)*lead
        floor=loaded-dip
        dc=(loaded-4.6)
        settle=(tau*log(dip/dc) if dc>0 and dip>dc else 0. if dc>0 else 1.e6)
        rows.append(dict(R415_ohm=lead,C408_uF=cap,Y_V=Y,pulse_mA=1.e3*limit,ESR_ohm=extra,
               charged_uC=q,sample_after_us=gap,duration_us=length,RC_us=tau,
               supply_peak_mA=1000.*i,input_low_V=floor,operating_spare_mV=1.e3*(floor-2.70),
               during_pulse_650mV_spare_mV=1.e3*(floor-3.42-.650),steady_V=loaded,
               steady_spare_mV=1.e3*dc,post_pulse_to_4p6_us=settle,
               active_power_mW=1.e3*high**2*lead,stress_peak_W=i*i*lead,
               pulse_plus_recharge_uJ=lead*(i+high)*q,
               lifetime_override=lead>3.70))
    emit("R415-drive",rows)
    installed=[r for r in rows if 2.97<=r["R415_ohm"]<=3.70 and r["C408_uF"]>=7.70]
    running=[r for r in installed if r["Y_V"]>=4.70]
    lo=lambda k:min(r[k] for r in running)
    hi=lambda k:max(r[k] for r in running)
    require(lo("steady_spare_mV")>10. and lo("operating_spare_mV")>0. and
        hi("post_pulse_to_4p6_us")+hi("duration_us")<1500. and
        min(r["operating_spare_mV"] for r in installed)>0.
        and lo("during_pulse_650mV_spare_mV")<0. and
        min(r["steady_spare_mV"] for r in rows)<0.,"GNSS lead dropout and controls")
    print("R415 at Y >=4.70, steady and transient input spare mV, post recovery us",
          lo("steady_spare_mV"),lo("operating_spare_mV"),hi("post_pulse_to_4p6_us"))
    # Unpowered EN. Probe Y charging with an empty C408. Include direct
    # hot-plug, despite normal U152 slope control, and abrupt discharge.
    ramps=[]
    for r,c,span,rail,temp in product((2.97,3.30,3.63,3.70),
            (7.70,11.20,15.40,22.,34.32,49.92,68.64),(.0,10.,100.,500.,1000.,1200.,1700.,3000.,5000.,10000.,15000.,4.7*16883.25,5.1*31411.25),
              (4.70,5.10),(70.,85.,105.,125.)):
        tau=r*c
        amps=rail/r if span==0 else c*rail/span*(1.-exp(-span/tau))
        p=r*amps**2
        rating=.5*(155.-temp)/85.
        ramps.append(dict(series_ohm=r,bypass_uF=c,rise_us=span,Y_V=rail,T_C=temp,
              tau_us=tau,peak_mA=amps*1.e3,peak_W=p,DC_W=rating,power_spare_W=rating-p,
              terminal_105C_spare_W=1.5-p,hot_plug_uJ=.5*c*rail*rail,voltage_drop_V=amps*r,
              recovery_to10mV_us=tau*max(0.,log(r*amps/.010)),supply_R_limit=rail/.20))
    emit("R415-ramp",ramps)
    require(min(r["power_spare_W"] for r in ramps if r["rise_us"]>=1700.
          or (r["bypass_uF"]<=34.32 and r["rise_us"]>=1000.))>0.
       and min(r["terminal_105C_spare_W"] for r in ramps if r["rise_us"]>=1000.)>0.
       and any(r["power_spare_W"]<0 for r in ramps if r["rise_us"]==1000. and r["bypass_uF"]>34.32)
       and max(r["hot_plug_uJ"] for r in ramps)<894.
       and any(r["power_spare_W"]<0 for r in ramps),"inrush and overload controls")
    # The regulator feeding a constant-power or current load needs a
    # bounded input impedance. Test both limiting linearized cases.
    small=[]
    for r,c,Y,load,depth in product((2.97,3.70,4.7),(7.70,11.20,15.4,34.32,49.92,68.64),
               (4.55,4.70,5.1),(high,.05,.15,.32,.50),(.0,1.,2.)):
        pin=Y-load*r
        ratio=depth*r*load/pin
        small.append(dict(R_ohm=r,C_uF=c,Y=Y,steady_A=load,constant_power_scale=depth,
               predicted_local_V=pin,source_load_ratio=ratio,small_signal_margin=1.-ratio,
               unloaded_pole_Hz=1.e6/(6.283185307179586*r*c),
               effective_pole_Hz=1.e6*(1.-ratio)/(6.283185307179586*r*c)))
    emit("R415-source",small)
    require(min(r["small_signal_margin"] for r in small if r["R_ohm"]<=3.7 and
           r["steady_A"]<=.05)>.90 and min(r["small_signal_margin"] for r in small)<0.,
            "first-order load hypothesis")


def life(emit):
    from split import feed
    # Vishay 20043, Rev.17-Mar-26, pp.7–8. Stresses below are
    # qualification limits on separate samples. Preserve arithmetic
    # combinations and an additional interval accumulated in sequence,
    # even when the inferred change becomes operationally unacceptable.
    terms={
        "initial":(.01,0.),"temperature":(.0125,0.),
        "reflow":(.005,.05),"1000h":(.02,.1),"8000h":(.04,.1),
        "damp":(.01,.05),"thermal":(.01,.05)}
    common=["initial","temperature"]
    tests=[[],["reflow"],["1000h"],["8000h"],["reflow","1000h"],
              ["reflow","8000h"],["reflow","8000h","damp"],
              ["reflow","8000h","damp","thermal"]]
    rows=[]
    for tail,cop in product(tests,(0.,.025,.056,.136)):
        group=common+tail
        linear=sum(3.30*terms[tag][0]+terms[tag][1] for tag in group)
        lo,hi=3.30,3.30
        for tag in group:
            tol,ohms=terms[tag]
            lo=lo*(1.-tol)-ohms
            hi=hi*(1.+tol)+ohms
        low=min(3.30-linear,lo)+cop
        high=max(3.30+linear,hi)+cop
        responses=[feed(x,y,a,b,r) for x,y,a,b,r in product((7.70,34.32),(7.70,34.32),
                   (.002,.12),(.002,.18),(low,high))]
        pressure=max(t+s for _,_,t,s in responses)
        rows.append(dict(factors=" ".join(group),route_mOhm=cop*1.e3,linear_mOhm=linear*1.e3,
                  end_low_ohm=low,end_high_ohm=high,guard_3_ohm_mOhm=1.e3*(low-3.),
                  low_2p97_mOhm=1.e3*(low-2.97),high_3p70_mOhm=1.e3*(3.70-high),
                  extension_2p90_mOhm=1.e3*(low-2.90),extension_3p90_mOhm=1.e3*(3.90-high),
                  gate_headroom_mV=1.e3*(.10-.024106*high),
                  pulse_min_V=min(q[0] for q in responses),restore_us=pressure))
    emit("R415-life",rows)
    single=[r for r in rows if r["factors"].endswith("temperature 8000h") and r["route_mOhm"]<=56.]
    stacked=[r for r in rows if r["factors"].endswith("reflow 8000h")]
    require(len(single)==3 and min(min(q["low_2p97_mOhm"],q["high_3p70_mOhm"]) for q in single)>0.
         and min(min(q["extension_2p90_mOhm"],q["extension_3p90_mOhm"]) for q in stacked)>0.
         and min(q["guard_3_ohm_mOhm"] for q in single)<0.
         and min(q["low_2p97_mOhm"] for q in stacked)<0.
         and min(q["extension_2p90_mOhm"] for q in rows)<0.,
         "endurance and unsupported stacked exposures")
    # A DMM or fixture must include the actual assembly path. A source
    # terminal under 105 C and the film under 155 C are separate checks.
    tests=[]
    for temp,cycles,R in product((70.,85.,105.,125.),(1.,5.,10.,100.,1000.,2000.,5000.),
                                       (2.9,2.97,3.,3.70,3.90)):
        high=.024106
        # I(t)^2 - I0^2 <= (Ipk+I0)*(I(t)-I0) for one
        # charge pulse without undershoot. An energy credit for ESR
        # heating elsewhere would reduce R415 heat and is not taken.
        pulse=R*(.525+high)*27.72
        watts=high**2*R+cycles*pulse*1.e-6
        allowed=.50*(155.-temp)/85.
        tests.append(dict(T_C=temp,frequency_Hz=cycles,R_ohm=R,pulse_uJ=pulse,
          instantaneous_W=.525**2*R,peak_to_terminal105_W=1.5-.525**2*R,
          average_mW=1000*watts,derated_ambient_W=allowed,
          spare_W=allowed-watts,max_frequency_Hz=(allowed-high**2*R)*1.e6/pulse))
    emit("R415-thermal",tests)
    require(min(t["spare_W"] for t in tests if t["frequency_Hz"]<=2000.)>0.
        and min(t["peak_to_terminal105_W"] for t in tests)>0.
        and min(t["spare_W"] for t in tests)<0.,"R415 thermal and repetitive controls")
