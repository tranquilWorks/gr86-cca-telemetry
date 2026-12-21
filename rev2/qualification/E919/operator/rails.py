"""E9.19 measured rail limits and power-off evidence. All input is mandatory."""
from decimal import Decimal as D
from itertools import groupby

FIELDS="source_dc_V source_peak_V u202_min_V return_mV ripple_mV rail_u_mV".split()
BOUNDS="source_dc_min_V source_peak_max_V u202_lower_V return_upper_mV ripple_upper_mV rail_error_mV".split()
CUTS="mount write sync rollover ble loss".split()


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def number(x):
    try:
        v=D(str(x))
    except ArithmeticError as exc:
        raise ValueError("invalid measured rail") from exc
    check(v.is_finite(),"nonfinite measured rail")
    return v


def envelope(r):
    # Measure at the source and directly at the SENSE pin relative to U202.2.
    # The separate return bound is diagnostic. Do not subtract it twice.
    check(not set(("bleed_mA","leak_mA","residual_mA","total_mA","error_mA")).intersection(r),
          "obsolete reservoir channels")
    dc,peak,pin,drop,ripple,u=(number(r[k]) for k in FIELDS)
    check(u>0 and ripple>=0 and dc<=peak,"invalid rail measurement")
    return dc-u/1000,peak+u/1000,pin-u/1000,abs(drop)+u,ripple+u,u


def ready(values):
    dc,peak,pin,drop,ripple,u=values
    return (dc>=D('3.28') and dc<=peak<=D('3.46') and D('3.11605')<pin<=D('3.46')
            and 0<=drop<=5 and 0<=ripple<=30 and u>0)


def reconcile(m,history):
    check(history,"missing measured rail dwell")
    for i,key in enumerate(BOUNDS):
        bound=(min if i in (0,2) else max)(r[i] for r in history)
        check(number(m[key])==bound,"unreconciled "+key)


def operating(r):
    # These simultaneous peak bounds include probe, alignment and path errors.
    check(not {"bulk_upper_mA","charge_upper_mA","c206_C","c206_u"}.intersection(r),
          "obsolete reservoir channels")
    check(D("3.11605")<number(r["u202_lower_V"])<=D("3.46")
          and 0<=number(r["return_upper_mV"])<=5,"U202 traffic margin")
    for name in "PAST":
        lo,hi=(number(r["v5"+name+"_"+end+"_V"]) for end in ("lower","upper"))
        check(D("4.9005")<=lo<=hi<=D("5.0995"),"5V service "+name)
    enable(r)


def discharge(rows,m):
    # Upper envelopes span the complete interval ending at each timestamp.
    # Require coverage through recovery with reset held and SD traffic absent.
    tick=number(m["time_uncertainty_ms"])*1000
    seen=[]
    for phase,stream in groupby(rows,lambda r:r["phase"]):
        seen.append(phase)
        seq=list(stream)
        check(len(seq)>=3 and number(seq[0]["t_us"])==0,"shutdown trigger")
        last=None
        down=sd_down=False
        for i,r in enumerate(seq):
            time=number(r["t_us"])
            err=number(r["error_V"])
            rail=number(r["bus_max_V"])+err
            source=number(r["source_max_V"])+err
            check(err>0 and err<=rail<=D("3.46") and err<=source<=D("3.46"),"shutdown extrema")
            check(i==0 or 0<time-last<=(100 if last<5500 else 1000),"shutdown trace gap")
            enable(r,True)
            if i==0:
                check(min(rail,source)-2*err>D("3.11605"),"shutdown without powered baseline")
            else:
                check(r["reset_n"]=="0" and r["sd_active"]=="0","shutdown reset or traffic")
                low=max(rail,source)<=D("0.30")
                if not down and low:
                    check(time+2*tick<=4200,"late discharge")
                    down=True
                check(not down or low,"rail rebound")
            sd=number(r["sd_max_V"])+err
            check(r["sd_io_backfeed"]=="0" and err<=sd<=D("3.60"),"SD backfeed")
            check(not sd_down or sd<=D(".30"),"SD rebound")
            if not sd_down and sd<=D(".30"):
                check(time+2*tick<=140000,"late SD discharge")
                sd_down=True
            check(r["restore_next"]==str(int(i==len(seq)-1)),"shutdown terminal event")
            last=time
        check(sd_down,"SD discharge before return")
        check(down and last-2*tick>=4200,"incomplete discharge")
    check(seen==CUTS,"missing power cut phase")


def enable(r,shutdown=False):
    """Guarded bounds, including uncertainty and all relative-edge error."""
    lo,delta,vin=(number(r[k]) for k in ("en_lower_V","en_over_vin_upper_V","vin_upper_V"))
    check(lo>=D("-.30"),"EN absolute minimum")
    check(delta<=D(".30"),"shutdown EN limit" if shutdown else "EN relative maximum")
    check(vin>=0 and lo<=vin+delta,"EN inconsistent bounds")
    if not shutdown or vin>=D("3.5"):
        check(lo>=0 and delta<=0,"powered EN outside recommendation")


# The outage trigger is GPS_3V3 removal. The retained 3V3_VIN reservoir and
# TPS709 output capacitor are distinct. Give no time credit for turnoff.
OFF=D(".025")
CHARGER=("u405_in_min_V u405_in_max_V u405_en_min_V u405_en_max_V "
         "u405_out_min_V u405_out_max_V c407_min_V c407_max_V "
         "r413_min_uA r413_max_uA r413_error_uA "
         "r412_drop_min_mV r412_drop_max_mV r412_error_mV").split()
TRACE="start_s end_s vin_min_V vin_max_V backup_min_V backup_max_V".split()+CHARGER


def floor(pin,error):
    check(pin-error>=D("2.05"),f"below 2.05 V at {pin-error:.7f} V with uncertainty")


def reserve(r,mode,a,b,err,state):
    """Check interval extrema, independent Kelvin channels and charge history."""
    check(set(r)==set(TRACE),"incomplete or extra GNSS channels")
    (vin,vmax,en,emax,low,high,cell,top,ineg,ipos,iu,drop,dmax,du)=(number(r[k]) for k in CHARGER)
    pin,peak=(number(r[k]) for k in ("backup_min_V","backup_max_V"))
    check(0<=vin<=vmax and vmax+err<=D("5.7") and 0<=en<=emax and emax+err<=D("3.46")
          and 0<=low<=high and high+err<=D("3.78") and 0<=cell<=top and top+err<=D("3.78"),
          "GNSS charge envelope")
    check(ineg<=ipos and 0<iu and 0<du<=1 and 0<=drop<=dmax,"GNSS current measurement")
    first=mode=="first"
    start=D(-2 if first else -300)
    if b<=start:
        check(max(vmax,emax,high,top)+err<=D(".10") and ineg<=0<=ipos,"GPS store not empty")
    if not first and b>-298 and a<0:
        check(vin-err>=D("4.60") and en-err>=D("2") and low-err>=D("3.42"),
              "GNSS charge interval")
    if a>=0:
        # Transition bins ending after a threshold must prove the limit
        # throughout, including the portion on the earlier side.
        if not first:
            floor(pin,err)
        if b>D(".010"):
            check(emax+err<=D(".30"),"charger enable during outage")
        if b>25:
            check(vmax+err<=D(".30"),"charger input during outage")
        if b>OFF:
            check(iu<=1 and ipos+iu<=0,"R413 recharge or unresolved current")
            check(ineg-iu>=-10,"R413 reverse leakage")
        check(vmax<=state.get("vin_ceiling",vmax)+2*err,"charger input rebound")
        state["vin_ceiling"]=min(state.get("vin_ceiling",vin),vin)
        if a>=OFF:
            check(drop>=du and dmax+du<=D("15.34005"),"R412 current envelope")
        # Non-increasing terminal voltage must be feasible for the whole
        # sequence. A chain of small rises cannot reset this running bound.
        check(top<=state.get("ceiling",top)+2*err,"C407 recharge")
        state["ceiling"]=min(state.get("ceiling",cell),cell)
        if a>=OFF:
            # Conservative terminal envelope. 150 uA cell, 10 uA board
            # including reverse leakage and 45 uA receiver. No double count.
            state.setdefault("origin",top)
            elapsed=b-OFF
            check(state["origin"]-cell<=2*err+D(".000164")+elapsed*D(".000205")/D(".2961"),
                  "C407 excess decay")
            state["draw"]=state.get("draw",0)+(b-a)*max(D(0),(drop-du)/D(340890))
            check(state["origin"]-cell+2*err+D(".000164")>=state["draw"]/D(".7943"),
                  "C407 missing discharge")
    if a>=start:
        check(ineg-iu>=-10 and ipos+iu<=D(22110),"R413 current envelope")
        # Aligned same-clock extrema on both ends of a passive resistor.
        # Independent extremum times differ, so test the feasible range
        # at matching low and high endpoints, never subtract both spans.
        for x in (cell-pin,top-peak):
            check((drop-du)/1000-2*err<=x<=(dmax+du)/1000+2*err,"inconsistent R412 drop")
        check(dmax+du<=D("15.34005"),"R412 current envelope")
        v=[i*r/D(1000000) for i in (ineg-iu,ipos+iu) for r in (171,189)]
        for x in (low-cell,high-top):
            check(min(v)-2*err<=x<=max(v)+2*err,"inconsistent R413 drop")
        if "previous" in state:
            prev_low,prev_high=state["previous"]
            check(cell<=prev_high+2*err+D(".018") and top>=prev_low-2*err-D(".018"),
                  "discontinuous C407 trace")
        if a<0:
            state["charge"]=state.get("charge",0)+(b-a)*max(D(0),ipos+iu)/D(1000000)
            check(top<=state["empty"]+2*err+D(".018")+state["charge"]/D(".2961"),
                  "impossible precharge")
    else:
        state["empty"]=top
    state["previous"]=cell,top
