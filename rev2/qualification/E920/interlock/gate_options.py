"""Mounted-selector alternatives preserving size, duty and adverse phase endpoints."""
from itertools import product
from math import pi,log,sqrt
from check import BASE,require
from limits_io import charge_ns
from edge_budget import extremes
from csv import DictReader


def study(emit):
    rows=[]
    points=list(product((3.11605,3.46),(0.,.05)))
    _,_,de,dl,rd,_=extremes(points,40.,20.,16.)
    # Gate propagation is to VM under specified loading. Do not charge
    # another complete swing. Add the receiving-threshold tail from VM,
    # plus the host trace and a generic 2 ns uncertain aperture.
    for (part,cpd,delay,imax,cap,rate),damp,ca,cb,current,sel in product((
             ("74LVC1G08",16.,6.,24.,50.,10.),
             ("74LVC1G97",22.,7.9,24.,50.,10.),
             ("74AUP1G08",4.,8.3,4.,30.,200.),
             ("74AUP1G97",4.3,7.4,4.,30.,200.)),
            (0.,10.,22.,47.),(12.,16.,20.),(16.,20.,24.,30.,40.),(1.,2.),(15.,25.,35.)):
        t=[]
        for v,offset in points:
            local=v-offset
            source=50.+damp*1.033
            # Cover both input polarities up to 2.0 and down to 0.8.
            before=charge_ns(v,max(v-.8,2.)/v,ca,source,20.)
            after=.25*local*cb/(imax*current-.55)
            slow=.375*local*cb/(imax*current-.55)
            enable=4530.*1.0125*sel*.001/(local-2.)
            t.append((before+delay+after,slow,enable))
        late=max(x[0] for x in t)
        skew=2.
        hold=.45*1000./20.1+de-late-5.-skew
        launch=3.49*20.1*cpd
        # The published CPD value is typical. Charge it only once per
        # cycle. Even zero cost for a changed CL cannot hide CPD.
        row=dict(part=part,series_ohm=damp,input_pF=ca,output_pF=cb,selector_pF=sel,
                 drive_mA=imax*current,tpd_ns=delay,valid_CL=cb<=cap,
                 unbuffered_max_ns_V=rate,selector_ns_V=max(x[2] for x in t),
                 direct_rate_spare_ns_V=rate-max(x[2] for x in t),
                 resident_CPD_pF=cpd,CPD_uA=launch,CPD_vs_existing_uA=177.8078-launch,
                 switched_output_uA=3.49*20.1*cb,latest_ns=late,
                 clock_slew_margin_ns=10.-max(x[1] for x in t),H8_hold_margin_ns=hold,
                 H8_setup_margin_ns=.45*1000./20.1-dl-5.-skew,
                 receive_setup_ns=1000./20.1-late-rd-14.-skew,
                 pulse_spare_ns=.45*1000./20.1-late-10.-skew)
        rows.append(row)
    emit("clock-active",rows)
    for device in sorted({r["part"] for r in rows}):
        x=[r for r in rows if r["part"]==device and r["input_pF"]==16. and r["output_pF"]==20.
            and r["series_ohm"]==47. and r["selector_pF"]==25.]
        print(device,"slew, hold, pulse, CPD spare uA",
              *(min(r[k] for r in x) for k in ("clock_slew_margin_ns","H8_hold_margin_ns",
                       "pulse_spare_ns","CPD_vs_existing_uA")))
    require(all(r["CPD_vs_existing_uA"]<0. for r in rows)
           and max(r["direct_rate_spare_ns_V"] for r in rows if r["part"]=="74LVC1G08")<0.
           and min(r["clock_slew_margin_ns"] for r in rows if r["part"]=="74AUP1G08")<0.,
           "active veto power and loading")


def permission(emit):
    # TI TMUX1511 on a 50-ohm test fixture. Recover the series capacitor
    # that would produce the same OFF attenuation with all other coupling
    # set to zero. This is an analogy, not a measured capacitance limit.
    with (BASE/"parallel-HOLD.csv").open() as f:
        route=sum(float(x["image_proxy_pF"]) for x in DictReader(f) if x["net"]=="SD_PERMISSION")
    results=[]
    for (f,dB),scale,R,c,extra in product(((1.e5,-90.),(1.e6,-75.)),
            (1.,2.,5.,10.),(22600.,24900.,25500.,33200.,36500.,40200.),(24.,28.,30.,36.,42.),(0.,.2,.5,1.)):
        ratio=10.**(dB/20.)
        derived=1.e12*ratio/(2*pi*f*50.*sqrt(1.-ratio*ratio))
        added=route*scale
        load=derived+added+extra
        bias=R*1.0125*4.5e-6
        peak=bias+(3.49*load+2.)/c
        spare=.45-.03-peak
        div=.45-.03-bias-3.49*load/c
        off=.08+R*1.0125*c*1.e-6*log((3.49+2./c-bias)/div) if div>0 else 1.e6
        results.append(dict(rate_Hz=f,isolation_dB=dB,series_transfer_pF=derived,
           fringe_scale=scale,sum_copper_pF=added,extra_pin_pF=extra,installed_C_pF=c,
           effective_transfer_pF=load,resistor_ohm=R,open_peak_V=peak,
           low_hold_mV=spare*1000,off_us=off,clear_margin_us=4.8-off,
           available_for_injection_pC=div*c,available_above_board_pF=(.42-bias)*c/3.49-2./3.49-added))
    emit("permission-route",results)
    chosen=[r for r in results if r["effective_transfer_pF"]<=1.5 and r["resistor_ohm"]==33200. and r["installed_C_pF"]>=28.]
    require(min(r["low_hold_mV"] for r in chosen)>0. and max(r["off_us"] for r in chosen)<4.8 and
            min(r["low_hold_mV"] for r in results if r["resistor_ohm"]==40200. and
                r["effective_transfer_pF"]<=1.5)<0., "permission pickup and old trim")
