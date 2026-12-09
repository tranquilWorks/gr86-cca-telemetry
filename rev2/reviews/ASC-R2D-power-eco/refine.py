"""Repeat worst main-rail cases with two finer time steps without changing the circuit."""
import csv
import json
import subprocess
import shutil
import tempfile
from pathlib import Path
from main_screen import HERE, TOOLS, simulate

if __name__=="__main__":
    chosen=[]
    for name in ("main","timing","uvlo"):
        with (HERE/(name+".csv")).open() as f:
            rows=[r for r in csv.DictReader(f) if r["bank_start"]!="hard_connected"]
        for key,func in (("min_V",min),("max_V",max),("cold_peak_V",max),("whole_run_peak_A",max)):
            row=func(rows,key=lambda r:float(r[key]))
            chosen.append((name,key,row))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);src=root/"core_intervals.cpp";exe=root/"core"
        shutil.copyfile(TOOLS/src.name,src)
        subprocess.run(["git","apply",str(HERE/"main-model.patch")],cwd=root,check=True)
        subprocess.run(["c++","-O3","-std=c++17",src,"-o",exe],check=True)
        checks=[]
        for name,key,row in chosen:
            for dt in (2.5,1.25):
                result=simulate(exe,dict(row,dt_ns=dt))
                checks.append(dict(source=name,selected_extreme=key,baseline_dt_ns=row["dt_ns"],baseline_value=row[key],
                                   dt_ns=dt,refined_value=result[key],min_V=result["min_V"],max_V=result["max_V"],
                                   peak_A=result["whole_run_peak_A"],cold_peak_V=result["cold_peak_V"],
                                   resets=result["reset_count"],passed=result["passed"]))
    with (HERE/"refined.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,checks[0].keys(),lineterminator="\n");w.writeheader();w.writerows(checks)
    print(json.dumps(dict(runs=len(checks),passed=sum(r["passed"] for r in checks),minimum_V=min(r["min_V"] for r in checks),
                          maximum_V=max(r["max_V"] for r in checks),cold_peak_V=max(r["cold_peak_V"] for r in checks),
                          peak_A=max(r["peak_A"] for r in checks))))
    raise SystemExit(int(not all(r["passed"] for r in checks)))
