"""Pressure error due to the hot board and mated loom, evaluated across each possible return partition."""
import csv
from itertools import product
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent

def main():
    copper=json.loads((HERE/"copper.json").read_text())["sensor_forward"]["port_ohm_100C"]
    grids=[json.loads((HERE/name).read_text()) for name in ("returns-010.json","returns-015.json")]
    rows=[]
    for port,loom,pressure,ground_fraction in product(sorted(copper),(.15,.20,.24),range(0,151,25),(0.,.5,1.)):
        # Board-to-loom excitation sensing is upstream of the individual positive trace.
        # Take the lowest allowed connector pair; ratio error is largest at low excitation.
        ground=.075*max(g["ports"][port]["ohm_at_100C"] for g in grids)
        sensed=4.90+ground+.075*copper[port]
        remote=4.90-.075*loom
        normalized=(ground+.075*loom*ground_fraction+(.1+.8*pressure/150)*remote)/sensed
        electrical=(normalized-.1)*150/.8-pressure
        rows.append(dict(port=port,hot_loop_ohm=loom,reference_psi=pressure,ground_fraction=ground_fraction,
                         board_V=4.90,remote_V=remote,electrical_error_psi=electrical,
                         sensor_allowance_psi=1.5,calibrated_electronics_psi=.3,reference_uncertainty_psi=.2,
                         total_bound_psi=abs(electrical)+2.0))
    with (HERE/"harness.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");writer.writeheader();writer.writerows(rows)
    summary={str(r):max(row["total_bound_psi"] for row in rows if row["hot_loop_ohm"]==r) for r in (.15,.20,.24)}
    print(json.dumps(summary,indent=2))
    if summary["0.24"]>3:
        raise SystemExit(1)

if __name__=="__main__":
    main()
