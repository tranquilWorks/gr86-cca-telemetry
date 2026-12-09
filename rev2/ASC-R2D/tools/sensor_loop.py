"""Bound four-port voltage and pressure sensitivity with a parameterized regulator control loop."""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from excitation_step import ROOT, bank_values


def simulate(work, xml):
    caps = bank_values(ET.parse(xml))
    verification = ROOT/"verification"
    power=json.loads((verification/"power.json").read_text())["excitation"]
    grids=[json.loads((verification/name).read_text()) for name in ("returns-010.json","returns-015.json")]
    with ZipFile(ROOT/"manufacturing/ENGINEERING-REVIEW-Factory-films.zip") as films:
        for grid in grids:
            for member,digest in grid["film_sha256"].items():
                if hashlib.sha256(films.read(member)).hexdigest()!=digest:
                    raise ValueError(f"Ground solve predates factory member {member}")
    pos=power["positive_leg_copper"]
    dc=power["cases"]["delta_T_100K"]
    total=.075
    rows=[]
    pressure=[]
    for ref,branch in pos["port_ohm_100C"].items():
        ret=max(g["ports"][ref]["ohm_at_100C"] for g in grids)
        board_low=dc["board_V"][0]+total*(max(pos["port_ohm_100C"].values())-branch-ret)
        row=dict(port=ref,positive_ohm=branch+pos["feed_ohm_100C"]+pos["post_efuse_ohm_100C"],return_ohm=ret,
                 board_min_V=board_low,board_max_V=dc["board_V"][1],remote_min_V=board_low-.095,remote_max_V=dc["board_V"][1])
        rows.append(row)
        for psi, ground_fraction in itertools.product((0,37.5,75,112.5,150),(0,.5,1)):
            # TP505 senses the board port rail. Bound the split of the combined loom/contact drop.
            ground=total*ret+.095*ground_fraction
            remote=board_low-.095
            board_sense=board_low+total*(ret+branch)  # conservative, sense at R507 exit
            indicated=((ground+(.1+.8*psi/150)*remote)/board_sense-.1)*150/.8
            pressure.append(dict(port=ref,applied_psi=psi,loom_ground_fraction=ground_fraction,
                                 ideal_electrical_error_psi=indicated-psi))
    results=[]
    work.mkdir(parents=True,exist_ok=False)
    for fraction,efuse,bandwidth,zeta,edge,bulk in itertools.product((.35,1.),(.001,.25),(2500,10000,40000),(.5,1.),("load","release"),(1,2,4)):
        before,after,v=(0,total,dc["regulator_V"][0]) if edge=="load" else (total,0,dc["regulator_V"][1])
        c0,c1,c2=(fraction*caps[n] for n in ("SENSOR_REG","OIL_EFUSE_OUT","OIL_5V"))
        w=2*math.pi*bandwidth
        kp=2*zeta*w*c0
        ki=w*w*c0
        upstream=efuse+pos["feed_ohm_100C"]
        series=.303+pos["post_efuse_ohm_100C"]
        ref=max(rows,key=lambda r:r["positive_ohm"]+r["return_ohm"])["port"]
        spread=pos["port_ohm_100C"][ref]+max(g["ports"][ref]["ohm_at_100C"] for g in grids)
        deck=f"""Buck boost averaged PI current control. Current-pole sensitivity 5x natural frequency.
Vset set 0 {v}
Gintegral 0 state set reg {ki}
Cintegral state 0 1 IC={before}
Bcmd cmd 0 V=v(state)+{kp}*(v(set)-v(reg))
Rdrive cmd sense 1
Cdrive sense 0 {1/(5*w)} IC={before}
Bdrive 0 reg I=v(sense)
Creg reg 0 {c0*bulk} IC={v}
Rf reg ef {upstream}
Cef ef 0 {c1} IC={v-before*upstream}
Rs ef rail {series}
Crail rail 0 {c2} IC={v-before*(upstream+series)}
Rport rail port {spread}
Iload port 0 PWL(0 {before} 5u {before} 6u {after})
.tran 0.15u 1m uic
.meas tran vmin min V(port) from=4u to=1m
.meas tran vmax max V(port) from=4u to=1m
.end
"""
        path=work/f"{edge}-{fraction}-{efuse}-{bandwidth}-{zeta}-{bulk}.cir";path.write_text(deck)
        log=path.with_suffix(".log")
        subprocess.run([os.environ.get("NGSPICE","ngspice"),"-b","-o",log,path],check=True,stdout=subprocess.DEVNULL)
        measures={k:float(v) for k,v in re.findall(r"^(vmin|vmax)\s*=\s*([-0-9.eE+]+)",log.read_text(),re.M)}
        results.append(dict(regulator_bank_multiple=bulk,edge=edge,C_fraction=fraction,efuse_ohm=efuse,natural_frequency_Hz=bandwidth,damping=zeta,
                            port=ref,**measures,in_board_window=measures["vmin"]>=4.9 and measures["vmax"]<=5.1))
    for name,table in (("sensor-loop",[v for v in results if v["regulator_bank_multiple"]==1]),("sensor-bulk-trials",[v for v in results if v["regulator_bank_multiple"]!=1]),("pressure-sensitivity",pressure),("sensor-ports",rows)):
        with (verification/(name+".csv")).open("w",newline="") as out:
            writer=csv.DictWriter(out,fieldnames=table[0],lineterminator="\n");writer.writeheader();writer.writerows(table)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("work",type=Path);p.add_argument("xml",type=Path)
    a=p.parse_args();simulate(a.work,a.xml)

