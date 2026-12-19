"""C407 service-cycle challenge independent of the empty-start envelope.

Apply the linear law only down to the 2 V retention boundary. Quoted OFF
intervals are hypothetical tests. Verify the actual duty including a long
idle period and charge from empty. No 150 uA pulse allowance is inferred.
"""
from math import exp, expm1, sqrt
import os
from pathlib import Path
import re
import subprocess
import tempfile

from results import HOME, read, table, require

OUT = HOME / "checks/power"
# Powered seconds, unpowered seconds. The 2/10 repeat is indefinite here,
# distinct from the original five crank intervals after a five minute charge.
CASES = ((2, 10), (300, 10), (300, 300), (300, 1800), (1200, 600), (1800, 1800))


def evaluate(k, row, on, off):
    raw, diode, cap, esr, rs, link, rtc, loss = (
        float(row[key]) for key in ("rail_V", "diode_V", "C_F", "ESR_ohm", "source_ohm",
                                     "R412_ohm", "rtc_uA", "leak_uA"))
    a, b = 1e-6*rtc, 1e-6*loss
    rp = link + esr
    total = rs + rp
    tau = cap*total
    asymptote = raw-diode-rs*a-total*b
    filled = -expm1(-on/tau)
    # x is internal voltage just before reconnect. A complete cycle carries
    # x to x + (asymptote - x)*filled - d. At the boundary require the pin
    # to remain at 2 V with the RTC current traversing the ESR and R412.
    d = off*(a+b)/cap
    critical = 2+rp*a
    first = (filled*asymptote-critical)*cap/(a+b)
    periodic = (asymptote-critical)*filled*cap/(a+b)
    # Beyond about 37 time constants the difference of the two times
    # rounds to zero in binary64. Check the positive difference directly.
    gap = critical*exp(-on/tau)*cap/(a+b)
    require(gap > 0 and abs(periodic-first-gap)<1e-10 and periodic > 0, (k, on, off))
    initial = asymptote - d/filled
    require(abs((asymptote-initial)*filled-d)<1e-12, "cycle closure")
    result = dict(source_record=k, on_s=on, off_s=off,
                  off_limit_after_empty_s=max(0., first), off_limit_periodic_s=periodic,
                  retained_first=first>=off, retained_periodic=periodic>=off,
                  # Linear extension below 2 V conveys margin only.
                  steady_time_spare_s=periodic-off, authority="HOLD")
    if initial < critical:
        # Depletion changes the load law. Do not report fabricated voltages
        # or currents for that case.
        require(periodic < off and first < off, (k, on, off))
        return result
    transient = (asymptote-initial)/total
    q = b*on + transient*tau*filled
    i2 = b*b*on + 2*b*transient*tau*filled + transient**2*tau*filled*(2-filled)/2
    require(abs(q-b*on-d*cap) < 1e-12, "charge")
    require(i2 >= q*q/on-1e-14 and i2 <= (b+transient)*q+1e-14, "rms")
    # Avoid a rounding decision at the continuous limit.
    uq = loss*on + (rtc+loss)*off
    require(abs(uq-1e6*q)<1e-6, "recirculating charge")
    result.update(periodic_core_min_V=initial, periodic_pin_min_V=initial-rp*a,
                  restart_mA=1e3*(b+transient), on_mean_uA=uq/on,
                  charge_per_cycle_mC=uq/1000, charge_mean_uA=uq/(on+off),
                  rms_mA=1e3*sqrt((i2+a*a*off)/(on+off)),
                  charge_over_continuous=uq>150*(on+off))
    return result


def spice(row, sample):
    # Direct KCL with distinct current sinks, the actual C406, finite edges
    # and the analytical periodic initial state. Start at the last OFF sample.
    on, off = sample["on_s"], sample["off_s"]
    end = on+off
    step = min(.05, min(on,off)/1200.)
    text = f"""C407 steady cycle. Fixed drain over the retained range only.
.param rail={row['rail_V']} vf={row['diode_V']} ri={row['source_ohm']}
Vgps gps 0 PWL(0 0 10u {{rail}} {on-1e-5} {{rail}} {on} 0 {end} 0)
Breceiver gps pin I=max((v(gps)-vf-v(pin))/ri,0)
Irtc pin 0 {row['rtc_uA']}u
C406 pin 0 100n IC={sample['periodic_pin_min_V']}
R412 pin store {row['R412_ohm']}
Rinternal store cap {max(1e-5,float(row['ESR_ohm']))}
C407 cap 0 {row['C_F']} IC={sample['periodic_core_min_V']}
Ileak cap 0 {row['leak_uA']}u
.options reltol=1e-8 abstol=1e-12 method=gear
.tran {step} {end} 0 {step} uic
.meas tran stop find v(pin) at={end}
.meas tran low min v(pin) from={on} to={end}
.meas tran charge integ par('(v(pin)-v(store))/{row['R412_ohm']}') from=0 to={on}
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "check.cir").write_text(text)
        run = subprocess.run([os.environ["NGSPICE"], "-n", "-b", "check.cir"], cwd=tmp,
                             capture_output=True, check=True, text=True)
        def result(key):
            m = re.search(r"^"+key+r"\s*=\s*([-+0-9.eE]+)", run.stdout, re.M)
            require(m, (key, run.stdout[-320:]))
            return float(m[1])
        low, end_v, q = map(result, ("low", "stop", "charge"))
    delta = max(abs(v-sample["periodic_pin_min_V"]) for v in (low, end_v))
    err = abs(q*1000-sample["charge_per_cycle_mC"])
    require(delta < .001 and err < .002, (delta, err, sample))
    return dict(**sample, spice_end_V=end_v, spice_min_V=low, spice_charge_mC=q*1000,
                voltage_difference_mV=delta*1000, charge_difference_uC=err*1000)


def main():
    inputs = {k: row for k,row in enumerate(read(OUT/"backup-source.csv"), 2) if row["bounded"]=="True"}
    require(len(inputs)==2560, "C407 source cases")
    detail, results, checks = [], [], []
    for on, off in CASES:
        rows = [evaluate(k,r,on,off) for k,r in inputs.items()]
        detail.extend(rows)
        kept = [r for r in rows if r["retained_periodic"]]
        first = [r for r in rows if r["retained_first"]]
        require(kept and len(first)<=len(kept), "retained candidates")
        a = min(kept,key=lambda t:round(t["periodic_pin_min_V"],12))
        b = max(kept,key=lambda t:round(t["restart_mA"],12))
        c = max(kept,key=lambda t:(t["charge_mean_uA"],t not in (a,b)))
        require(len({t["source_record"] for t in (a,b,c)})==3, "independent cases")
        for sample in (a, b, c):
            checks.append(spice(inputs[sample["source_record"]],sample))
        results.append(dict(on_s=on, off_s=off, cases=len(rows), first=len(first), periodic=len(kept),
            shortest_repeated_off_limit_s=min(r["off_limit_periodic_s"] for r in rows),
            longest_repeated_off_limit_s=max(r["off_limit_periodic_s"] for r in rows),
            restart_peak_mA=b["restart_mA"], charge_mean_max_uA=c["charge_mean_uA"],
            retained_over_average=sum(r["charge_over_continuous"] for r in kept),
            basis="Retained periodic cases only for all current statistics", status="HOLD"))
    require(results[1]["first"]==len(inputs) and results[3]["periodic"]<len(inputs)
            and results[0]["first"]==0 and results[0]["periodic"]<len(inputs),
            "empty, precharged and repeating controls")
    require([(r["first"],r["periodic"],r["retained_over_average"]) for r in results] ==
            [(0,2384,848),(2560,2560,512),(2254,2300,382),(1000,1065,0),
             (1760,1760,128),(1074,1074,0)], "retention and current controls")
    table(OUT/"FMR-cycles.csv",detail)
    table(OUT/"FMR-periodic.csv",results)
    table(OUT/"FMR-cycle-spice.csv",checks)
    print("PASS C407 independent periodic model",len(detail),"and",len(checks),"ngspice checks")


if __name__=="__main__":
    main()
