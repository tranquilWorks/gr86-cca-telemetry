"""Evaluate a measurable oil-harness loss budget or reduce independent FA29 observations."""
import argparse
import csv
from itertools import product
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def model():
    with (ROOT/"verification/sensor-ports.csv").open() as stream:ports=list(csv.DictReader(stream))
    copper=json.loads((ROOT/"verification/power.json").read_text())["excitation"]["positive_leg_copper"]
    rows=[]
    for port in ports:
        ref=port["port"];return_drop=.075*float(port["return_ohm"])
        board=float(port["board_min_V"])+return_drop+.075*copper["port_ohm_100C"][ref]
        for pressure,return_fraction in product((0,25,50,75,100,125,150),(0,.5,1)):
            loom_drop=.075*.24
            remote=float(port["board_min_V"])-loom_drop
            ratio=(return_drop+loom_drop*return_fraction+(.1+.8*pressure/150)*remote)/board
            error=(ratio-.1)*150/.8-pressure
            rows.append(dict(port=ref,pressure_psi=pressure,loom_contact_loop_ohm=.24,ground_fraction=return_fraction,
                             electrical_error_psi=error,sensor_budget_psi=1.5,adc_budget_psi=.3,
                             expanded_reference_budget_psi=.2,combined_bound_psi=abs(error)+2.))
    return rows


def accept(path,limit):
    if not math.isfinite(limit) or limit<=0:raise ValueError("Positive approved pressure limit required")
    with path.open() as stream:data=list(csv.DictReader(stream))
    if not data:raise ValueError("Empty pressure acquisition")
    for row in data:
        actual,reading,u=(float(row[k]) for k in ("reference_psi","recorded_psi","expanded_uncertainty_psi"))
        if not all(math.isfinite(x) for x in (actual,reading,u)) or u<=0:raise ValueError("Invalid pressure or uncertainty")
        if any(not row.get(k,"").strip() for k in ("board_serial","loom_id","firmware_sha256","instrument","condition","sweep","raw_capture")):
            raise ValueError("Missing pressure acquisition identity")
        guard=abs(reading-actual)+u
        row.update(guarded_error_psi=guard,within_limit=(guard<=limit and row.get("valid")=="1"))
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--observations",type=Path)
    p.add_argument("--limit-psi",type=float);a=p.parse_args()
    if a.observations:
        if a.limit_psi is None:p.error("Pass the owner-approved --limit-psi for this run")
        result=accept(a.observations,a.limit_psi);print(json.dumps(result,indent=2))
        raise SystemExit(int(any(not r["within_limit"] for r in result)))
    table=model()
    with (ROOT/"verification/pressure-harness-budget.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=table[0],lineterminator="\n");w.writeheader();w.writerows(table)
    if max(r["combined_bound_psi"] for r in table)>3:raise ValueError("Proposed 0.24 ohm harness budget fails")

