"""Exercise two auxiliary rail dips with the source present or below enable threshold."""
import argparse
import csv
import itertools
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read, verify
from supervisor import elements


def cycle(case, parts, options):
    profile, source, floor, pulse_us = case
    aux = 3.366 if profile == "cold" else 3.234
    threshold = 1.236 if profile == "cold" else 1.164
    network = elements(parts, profile, supply="aux", running=source >= 8, line=source)
    times = [0, 1000, 1001, 1001 + pulse_us, 1002 + pulse_us,
             2500, 2501, 2501 + pulse_us, 2502 + pulse_us, 4000]
    voltages = [aux, aux, floor, floor, aux, aux, floor, floor, aux, aux]
    points = " ".join(f"{t}u {v}" for t, v in zip(times, voltages))
    d = options.out / "-".join(map(str, case))
    d.mkdir(parents=True, exist_ok=True)
    (d / "cycle.cir").write_text(f"""Repeated bias dips, EN only. Reference follows the auxiliary rail.
Vsource sensed 0 {source}
Vaux aux 0 PWL({points})
Bref uv_ref25 0 V={{min(2.5,max(0,v(aux)-.3))}}
{network}
Bhys 0 en I={{(v(en)>{threshold})*10u}}
.tran .2u 4m 0 .2u uic
.control
set wr_singlescale
set wr_vecnames
run
wrdata wave.dat v(en) v(aux)
quit
.endc
.end
""")
    r = subprocess.run([options.spice, "-b", "cycle.cir"], cwd=d, capture_output=True)
    if r.returncode or re.search(rb"aborted|timestep too small|^Error:", r.stdout + r.stderr, re.M | re.I):
        return [*case, "incomplete", "", "", "", "", 0]
    events = []
    recoveries = []
    with (d / "wave.dat").open() as f:
        next(f)
        prev = None
        for line in f:
            t, en, bias = map(float, line.split())
            if prev and t > .0009:
                for value, old, level, group in [(en, prev[1], threshold, events), (bias, prev[2], 1.5, recoveries)]:
                    if (old >= level) != (value >= level):
                        crossing = prev[0] + (t - prev[0]) * (level-old) / (value-old)
                        group.append((crossing, value > old))
            prev = t, en, bias
    rises = [t for t, rise in events if rise]
    restores = [t for t, rise in recoveries if rise]
    lags = [(b-a)*1e6 for a,b in zip(restores,rises)]
    ready = source >= 8
    count_ok = [rise for _,rise in events] == ([False, True, False, True] if ready else [])
    hold = 650 if profile == 'cold' else 100
    ok = t >= .003999 and count_ok and (not ready or (len(lags)==2 and min(lags)>=hold*.98))
    return [*case,"complete",len(events)-len(rises),len(rises),*(lags+["",""])[:2],int(ok)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("xml","contract","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--spice",default="ngspice")
    args = parser.parse_args()
    parts = read(args.xml)
    verify(parts,json.loads(args.contract.read_text()))
    cases = itertools.product(("cold","hot"), (6,8,16), (.2,1,1.45), (2,100))
    with ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(lambda case: cycle(case,parts,args), cases))
    with (args.out/"bias-cycles.csv").open("w") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["profile","input_V","bias_floor_V","dip_us","solve","disables","enables","first_release_us","second_release_us","pass"])
        w.writerows(rows)
