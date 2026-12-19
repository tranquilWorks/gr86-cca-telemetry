"""One targeted numerical follow-up at the write/room/min comparator boundary.
Use the uninstrumented solver. Change only two constants for the local budget.
No parameter grid, new part, load limit or change to the issued control.
"""
import json
from pathlib import Path
import subprocess
import sys

from power import prepare, retrofit
from results import HOME, output, require, sha, table

work, board = (Path(x).resolve() for x in sys.argv[1:])
require(not work.exists() and not work.is_relative_to(HOME.parents[2]) and not work.is_relative_to(board),
        "new external scratch")
base = HOME/"checks/power"
diagnosis = json.loads((base/"diagnosis.json").read_text())
control = json.loads((base/"u121.json").read_text())
require(diagnosis["control_sha256"]==sha(base/"u121.json"),"diagnosis control")
for key, digest in control["inputs"].items():
    require(sha(board/key[6:] if key.startswith("board/") else HOME/key)==digest,key)
prepare(work)
import split_pair as model

require(sha(model.cpp)==diagnosis["solver_sha256"], "identical uninstrumented source")
src = work/"power/edge_once.cpp"
src.write_bytes(model.cpp.read_bytes())
retrofit(src,"demand[1]=.035*x","demand[1]=.027*x")
retrofit(src,"demand[3]=(initial-.090)*x","demand[3]=(initial-.082)*x")
model.iso.exe = src.with_suffix("")
subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off",src,"-o",model.iso.exe],check=True)
stock = model.run
model.run = lambda trial,paths: stock(trial,{**paths,"I_PEAK":"1.25","I_VALLEY":".95"})
source = model.sets["main"]
require(source[0]==control["seed"],"seed")
source.append(dict(source[0],source_V="14",ton_scale="1.0"))
prior = [r for r in diagnosis["results"] if r["case"]=="write-room-min"]
require(len(prior)==2 and prior[1]["scale"]==1 and prior[1]["stimulus"][0]["corner"]=="room",
        "only refine the single unresolved case")
results = [row["result"] for row in prior]
args = prior[-1]["stimulus"].copy()
for step in (.625,.3125,.15625):
    args[2] = step
    results.append(model.one(tuple(args)))
    print(step,results[-1]["cut_load"],results[-1]["periods"],model.judge(results[-1]),flush=True)
rows = []
for r in results:
    flags = model.judge(r)
    rows.append({key:r[key] for key in (
        "dt_ns","cut_load","periods","current_limit_cutoffs","loaded_Hz","short_ns","loaded_rms_A",
        "whole_peak_A","ripple_mV","all_mV","loP","hiP","loA","hiA","loS","hiS","loT","hiT")} |
        dict(judge=" ".join(flags) or "PASS"))
table("checks/power/edge-resolution.csv",rows)
output("checks/power/edge-resolution.json",dict(
    scope="HOLD. Assessment of event sensitivity only. The event fraction is not a measured failure probability.",
    uninstrumented_source_sha256=sha(src),initial_sha256=sha(base/"diagnosis.json"),
    peak_A=1.25,valley_A=.95,results=results[2:]))
require(all(r["judge"]=="PASS" and r["all_mV"]>=13 and r["periods"]>0 for r in rows),
        "guard failure at the comparator boundary")
print("HOLD. Review cut_load separately, counts exclude partial cycles only for periods.")
