"""Replay the four-port load sweep using the routed trial, component values and hot trace losses."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import importlib.util
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parent/"ASC-R2D-voltage"
sys.path.insert(0,str(ORIGINAL))

def banks(doc):
    parts={c.get("ref"):c for c in doc.findall("components/comp")}
    pins={(p.get("ref"),p.get("pin")):n.get("name") for n in doc.findall("nets/net") for p in n}
    expected={"C507":("10SVPE220M",["OIL_5V","GND"]),
              "C1409":("GRM188R71E224KA88D",["SENSOR_REG","EXC_FB"]),
              "C501":("GRM32ER71A476KE15L",["OIL_DVDT","OIL_EFUSE_RTN"]),
              "R507":("WSL2512R0200FEA",["OIL_EFUSE_OUT","OIL_5V"]),
              "R1404":("RT0603BRB0714R3L",["EXC_DIV_BOT","GND"])}
    for ref,(mpn,nets) in expected.items():
        if parts[ref].findtext("fields/field[@name='MPN']")!=mpn or [pins[ref,k] for k in ("1","2")]!=nets:
            raise ValueError("Unexpected trial circuit at "+ref)
    # The two added parts have independent states in the circuit. Only the
    # original terminal-to-ground ceramic banks enter the released extractor.
    values={}
    for net in ("SENSOR_REG","OIL_EFUSE_OUT","OIL_5V"):
        total=0.
        for (ref,pin),name in pins.items():
            if name!=net or not ref.startswith("C") or ref in ("C507","C1409"):
                continue
            token=parts[ref].findtext("value").split()[0]
            if pin!="1" or pins[ref,"2"]!="GND" or token[-1] not in ("u","n"):
                raise ValueError("Unmodeled capacitor at "+ref)
            total+=float(token[:-1])*{"u":1e-6,"n":1e-9}[token[-1]]
        if total<=0:
            raise ValueError("Missing bypass bank on "+net)
        values[net]=total
    return values

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path);p.add_argument("csv",type=Path)
    args=p.parse_args()
    caps=banks(ElementTree.parse(args.netlist))
    report=json.loads((HERE/"copper.json").read_text())
    copper=report["sensor_forward"]
    grids=[json.loads((HERE/name).read_text()) for name in ("returns-010.json","returns-015.json")]
    port=max(r+max(g["ports"][ref]["ohm_at_100C"] for g in grids) for ref,r in copper["port_ohm_100C"].items())
    cases=itertools.product(("compensated",),(.35,1.),(.001,.25),(2500,10000,40000),(.5,1.),
                            ("load","release"),(176.,242.),(160.,264.),(.075,.18),(20.,120.))
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"feedback.py"
        shutil.copy(ORIGINAL/src.name,src)
        subprocess.run(["git","apply",str(HERE/"sensor-loop.patch")],cwd=tmp,check=True)
        spec=importlib.util.spec_from_file_location("routed_feedback",src)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with ThreadPoolExecutor(int(os.getenv("BUILD_JOBS","6"))) as pool:
            rows=list(pool.map(lambda c:module.run(c,caps,copper,port),cases))
    with args.csv.open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("variant C_fraction efuse_ohm frequency_Hz damping edge lead_nF bulk_uF series_ohm loop_nH low_V high_V settled_error_V phase_margin_deg passed".split())
        w.writerows(rows)
    print(json.dumps(dict(cases=len(rows),passed=sum(r[-1] for r in rows),min_V=min(r[10] for r in rows),
                          max_V=max(r[11] for r in rows),min_phase_margin_deg=min(r[-2] for r in rows)),indent=2))
    return int(not all(r[-1] and r[-2]>0 for r in rows))

if __name__=="__main__":
    raise SystemExit(main())
