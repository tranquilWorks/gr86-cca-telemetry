"""Verify an 8 V cold start without multiple regulator enables across enable-divider extremes."""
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
from timing_sensitivity import conditions

def cases(previous):
    base=[r for r in conditions() if r["source_V"]==8]
    if previous:
        for row in base:
            yield row|dict(en_top=102000,en_bottom=26100*.9965,en_cap_nF=0,en_rise=1.60,en_fall=1.47,en_bias_nA=100)
        return
    # Bias is a sensitivity. Include a narrow positive hysteresis because the datasheet
    # gives individual rising and falling thresholds without a minimum hysteresis.
    bounds=((1.43,1.35),(1.4301,1.43),(1.4701,1.47),(1.60,1.47))
    for row,sign,cap,(rise,fall) in product(base,(-1,1),(9.8,10.2),bounds):
        yield row|dict(en_top=100000*(1+sign*.02),en_bottom=27400*(1-sign*.0035),
                       en_cap_nF=cap,en_rise=rise,en_fall=fall,en_bias_nA=sign*100)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path);p.add_argument("csv",type=Path)
    p.add_argument("--previous",action="store_true",help="Use the rejected unfiltered E1 divider as a control.")
    args=p.parse_args();components(args.netlist)
    with TemporaryDirectory() as name:
        tmp=Path(name);src=tmp/"core_intervals.cpp";exe=tmp/"core"
        shutil.copyfile(TOOLS/src.name,src)
        subprocess.run(["git","apply",str(HERE/"main-model.patch")],check=True,cwd=tmp)
        subprocess.run(["c++","-std=c++17","-O3",src,"-o",exe],check=True)
        with ThreadPoolExecutor(int(os.environ.get("BUILD_JOBS","4"))) as pool:
            rows=list(pool.map(lambda row:simulate(exe,row),cases(args.previous)))
    with args.csv.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)
    def volt(r,key):
        return r[key]*(1+r["en_top"]/r["en_bottom"])+r["en_bias_nA"]*1e-9*r["en_top"]
    out=dict(cases=len(rows),passed=sum(r["passed"] for r in rows),single_start=sum(r["enable_count"]==1 and r["reset_count"]==0 for r in rows),
             minimum_V=min(r["min_V"] for r in rows),maximum_V=max(r["max_V"] for r in rows),
             cold_peak_V=max(r["cold_peak_V"] for r in rows),peak_current_A=max(r["whole_run_peak_A"] for r in rows),
             rising_V=[min(volt(r,"en_rise") for r in rows),max(volt(r,"en_rise") for r in rows)],
             falling_V=[min(volt(r,"en_fall") for r in rows),max(volt(r,"en_fall") for r in rows)])
    print(json.dumps(out,indent=2))
    raise SystemExit(int(out["passed"]!=len(rows) if not args.previous else out["single_start"]>=len(rows)))
