"""Run the retained PA1616D recharge network with native E9.12 node and part checks."""
import csv
import importlib.util
import itertools
import math
import subprocess
import re
import os
from pathlib import Path
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from results import BASE,HOME,output,table,fitted,require,read
from selection import expand

spec=importlib.util.spec_from_file_location("retention_network",BASE/"bench/retention/simulate.py")
core=importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
parts,nets=fitted()
one=expand(read(HOME/"assembly/BOM.csv"))
two=expand(read(HOME/"assembly/fallback/BOM.csv"))
for r,m in (("C407","FMR0H104ZF"),("C406","GCM188R71H104KA57D"),("R412","CRCW0603100RFKEA"),("U401","PA1616D")):
    require(parts[r]["MPN"]==m,r)
    require((r in one)==(r!="U401") and (r in two)==(r not in ("C407","U401")),r)
for net,names in {"/GPS/VBACKUP":"U401.4 R412.2 C406.1","/GPS/GPS_STORE":"R412.1 C407.1",
                  "GND":"C406.2 C407.2 TP405.1","GPS_3V3":"U401.1 TP404.1","GPS_PPS_RAW":"TP403.1"}.items():
    for pt in names.split():
        r,n=pt.split(".")
        require(nets[r][n]==net,pt)
require(parts["R412"]["Value"].split()[0]=="100R","R412")
require(parts["C407"]["Value"].startswith("100mF"),"C407")
def extended(params,intervals,tmp):
    # Match the deck's depletion model through *every* outage. A constant
    # drain extrapolated below 10 mV gives the wrong initial state at restart.
    rail,vf,cap,esr,ua,sense=params
    drain=ua*1e-6
    r=esr+sense
    knee=.01+r*drain
    tail=.01/drain
    v=t=0.
    pwl=[]
    for on,pause in intervals:
        off=t+on
        end=off+pause
        pwl.append(f"{t} 0 {t+1e-5} {rail} {off-1e-5} {rail} {off} 0")
        target=rail-vf-470*drain
        v=target+(v-target)*math.exp(-on/(cap*(470+r)))
        cc=min(pause,max(0.,cap*(v-knee)/drain))
        v=(v-drain*cc/cap)*math.exp(-(pause-cc)/((r+tail)*cap))
        t=end
    expected=v-r*drain if v>=knee else v*tail/(r+tail)
    values=dict(rail=rail,vf=vf,cap=cap,drain=drain,sense=sense,esr=esr,pwl=" ".join(pwl),
                off=off,end=end,step=min(.10,end/4000))
    text=(BASE/"bench/retention/e9.cir").read_text()
    for tag,val in values.items():
        text=text.replace("@"+tag,str(val))
    require("@" not in text,"deck parameters")
    (tmp/"trial.cir").write_text(text)
    log=subprocess.run([os.environ["NGSPICE"],"-n","-b","trial.cir"],cwd=tmp,capture_output=True,text=True,check=True).stdout
    def measure(name):
        return float(re.search("^"+name+r"\s*=\s*([-+0-9.eE]+)",log,re.M)[1])
    final,low,peak=map(measure,("last_v","lowest_v","peak_a"))
    require(abs(final-expected)<.001,(params,intervals,final,expected))
    return [final,low,peak*1000,expected,low>=2]

def solve(job):
    scenario,profile,params=job
    with tempfile.TemporaryDirectory() as tmp:
        a=(extended if scenario=="extended" else core.trial)(params,core.profiles[profile],Path(tmp))
    return dict(zip("case profile supply_V drop_V effective_F ESR_ohm total_uA R412_ohm end_V final_outage_min_V peak_mA RC_end_V retained".split(),
                (scenario,profile,*params,*a),strict=True))
jobs=list(core.generate())
# At 125 K change the 1% CRCW sense resistor sees tolerance, TCR
# and a rated-load drift allowance. Include 3.3% extremes at 100 ohms.
more=[("extended",name,c) for name in core.profiles for c in
    itertools.product([3.15,3.465],[.15,.5],[.056,.18],[10,200],[18,28,75,168],[96.7,103.3])]
with ThreadPoolExecutor(int(os.getenv("JOBS","4"))) as pool:
    raw=list(pool.map(solve,jobs+more))
control=read(BASE/"bench/retention/results.csv")
require(len(control)==len(jobs)==1110 and len(more)==640,"grid count")
for r,old in zip(raw[:len(jobs)],control,strict=True):
    require(all(str(r[k])==old[k] for k in r),(r,old))
for row in raw:
    require(row["retained"]==(row["final_outage_min_V"]>=2),row)
require(not any(r["retained"] for r in raw if r["profile"]=="first"),"discharged control")
table("checks/retention.csv",raw)
summary=[]
for scenario in [*core.cases,"grid","extended"]:
    for name in core.profiles:
        z=[r for r in raw if r["case"]==scenario and r["profile"]==name]
        if not z:continue
        summary.append(dict(scenario=scenario,profile=name,cases=len(z),retained=sum(r["retained"] for r in z),
            minimum_V=min(r["final_outage_min_V"] for r in z),maximum_V=max(r["final_outage_min_V"] for r in z),
            max_charge_mA=max(r["peak_mA"] for r in z)))
table("checks/retention-summary.csv",summary)
print("GNSS",len(control),"matched controls and",len(more),"extended checks. Peak mA",max(r["peak_mA"] for r in raw))
