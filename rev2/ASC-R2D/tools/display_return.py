"""Exercise two-stage UV/OV hysteresis, independent supply and the 500 ms display retry."""
import csv
from itertools import product
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def sweep():
    power=json.loads((ROOT/"verification/power.json").read_text())["display"]
    ltc=power["ltc4367_rectified_to_ground_V"];efuse=power["tps26600_IN_to_RTN_V"]
    rows=[]
    for main,drop,condition,ramp,manual in product((9.5,13.5,16.),(0.,.45,.95),("running","discharged"),("fast","slow"),(False,True)):
        slew=power["startup"]["cases"][ramp]["slew_V_per_s"]/1000
        line=condition=="running";gate=line;ef_ok=line;output=13.5 if line else 0.
        stable=0;since=0;restart=None;first_good=None;peak=0;off_seen=False
        for ms in range(1000):
            source=(13.5 if ms<100 else 35 if ms<175 else main)-drop
            if line:
                line=ltc["uv_fall"][1]<source<ltc["ov_rise"][0]
            else:
                line=ltc["uv_rise"][1]<=source<=ltc["ov_fall"][0]
            since=since+1 if line else 0
            p5=since>=22  # behavioral LTC turn-on delay as in keycycle.cir
            protected=source if p5 else 0.
            # The worst loaded eFuse input loss for this source, from the native ladder budget.
            scenario=next(r for r in power["return_cases"] if r["main_V"]==main and r["diode_drop_sensitivity_V"]==drop)
            loss=(main-drop)-(scenario["efuse_margin_V"]+efuse["uv_rise"][1])
            vin=max(0.,protected-loss)
            if ef_ok:
                ef_ok=efuse["uv_fall"][1]<vin<efuse["ov_rise"][0]
            else:
                ef_ok=efuse["uv_rise"][1]<=vin<=efuse["ov_fall"][0]
            p6=ef_ok
            if not (p5 and p6):
                gate=False;stable=0;output=0.
                if 100<=ms<175:off_seen=True
            elif ms>=175:
                if first_good is None:first_good=ms
                stable+=1
                if stable>=501 and not manual:
                    gate=True
                    if restart is None:restart=ms
            if manual and ms>=420:gate=False
            if gate:output=min(vin,output+slew)
            if ms>=175:peak=max(peak,output)
        passed=off_seen and first_good is not None and ((restart is None and output==0.) if manual else (restart-first_good==500 and output>7.))
        rows.append(dict(return_MAIN_V=main,diode_V=drop,initial=condition,startup=ramp,manual_off_at_420ms=manual,
                         first_feedback_ready_ms=first_good,restart_command_ms=restart,J705_proxy_max_V=peak,passed=passed))
    with (ROOT/"verification/display-recovery.csv").open("w",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=rows[0],lineterminator="\n");writer.writeheader();writer.writerows(rows)
    if not all(r["passed"] for r in rows):raise ValueError("Modeled display trip/return failed")


if __name__=="__main__":sweep()

