"""E9.18 measured rail limits and power-off evidence. All input is mandatory."""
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
    check(number(r["en_over_vin_upper_V"])<=D("0.3"),"EN relative maximum")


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
            if i==0:
                check(min(rail,source)-2*err>D("3.11605"),"shutdown without powered baseline")
            else:
                check(r["reset_n"]=="0" and r["sd_active"]=="0","shutdown reset or traffic")
                check(number(r["en_over_vin_upper_V"])<=D("0.3"),"shutdown EN limit")
                low=max(rail,source)<=D("0.30")
                if not down and low:
                    check(time+2*tick<=4200,"late discharge")
                    down=True
                check(not down or low,"rail rebound")
            sd=number(r["sd_max_V"])+err
            check(r["sd_io_backfeed"]=="0" and err<=sd<=D("3.60"),"SD backfeed")
            check(not sd_down or sd<=D(".30"),"SD rebound")
            sd_down|=sd<=D(".30")
            check(r["restore_next"]==str(int(i==len(seq)-1)),"shutdown terminal event")
            last=time
        check(sd_down,"SD discharge before return")
        check(down and last-2*tick>=4200,"incomplete discharge")
    check(seen==CUTS,"missing power cut phase")


def reserve(r,mode,a,b,err):
    """Require measured charger availability across the credited 298 seconds."""
    vin,low,high,store=(number(r[k]) for k in
        ("u405_in_min_V","u405_out_min_V","u405_out_max_V","c407_max_V"))
    check(vin>=0 and 0<=low<=high and 0<=store and high+err<=D("3.78") and
          store+err<=D("3.78"),"GNSS charge envelope")
    if b<=-300 or (mode=="first" and b<=-2):
        check(store+err<=D("0.10"),"GPS store not empty")
    if mode=="retained" and b>-298 and a<0:
        check(vin-err>=D("4.60") and low-err>=D("3.42"),"GNSS charge interval")
