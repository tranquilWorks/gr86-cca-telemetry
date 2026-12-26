"""Qualify the U202 raw-reset veto independently of the CPU and PG."""
from itertools import product
from math import exp,log,sqrt,inf
from csv import DictReader
from check import BASE,require

RAW=53600.
SEL=33200.
LINE=220.
TOP=3.49
LIMIT=.45-.03
TRIGGER=3.07*.985*.95
EXTRA=("C807","C808","C809","C813","C814","C815","C1410")
TIMER=.4+1.
FRACTION=.0125


def contacts(emit):
    # Treat unprogrammed MTMS as a tri-stated input with no weak pull.
    # The pad, U805, U802 S1/D1, selector 4 and contamination do not
    # all have the same leakage. Stress the two sides independently.
    table=[]
    for (a,b),tol,raw,permission,pullup in product(
            ((45300.,45300.),(51100.,40200.),(RAW,40200.),(RAW,24900.),(RAW,SEL),(54900.,39200.),(56200.,36500.)),
            (FRACTION,.025), (7.05,13.,13.5,15.,20.),(2.1,4.,4.5,6.,13.5),
            (1.e12,100000.,45000.)):
        r=a*(1+tol)
        d=b*(1+tol)
        link=LINE*1.033+4.5
        floating=(raw*1.e-6+TOP/pullup)/(1./r+1./pullup)
        isolated=permission*1.e-6*d
        # Once closed the exposure is shared. Include 13 uA plus
        # 0.5 uA on the source side and 4 uA on the selector side.
        # Open-drain and logic currents are additive. Charge the
        # half-microampere allowance only once on an intact connection.
        shared=min(permission,4.) if permission<=4.5 else permission
        current=(floating-d*1e-6*shared)/(1./(1./r+1./pullup)+d+link)
        on=d*(1.e-6*shared+current)
        host=on+link*current
        hi=(2.4-LINE*1.033*(permission*1.e-6))/(1.+link/(b*(1.-tol)))
        output=.346+link*(permission*1.e-6)
        row=dict(R808_ohm=a,R826_ohm=b,tolerance=tol,positive_source_uA=raw,
             isolated_selector_uA=permission,closed_selector_uA=shared,
             opposing_pullup_ohm=pullup,GPIO42_off_V=floating,
             U805_VIL_spare_mV=1000.*(.8-.03-floating),
             U802_13_open_V=isolated,U802_13_open_spare_mV=1000.*(LIMIT-isolated),
             U802_13_reclosed_V=on,U802_13_reclosed_spare_mV=1000.*(LIMIT-on),
             U805_reclosed_V=host,U805_reclosed_spare_mV=1000.*(.8-.03-host),
             permitted_low_spare_mV=1000*(LIMIT-output),
             permitted_high_spare_mV=1000*(hi-1.35-.03),
             series_DC_mA=1000*TOP/(LINE*.967),series_peak_mW=1.e3*TOP**2/(LINE*.967),
             gate_charge_pC=42.*TOP,gate_switch_pJ=42.*TOP*TOP,
             driver_load_uA=TOP*1.e6*(1./a+1./b)/(1.-tol)+raw+shared)
        table.append(row)
    emit("permission-DC",table)
    selected=[d for d in table if d["R808_ohm"]==RAW and d["R826_ohm"]==SEL and
              d["positive_source_uA"]<=13.5 and d["isolated_selector_uA"]<=4.5 and
              d["opposing_pullup_ohm"]>=1.e11 and d["tolerance"]<=FRACTION]
    keys=[k for k in selected[0] if k.endswith("_spare_mV")]
    require(min(q[k] for k in keys for q in selected)>0 and
            max(q["series_DC_mA"] for q in selected)<25. and
            any(q["U802_13_reclosed_spare_mV"]<0 for q in table if
                q["R808_ohm"]==RAW and q["opposing_pullup_ohm"]<1.e11),
                "MTMS contact and no-pull behaviour")
    print("SD permission off/drive",[(k,min(q[k] for q in selected)) for k in keys])


def swing(emit):
    # While S1 is held off, a high-start disconnection is followed by
    # any sequence of source edges. Each falling step cancels at least
    # the preceding positive one. Charge the opening injection AND one
    # entire rising step, even though release from high must fall first.
    # Ctotal includes C816, D1, SEL4, off transfer and board/probe load.
    # ±30 mV applies separately to the actual receiver. This is a model
    # of capacitive pickup, not a guaranteed transfer or Qinj ceiling.
    data=[]
    for r,tol,c,cx,q,leak in product((22600.,24900.,25500.,SEL,36500.,39200.,40200.,45300.),(FRACTION,.025),
                (20.,22.,24.,27.,28.,30.,33.,36.,38.,41.,42.,45.),(.57,1.01,1.5,2.),(2.,5.),(2.1,4.5,6.)):
        high=r*(1.+tol)
        bias=high*leak*1.e-6
        step=TOP*cx/c
        total=bias+step+q/c
        gap=LIMIT-bias-step
        flight=high*c*1.e-6*log((TOP+q/c-bias)/gap) if gap>0 else 1.e6
        required=r==SEL and tol==FRACTION and 28.<=c<=42. and cx<=1.50 and q<=2 and leak<=4.5
        data.append(dict(required=required,R826_ohm=r,tolerance=tol,total_pF=c,cross_pF=cx,
             open_pC=q,off_uA=leak,DC_V=bias,edge_V=step,standby_peak_V=total,
             low_hold_mV=1000*(LIMIT-total),absolute_negative_spare_mV=1000*(.50-.03-total),
             high_start_V=TOP+q/c+.03,RC_us=flight,release_with_80ns_us=.080+flight,
             within_4p8_us=flight+.08<=4.8))
    emit("permission-feedthrough",data)
    selected=[r for r in data if r["required"]]
    require(min(r["low_hold_mV"] for r in selected)>0 and
            max(r["release_with_80ns_us"] for r in selected)<4.8 and
            any(r["low_hold_mV"]<0 for r in data) and
            any(r["release_with_80ns_us"]>4.8 for r in data if r["R826_ohm"]==45300.),
            "arbitrary request edge and prior 45.3k control")
    # Alternative placing R828 between D1 and C816. The A/D step enters
    # the smaller capacitance before redistribution. Solve the two-C
    # differential mode analytically for a linear driving edge.
    alternatives=[]
    for src,edge,load in product((2.01,3.51,5.01,7.01),(.0,.25,.5,1.,2.,3.,5.,10.),(24.,28.,36.,42.)):
        tail=load-src
        tau=(LINE*1.033)*src*tail/load*.001
        f=1. if edge==0. else tau/edge*(1.-exp(-edge/tau))
        excursion=TOP*1.01/load*(1.+tail*f/src)
        alternatives.append(dict(isolated_D1_pF=src,total_pF=load,fall_ns=edge,tau_ns=tau,
            negative_step_V=excursion,absolute_negative_spare_mV=
            1000*(.50-.03-SEL*1.0125*4.5e-6-excursion)))
    emit("permission-series",alternatives)
    require(any(q["absolute_negative_spare_mV"]<0 and q["fall_ns"]==2. for q in alternatives),
            "unprotected D1 control")
    duration=max(r["release_with_80ns_us"] for r in selected)
    print("SD release",duration,"us, ±pickup spare",min(r["low_hold_mV"] for r in selected),"mV")
    return duration


def hold(cs,cr,link,shunt,load,start=TRIGGER,target=1.7):
    if not link:
        return shunt*(cs+cr)*log((start+shunt*load)/(target+shunt*load)), "lumped"
    # Csource to ground through the discharge path. All consumption in
    # the remote bank, including the socket. Hold for the FIRST crossing.
    a=(1./shunt+1./link)/cs
    b=1./(link*cr)
    u=a+b
    delta=sqrt(u*u-4*b/(shunt*cs))
    slow=(u-delta)/2.
    fast=(u+delta)/2.
    def one(v0,slope,bottom):
        gross=v0-bottom
        first=(slope+fast*gross)/delta
        left,right=0.,1.e4
        for j in range(48):
            t=.5*(left+right)
            if first*exp(-slow*t)+(gross-first)*exp(-fast*t)+bottom>target:
                left=t
            else:
                right=t
        return left
    return min((one(start,-start/(cs*shunt),-load*shunt),"source"),
               (one(start,-load/cr,-load*(link+shunt)),"remote"))


def allowance(emit,release):
    # Compare the previous 53/38 uF baseline with the installed seven
    # additional direct bypasses. Enter them once, without C806, C816,
    # any socket load capacitance, driver impedance or source drop credit.
    # Long previously-energized socket and backfeed are separate tests.
    with (BASE/"pull-decision-HOLD.csv").open() as f:
        data=[r for r in DictReader(f) if r["ON_ohm"]=="7680" and
                 r["SEL_ohm"]=="4530" and r["study"]!="5-30pF"]
    require(len(data)==6,"residual opening endpoint")
    floating=max(float(r["floating_latest_us"]) for r in data)
    deadline=release+.080+floating+.080
    require(deadline<=6.05,"reset to terminal")
    rows=[]
    for cs,cr,each,link,shunt,load in product((45.,53.,65.),(30.,38.,45.),
                         (0.,.02,.035,.05,.07),(.0,.12,.146,.19,.25),
                         (1.936,2.162,3.41),(.6616,.718,.7192,.720,.750,1.)):
        t,first=hold(cs,cr+len(EXTRA)*each,link,shunt,load)
        required=(cs>=53 and cr>=38 and link<=.19 and shunt>=2.162 and
                load<=.7192 and (each>=.035 or not link))
        rows.append(dict(required=required,local_uF=cs,base_remote_uF=cr,extra_per_site_uF=each,
             effective_remote_uF=cr+len(EXTRA)*each,link_ohm=link,shunt_ohm=shunt,load_A=load,
             initial_V=TRIGGER,reset_max_us=50.,MR_voltage_us=.4,MR_response_us=1.,
             permission_us=release,contact4_us=.08,float_us=floating,terminal_us=.08,
             raw_to_terminal_us=deadline,exit_us=t,first=first,
             spare_us=t-50.-TIMER-deadline,spare_at_6p05_us=t-50.-TIMER-6.05))
    emit("permission-residual",rows)
    fitted=[r for r in rows if r["required"]]
    require(min(q["spare_us"] for q in fitted)>2.8 and
            any(q["spare_us"]<2.8 for q in rows if q["local_uF"]==53 and
                q["base_remote_uF"]==38 and q["extra_per_site_uF"]==0. and q["load_A"]==.718),
             "split remote residual or no-bypass control")
    print("selector exit",deadline,"us, min remaining logic window",
          min(q["spare_us"] for q in fitted),"us")
    return min(q["spare_us"]+floating+.080 for q in fitted)
