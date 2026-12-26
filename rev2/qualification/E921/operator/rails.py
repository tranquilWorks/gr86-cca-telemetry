"""E9.21 measured rail limits and power-off evidence. All input is mandatory."""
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
    # The inherited u202_* channels use the lower of the local U1402.5 and U202.1
    # SENSE values above their own grounds. Require each independently at startup.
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
    check(tick>0,"shutdown timing uncertainty")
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
            # This is a separate scope window, not the residual at F1
            # restoration. U154 can hold EN low for another 140–560 ms.
            # Record the worst pre-edge sample at R153.1, including the
            # entire alignment uncertainty, on the one terminal record.
            fields=(r.get("en_prebias_max_V"),r.get("en_prebias_error_V"))
            if i==len(seq)-1:
                check(all(x not in (None,"") for x in fields),"missing restart prebias")
                bias,du=map(number,fields)
                check(bias>=0 and du>0 and bias+du<=D(".100"),"restart prebias")
            else:
                check(fields==("",""),"premature restart prebias")
            last=time
        check(sd_down,"SD discharge before return")
        check(down and last-2*tick>=4200,"incomplete discharge")
        # A low early sample cannot exclude a rebound later in the
        # 140 ms window. Include both slow endpoints and the separate
        # fast-edge error. RAW stays low through restoration plus the
        # minimum U202 delay, even if all other ramps were instantaneous.
        edge=number(seq[0]["fast_err_ns"])
        off=number(seq[0]["on_low_ns"])+edge
        check((last-2*tick)*1000>=140000000+off,"incomplete SD coverage")
        check(number(seq[0]["raw_return_ns"])-edge>=(last+2*tick)*1000+180000000,
              "U1402 reset GPIO permission")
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
         "r412_drop_min_mV r412_drop_max_mV r412_error_mV "
         "r412_ohm r412_error_ohm c406_upper_nF c406_fall_upper_V_s").split()
# Independently characterized, installed extrema over the entire capture.
# PG and EN times are signed offsets from the GPS_3V3 trigger. Error includes
# channel skew and trigger alignment. The earliest possible disable wins.
RAW="raw_fell raw_edge_us".split()
TAIL=("pg_edge_us en_edge_us edge_error_us c409_min_uF c409_max_uF c409_error_uF "
      "c409_esr_ohm c409_esr_error_ohm c407_esr_ohm c407_esr_error_ohm "
      "c406_measured_max_nF c406_error_nF r413_ohm r413_error_ohm r414_kohm r414_error_kohm").split()
# Characterization over the complete startup. Measurements and error bounds
# occupy only the discharged row. Zero-fill these channels in subsequent
# rows to avoid passing inconsistent per-bin characterizations.
GATE=(
    "r415_min_mohm r415_max_mohm r415_error_mohm c408_min_nf c408_max_nf c408_error_nf "
    "c411_min_nf c411_max_nf c411_error_nf c408_path_uohm c411_path_uohm gps_path_error_uohm "
    "gps_sense_ns gps_pg_ns gps_raw_ns gps_first_ns gps_valid_ns gps_epoch_error_ns gps_skew_ns "
    "gps_hold_uv gps_peak_uv gps_input_uv gps_input_1500_uv gps_input_2000_uv gps_error_uv "
    "gps_recover_ns gps_recover_error_ns gps_excess_end_ns gps_window_ns gps_probe_error_ns gps_spikes "
    "gps_peak_ua gps_100ns_ua gps_1us_ua gps_peak_error_ua r415_peak_ua r415_error_ua "
    "r128_peak_ua r128_error_ua c409_start_nc c409_error_nc "
    "gps_injection_na gps_injection_error_na gps_orphan_ns gps_orphan_error_ns gps_lift_uv gps_lift_error_uv gps_gate_load_ff gps_gate_error_ff"
).split()


def charge_start(r,state,a,b,start,err,vin,vmax,en,emax,low,high,top):
    g={k:number(r[k])for k in GATE}
    if b!=start:
        check(not any(g.values()),"misplaced GPS gate capture")
    else:
        q=g["r415_error_mohm"]
        check(q>0 and 3000+q<=g["r415_min_mohm"]<=g["r415_max_mohm"]<=3700-q,
              "R415 installed resistance")
        q=g["c408_error_nf"]
        check(q>0 and 7700+q<=g["c408_min_nf"]<=g["c408_max_nf"]<=34320-q,
              "C408 installed capacitance")
        q=g["c411_error_nf"]
        check(q>0 and 7700+q<=g["c411_min_nf"]<=g["c411_max_nf"]<=34320-q,
              "C411 installed capacitance")
        q=g["gps_path_error_uohm"]
        check(q>0 and 2000+q<=g["c408_path_uohm"]<=120000-q and
              2000+q<=g["c411_path_uohm"]<=180000-q,"GNSS reservoir paths")
        sense,pg,raw,first,valid,epoch,skew=(g["gps_"+x+"_ns"]for x in
            ("sense","pg","raw","first","valid","epoch_error","skew"))
        # Shared epoch uncertainty applies to the interval alignment and
        # supervisor release. Measure relative gate propagation on the same
        # high-speed acquisition with independent per-edge skew bounds.
        check(epoch>=skew>0 and sense>=epoch and pg>=epoch and
              180000000+2*epoch<=raw-sense<=420000000-2*epoch and
              valid+epoch+2000000<=2000000000,"GNSS delayed reset")
        check(max(pg,raw)+2*skew<=first<=valid and valid-max(pg,raw)+2*skew<=100,
              "GNSS gate order")
        u=g["gps_error_uv"]
        check(u>0 and 0<=g["gps_hold_uv"]<=300000-u and
              2000000+u<=g["gps_peak_uv"]<=3460000-u and g["gps_spikes"]==0,
              "GNSS gate excursion")
        q=g["gps_injection_error_na"]
        f=g["gps_gate_error_ff"]
        check(q>0 and 0<=g["gps_injection_na"]<=2300-q and
              0<f<g["gps_gate_load_ff"]<=50000-f,"GNSS gate loading")
        t,e=g["gps_orphan_ns"],g["gps_orphan_error_ns"]
        lift_error=g["gps_lift_error_uv"]
        check(0<2*e<t<=20000-2*e and 0<lift_error and 0<=g["gps_lift_uv"]<=30000-lift_error,
              "GNSS passive shutdown")
        # Preserve both windows. Any shortfall at 1.5 ms needs explicit
        # engineering review, even if the full 2 ms interval succeeds.
        t,dt=g["gps_recover_ns"],g["gps_recover_error_ns"]
        # The power input probe has its own voltage calibration.
        # Never reuse the independent ground-lift uncertainty here.
        input_error=g["gps_error_uv"]
        pulse,early,late=(g["gps_input"+s+"_uv"]for s in ("","_1500","_2000"))
        check(0<dt<=t and t+dt<=2000000 and 2700000+input_error<=pulse<=min(early,late)
              and max(early,late)<=5700000-input_error and late>=4600000+input_error,
              "GNSS input pulse")
        check(early>=4600000+input_error and t+dt<=1500000,"GNSS 1.5 ms review hold")
        q=g["gps_probe_error_ns"]
        check(0<q and g["gps_window_ns"]-2*q>=2000000,
              "GNSS short pulse capture")
        # Each suffix on one continuous record contains the entire later
        # suffix. A pair of valid voltage samples cannot exclude a late dip.
        end,window=g["gps_excess_end_ns"],g["gps_window_ns"]
        check(early<=late,"GNSS recovery order")
        check(end>2*q and window-end>=2000000+2*q and
              first+epoch+window+2*q<=2000000000,"GNSS late tail coverage")
        peak=g["gps_peak_ua"]
        q=g["gps_peak_error_ua"]
        # Distinct branch currents. C408 sources part of the charging
        # peak and can recharge after it. Never sum unaligned maxima.
        check(0<q<g["gps_1us_ua"]<=g["gps_100ns_ua"]<=peak<=500000-q,
              "GNSS output peak")
        i,j=g["r415_peak_ua"],g["r128_peak_ua"]
        di,dj=g["r415_error_ua"],g["r128_error_ua"]
        check(0<di<i and 0<dj<j and i-di<=j+dj<=930000,
              "GNSS total peak")
        c,u=g["c409_start_nc"],g["c409_error_nc"]
        minimum=(state["tail"][3]-state["tail"][5])*(D("3.42")-D(".1"))*1000
        check(0<u<c and minimum<=c-u and c+u<=27720 and
              c-u<=(peak+q)*(1500000+dt)/1000000,
              "GNSS output charge")
        base=D(1000000000)
        check(pulse+g["gps_error_uv"]+(g["r415_max_mohm"]+g["r415_error_mohm"])*(i+di)/1000>=4700000,
              "R415 peak inconsistent")
        # The wide possible recording is for coverage and sampling checks.
        # Use only the intersection guaranteed by both timing errors for KCL.
        timing=epoch+2*g["gps_probe_error_ns"]
        state["gps_capture_end"]=start+(first+timing+window)/base
        state["gps_kcl"]=(start+(first+timing)/base,start+(first-timing+window)/base,
                          peak+q,g["gps_100ns_ua"]+q,g["gps_1us_ua"]+q)
        check(window>2*timing+1000,"GNSS missing common capture")
        # A single monotone C409 charge cannot exceed this even with a
        # zero start. A positive integral with extra cycles requires review
        # of the raw, signed trace before it can be reduced to this format.
        check(c-u<=(state["tail"][4]+state["tail"][5])*3780,
              "C409 multiple charges or inconsistent startup")
        state["gate"]=(start+(first-epoch)/base,start+(valid+epoch)/base,
                       start+(valid+epoch+2000000)/base,
                       (pulse-g["gps_error_uv"])/1000000,(g["gps_peak_uv"]+g["gps_error_uv"])/1000000)
        return
    if a<start or b>0:
        return
    earliest,latest,steady,minimum,maximum=state["gate"]
    if a>=latest:
        check(emax<=maximum+err and (a>=steady or vin+err>=minimum),"GNSS pulse mismatch")
    if a<max(steady,state["gps_capture_end"]) and b>earliest:
        check(b-a<=D(".001"),"GNSS coarse startup")
    if b<=earliest:
        check(emax+err<=D(".30") and max(high,top)+err<=D(".10"),
              "GNSS early charge")
    elif a>=latest:
        check(vin-err>=D("2.70") and en-err>=2,"GNSS startup interval")
        if a>=steady:
            check(vin-err>=D("4.60") and low-err>=D("3.42"),"GNSS charge interval")
        elif a>=latest+D(".0015"):
            check(vin-err>=D("4.60"),"GNSS late charge dip")


LEAK=("u405_source_max_uA u405_source_error_uA other_sink_max_uA other_sink_error_uA").split()
TRACE="start_s end_s vin_min_V vin_max_V backup_min_V backup_max_V".split()+CHARGER+TAIL+RAW+GATE+LEAK


def charger_tail(r,state,a,b):
    limits=tuple(number(r[k]) for k in TAIL)
    pg,en,u,lo,hi,ce,e9,de9,e7,de7,c6,dc6,r3,dr3,r4,dr4=limits
    fell,raw=(number(r[k])for k in RAW)
    check(fell in (0,1) and (fell or raw==0),"GNSS reset observation")
    start=min(D(0),pg-u,en-u,raw-u if fell else D(0))
    check(state.setdefault("raw",(fell,raw))==(fell,raw),"inconsistent GPS reset")
    check(u>0 and start>-10000 and max(pg,en)+u<=10000+start,"GNSS disable timing")
    check(0<ce and D("1.5")<=lo-ce<=lo<=hi and hi+ce<=D("7.332"),"C409 installed capacitance")
    check(e9>=0 and de9>0 and e9+de9<=D(".20"),"C409 ESR")
    check(e7>=0 and de7>0 and e7+de7<=D(".80"),"C407 ESR")
    check(0<dc6<c6 and c6+dc6<=156,"C406 installed capacitance")
    check(dr3>0 and 171<=r3-dr3<=r3+dr3<=189,"R413 installed resistance")
    check(dr4>0 and 967<=r4-dr4<=r4+dr4<=1033,"R414 installed resistance")
    check(state.setdefault("tail",limits)==limits,"inconsistent GNSS characterization")
    forward,df,sink,ds=(number(r[k]) for k in LEAK)
    if b<=0:
        check(forward==df==sink==ds==0,"off-only GNSS channels")
    if a>=0:
        check(min(forward,sink)>=0 and min(df,ds)>0,"GNSS leakage measurement")
        # No netting residual source against R414 or disabled sink. Any
        # crossing bin must meet the later requirement for its entire span.
        if b*1000000>10000+start:
            check(forward+df<=D(".25"),"U405 residual source")
            check(sink+ds<=4,"GNSS disabled sinks")
    return start/D(1000000)



def available(span,raw,short,long):
    """Favour the source. Tile 1 us windows, 100 ns windows, then the remainder."""
    micros,tail=divmod(span*10**9,1000)
    tenths,tail=divmod(tail,100)
    return (long*1000*micros+short*100*tenths+raw*tail)/D(10**9)


def startup_balance(state,a,b,low,high,err,ineg,ipos,iu):
    """Necessary signed U405 output balance on every contiguous observed window.

    Clip even the two edge bins. Power-up is short, so carry all starts and
    tile each complete interval once. This avoids crediting a fresh reservoir
    or a fresh high peak for the remainder in every bin of a longer window.
    """
    first,last,*bounds=state["gps_kcl"]
    a,b=max(a,first),min(b,last)
    if a>=b:
        return
    _,_,_,lo,hi,ce,e9,de9,*_,r4,dr4=state["tail"]
    # Positive R413 leaves U405.5. Ignore other sinks to favour the source.
    # uA * s = uC. Include R414 at the lowest current consistent with the bin.
    drain=ineg-iu+max(D(0),low-err)*1000/(r4+dr4)
    # Internal electrode can differ from the terminal by the ESR step.
    # The high bound at entry and low bound at exit oppose a rejection.
    supply=bounds[0]
    kick=max(abs(supply-drain),abs(ipos+iu+(high+err)*1000/(r4-dr4)))*(e9+de9)/D(10**6)
    high=min(D("3.78"),high+err+kick)
    low=max(D(0),low-err-kick)
    starts=state.setdefault("gps_starts",[])
    total=state.get("gps_demand",D(0))
    starts.append((a,total,high))
    total+=(b-a)*drain
    state["gps_demand"]=total
    for t,before,upper in starts:
        delta=low-upper
        change=delta*((hi+ce) if delta<0 else (lo-ce))
        check(total-before+change<=available(b-t,*bounds),"GNSS startup supply deficit")


def local_charge(r,state,a,b,low,high,err,ineg,ipos,iu):
    """Necessary continuous C409 charge balance once isolation is required.

    Positive R413 current leaves node U405.5. R414 and local sink also
    discharge C409. Oppose all tolerances, charging and external load.
    Treat the whole external allocation as potentially local here, never
    subtract it twice. A lower terminal can be driven by remote loads too.
    """
    _,_,_,lo,hi,ce,e9,de9,*_,r4,dr4=state["tail"]
    forward,df,sink,ds=(number(r[k]) for k in LEAK)
    minimum=ineg-iu+max(D(0),low-err)*1000/(r4+dr4)-(forward+df)
    maximum=ipos+iu+(high+err)*1000/(r4-dr4)+sink+ds
    # µA / µF = V/s. Bound the internal electrode swing independently
    # from the measured terminal voltage, including the full ESR kick.
    kick=max(abs(minimum),abs(maximum))*(e9+de9)/D(1000000)
    vmin,vmax=low-err-kick,high+err+kick
    prior=state.get("c409",(vmin,vmax))
    lower,upper=max(vmin,prior[0]),min(vmax,prior[1])
    check(lower<=upper,"C409 discontinuity")
    lower=max(vmin,lower-(b-a)*maximum/((lo-ce) if maximum>=0 else (hi+ce)))
    upper=min(vmax,upper-(b-a)*minimum/((hi+ce) if minimum>=0 else (lo-ce)))
    check(lower<=upper,"C409 charge consistency")
    state["c409"]=(lower,upper)


def floor(pin,error):
    check(pin-error>=D("2.05"),f"below 2.05 V at {pin-error:.7f} V with uncertainty")


def receiver(drop,dmax,du,resistance,u,c,slew):
    """Upper Kelvin drop uses the *minimum* resistance, including metrology.

    Falling VBACKUP lets local C406 source part of the U401 current. No
    credit for charging it. The resistor branch is the draw from C407.
    """
    low,high=resistance-u,resistance+u
    check(u>0 and D("319.11")<=low<=high<=D("340.89"),"R412 calibration")
    check(c>=156 and slew>=0,"C406 discharge bound")
    check((dmax+du)*1000<=45*low,"R412 current envelope")
    check((dmax+du)*1000+c*slew*low/1000<=45*low,"U401 current with C406")
    return max(D(0),drop-du)/(high*1000)


def fall_window(state,a,b,pin,peak,err,slew):
    """Bound the least possible VBACKUP surviving to the next bin.

    A later minimum cannot fall faster than the integrated falling-slew
    limits allow. The maximum may follow the minimum inside one bin,
    including during charging. Carry the tightest start across all earlier
    bins, using each endpoint's own voltage error just once.
    """
    budget=(b-a)*slew
    lower=state.get("pin_floor",pin-err)
    check(lower<=peak+err and lower-budget<=pin+err,"C406 infeasible fall")
    state["pin_floor"]=max(pin-err,max(peak-err,lower)-budget)


def window(state,a,b,cell,top,err,minimum_A):
    """Test every contiguous window, including each bin and the full record.

    For any i <= j, Vmax[i] - Vmin[j] is bounded by Qmax(i..j)/Cmin
    plus one ESR step and two endpoint errors. Conversely it must cover
    at least Qmin(i..j)/Cmax less the same allowance. Carry the most
    restrictive start for each inequality. Never add errors per bin.
    """
    allowance=2*err+D(".000164")
    high_rate=D(".000205")
    cmin,cmax=D(".2961"),D(".7943")
    before=state.get("draw",D(0))
    # Keep comparisons in charge units to avoid rounding a repeating slope.
    upper=top*cmin+a*high_rate
    lower=top*cmax+before
    state["most"]=max(state.get("most",upper),upper)
    state["least"]=min(state.get("least",lower),lower)
    state["draw"]=before+(b-a)*minimum_A
    check(state["most"]<=(cell+allowance)*cmin+b*high_rate,"C407 excess decay")
    check(state["least"]>=(cell-allowance)*cmax+state["draw"],"C407 missing discharge")


def reserve(r,mode,a,b,err,state):
    """Check interval extrema, independent Kelvin channels and charge history."""
    check(set(r)==set(TRACE),"incomplete or extra GNSS channels")
    (vin,vmax,en,emax,low,high,cell,top,ineg,ipos,iu,drop,dmax,du,resistance,u,c,slew)=(number(r[k]) for k in CHARGER)
    pin,peak=(number(r[k]) for k in ("backup_min_V","backup_max_V"))
    check(0<=vin<=vmax and vmax+err<=D("5.7") and 0<=en<=emax and emax+err<=D("3.46")
          and 0<=low<=high and high+err<=D("3.78") and 0<=cell<=top and top+err<=D("3.78"),
          "GNSS charge envelope")
    check(ineg<=ipos and 0<iu and 0<du<=1 and 0<=drop<=dmax,"GNSS current measurement")
    check(state.setdefault("calibration",(resistance,u,c))==(resistance,u,c),"inconsistent GNSS calibration")
    check(not a<OFF<b,"split GNSS isolation interval")
    disable=charger_tail(r,state,a,b)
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
        if b>D(".010")+disable:
            check(emax+err<=D(".30"),"charger enable during outage")
        if b>25:
            check(vmax+err<=D(".30"),"charger input during outage")
        if b>OFF+disable:
            check(iu<=1 and ipos+iu<=0,"R413 recharge or unresolved current")
            check(ineg-iu>=-10,"R413 reverse leakage")
        check(vmax<=state.get("vin_ceiling",vmax)+2*err,"charger input rebound")
        state["vin_ceiling"]=min(state.get("vin_ceiling",vin),vin)
        if a>=OFF:
            check(drop>=du,"R412 current envelope")
        # Non-increasing terminal voltage must be feasible for the whole
        # sequence. A chain of small rises cannot reset this running bound.
        check(top<=state.get("ceiling",top)+2*err,"C407 recharge")
        state["ceiling"]=min(state.get("ceiling",cell),cell)
    if a>=start:
        check(ineg-iu>=-10 and ipos+iu<=D(22110),"R413 current envelope")
        # Aligned same-clock extrema on both ends of a passive resistor.
        # Independent extremum times differ, so test the feasible range
        # at matching low and high endpoints, never subtract both spans.
        for x in (cell-pin,top-peak):
            check((drop-du)/1000-2*err<=x<=(dmax+du)/1000+2*err,"inconsistent R412 drop")
        minimum=receiver(drop,dmax,du,resistance,u,c,slew)
        if a>=OFF:
            # The reverse component is included in the 10 uA board budget.
            # Only its guaranteed minimum enters the lower draw estimate.
            window(state,a,b,cell,top,err,minimum-(ipos+iu)/D(1000000))
        r3,dr3=state["tail"][12:14]
        v=[i*r/D(1000000) for i in (ineg-iu,ipos+iu) for r in (r3-dr3,r3+dr3)]
        for x in (low-cell,high-top):
            check(min(v)-2*err<=x<=max(v)+2*err,"inconsistent R413 drop")
        if a>=OFF:
            local_charge(r,state,a,b,low,high,err,ineg,ipos,iu)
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
    if a>=start:
        fall_window(state,a,b,pin,peak,err,slew)
    charge_start(r,state,a,b,start,err,vin,vmax,en,emax,low,high,top)
    if start<=a<0:
        startup_balance(state,a,b,low,high,err,ineg,ipos,iu)
    state["previous"]=cell,top
