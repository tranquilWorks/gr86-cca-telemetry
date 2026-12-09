"""Replay the checksum-pinned TI cold and powered-up decks with explicit net and capture limits."""
import argparse
import csv
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree

from sensor_screen import HERE,ORIGINAL,banks
sys.path.insert(0,str(ORIGINAL))
import switching

def circuit(kind,line,sign,r,l,dt,method,doc,power):
    variant="compensated" if kind=="cold" else "precharged"
    # The original deck calculates the ceramic banks using the fitted R2D XML.
    deck=switching.deck(doc,power,variant,line,.35,sign,.25,dt)
    if kind=="cold":
        deck=deck.partition("Rf reg ef")[0]
        deck+="Clead reg div 176n\nRequiv reg 0 1562.5\n.save v(reg)\n"
        measures={"peak":"MAX V(reg) FROM=0 TO=8m","settledlo":"MIN V(reg) FROM=7m TO=8m",
            "settledhi":"MAX V(reg) FROM=7m TO=8m","atend":"FIND V(reg) AT=7.99999m",
            "atone":"FIND V(reg) AT=1m","atthree":"FIND V(reg) AT=3m","atfive":"FIND V(reg) AT=5m"}
        opts="itl4=100 chgtol=1p" if method=="trap" else "itl4=300 chgtol=1p method=gear maxord=2 reltol=.002 gmin=1e-11 rshunt=1e12"
        deck+=f".options abstol=1n itl1=500 {opts}\n.tran {dt:g}n 8m 0 {dt:g}n\n"
        deck+="".join(f".meas tran {k} {v}\n" for k,v in measures.items())+".end\n"
    else:
        measures=switching.MEASURES
        # In the precharge fixture the reservoir branch has zero initial current.
        deck=deck.replace("Rpoly c poly .040",f"Rpoly c series {r:g}\nLroute series poly {l:g}n")
        if method=="gear":
            deck=deck.replace("itl4=100 chgtol=1p","itl4=300 chgtol=1p method=gear maxord=2 reltol=.002 gmin=1e-11 rshunt=1e12")
    return deck,measures

def run_case(case):
    line,sign,r,l=case
    name=f"{args.kind}-{line}-{sign}-{r:g}-{l:g}-{args.dt:g}-{args.method}"
    path=args.work/name;path.mkdir(parents=True,exist_ok=True)
    deck,measures=circuit(args.kind,line,sign,r,l,args.dt,args.method,doc,power)
    deck_file=path/"board.cir"
    if args.collect_only:
        if deck_file.read_text()!=deck:
            raise ValueError(f"Archived circuit differs from input at {path}")
        returncode=0
    else:
        deck_file.write_text(deck)
        (path/".spiceinit").write_text("set ngbehavior=ps\n")
        shutil.copy(args.model,path/"vendor.lib")
        status=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-b","-o","board.log","board.cir"],cwd=path,stdout=subprocess.DEVNULL)
        returncode=status.returncode
    log=(path/"board.log").read_text(errors="replace")
    values={k:float(v) for k,v in re.findall(r"^([a-z]+)\s*=\s*([-+0-9.eE]+)",log,re.M) if k in measures}
    complete=returncode==0 and set(values)==set(measures) and "aborted" not in log.lower() and "Total analysis time" in log
    row=dict(case=name,input_V=line,sign=sign,series_ohm=r,loop_nH=l,max_step_ns=args.dt,method=args.method,converged=complete)
    row.update(values)
    if complete and args.kind=="warm":
        lo=min(values[k] for k in ("prelow","applylow","releaselow"));hi=max(values[k] for k in ("prehigh","applyhigh","releasehigh"))
        row.update(min_V=lo,max_V=hi,result="PASS" if lo>=4.90 and hi<=5.10 else "FAIL")
    elif complete:
        row["result"]="PASS" if values["peak"]<5.407 and values["settledlo"]>=4.90 and values["settledhi"]<=5.10 else "FAIL"
    else:row["result"]="INCOMPLETE"
    return row

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("model","fitted_xml","trial_xml","work","csv"):p.add_argument(k,type=Path)
    p.add_argument("--kind",choices=("warm","cold"),required=True)
    p.add_argument("--dt",type=float,default=5)
    p.add_argument("--method",choices=("gear","trap"),default="trap")
    p.add_argument("--case",nargs=4,type=float,metavar=("VIN","SIGN","R","L_NH"))
    p.add_argument("--collect-only",action="store_true",help="Check saved decks against the inputs and reduce their existing simulator logs.")
    args=p.parse_args()
    if hashlib.sha256(args.model.read_bytes()).hexdigest()!=switching.MODEL_SHA256:raise ValueError("Unexpected TI model")
    doc=ElementTree.parse(args.fitted_xml)
    if banks(ElementTree.parse(args.trial_xml))!=switching.bank_values(doc):raise ValueError("Trial bypass bank changed")
    # The generated deck uses the measured hot forward paths. Pin/local return geometry is
    # compared with the new two-mesh extraction before the old port calculation is reused.
    power={"positive_leg_copper":json.loads((HERE/"copper.json").read_text())["sensor_forward"]}
    current=max(json.loads((HERE/name).read_text())["ports"]["J704"]["ohm_at_100C"] for name in ("returns-010.json","returns-015.json"))
    old=max(json.loads((switching.ROOT/"verification"/name).read_text())["ports"]["J704"]["ohm_at_100C"] for name in ("returns-010.json","returns-015.json"))
    power["positive_leg_copper"]["port_ohm_100C"]["J704"]+=current-old
    if args.case:
        vin,sign,r,l=args.case
        if vin not in (4.9,5.1) or sign not in (-1,1) or min(r,l)<0 or args.dt<=0:raise ValueError("Invalid case")
        cases=[(vin,int(sign),r,l)]
    else:cases=[(vin,sign,r,l) for vin,sign in itertools.product((4.9,5.1),(-1,1)) for r,l in (((.075,20),(.18,120)) if args.kind=="warm" else ((0,0),))]
    with ThreadPoolExecutor(int(os.getenv("BUILD_JOBS","4"))) as pool:rows=list(pool.map(run_case,cases))
    with args.csv.open("w",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator="\n");wr.writeheader();wr.writerows(rows)
    raise SystemExit(int(not all(r["result"]=="PASS" for r in rows)))
