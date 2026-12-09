"""Exercise independent timing, capacitor and layout extremes during a fast start and heavy step."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from main_screen import HERE, TOOLS, components, simulate

def conditions():
    for vin,vref,ton,cap,resistance,inductance,ceramic,loss in product(
        (8,16),(1.181,1.218),(.85,1.15),(160,264),(.040,.120),(15,100),(.35,1.10),(-1,1)):
        yield dict(source_V=vin,reference_V=vref,bank_ohm=0,model="constant_current",
                   step_A=.99,dt_ns=5,bank_start="precharged",C_fraction=ceramic,L_fraction=.8 if loss<0 else 1.2,
                   coil_DCR_ohm=.012375 if loss<0 else .0229845,diode_V=.45 if loss<0 else .9,
                   switch_ohm=.15 if loss<0 else .4,RA_sign=loss,CA_sign=-loss,CB_sign=loss,
                   slew_us=0,ton_scale=ton,poly_uF=cap,poly_ESR=resistance,loop_nH=inductance,
                   shunt_delay_us=200,shunt_cap_nF=10.2,soft_start_ms=1.75)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path);p.add_argument("csv",type=Path)
    args=p.parse_args()
    components(args.netlist)
    with TemporaryDirectory() as tmp:
        src=Path(tmp)/"core_intervals.cpp"
        shutil.copyfile(TOOLS/src.name,src)
        subprocess.run(["git","apply",str(HERE/"main-model.patch")],cwd=tmp,check=True)
        exe=Path(tmp)/"core"
        subprocess.run(["c++","-O3","-std=c++17",src,"-o",exe],check=True)
        with ThreadPoolExecutor(int(os.environ.get("BUILD_JOBS","4"))) as pool:
            rows=list(pool.map(lambda row:simulate(exe,row),conditions()))
    with args.csv.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n");w.writeheader();w.writerows(rows)
    print(json.dumps(dict(cases=len(rows),passed=sum(r["passed"] for r in rows),min_V=min(r["min_V"] for r in rows),
                          max_V=max(r["max_V"] for r in rows),cold_peak_V=max(r["cold_peak_V"] for r in rows),
                          peak_A=max(r["whole_run_peak_A"] for r in rows))))
    raise SystemExit(int(not all(r["passed"] for r in rows)))
