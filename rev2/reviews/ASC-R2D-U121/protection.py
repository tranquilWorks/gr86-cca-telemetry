"""Check cold start and UV turn-off with the issued input model and alternative R103 values."""
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]/"ASC-R2D/tools/system_models/keycycle.cir"

def simulate(case):
    middle,corner,amps,additional_drop = case
    late = corner == "late"
    top = 549000*(1+(.004125 if late else -.004125))
    mid = middle*(1+(-.004125 if late else .004125))
    bottom = 14700*(1+(-.004125 if late else .004125))
    deck = BASE.read_text().split(".tran",1)[0]
    deck = deck.replace("549k",str(top)).replace("24.3k",str(mid)).replace("14.7k",str(bottom))
    deck = deck.replace("UVREF=.5 HYS=.025","UVREF="+(".5075 HYS=.032" if late else ".4925 HYS=.020"))
    deck = re.sub("VBAT BAT.*","VBAT BAT 0 PWL(0 0 1m 0 2m 9.5 65m 9.5 75m 13.5 130m 13.5 250m 6)",deck)
    deck = re.sub("VIGN IG.*","VIGN IG 0 12",deck)
    deck = deck.replace("Rcable BAT cable_r {CABLE_R}","Rcable BAT cable_r .001")
    deck = deck.replace("R110 BUCK_FEED VIN5 0.47","R110 BUCK_FEED VIN5 .034")
    deck = deck.replace("VD101 FUSED_12V diode101 0",f"VD101 FUSED_12V diode101 {additional_drop}")
    deck = deck.replace("0.40*clip",f"{amps}*clip")
    deck += """
.tran 2u 250m 0 2u
.meas tran cold FIND v(VIN5) AT=64m
.meas tran high FIND v(VIN5) AT=129m
.meas tran last_local FIND v(VIN5) WHEN v(allow_d)=0.95 FALL=LAST
.meas tran last_main FIND v(BAT) WHEN v(allow_d)=0.95 FALL=LAST
.end
"""
    with TemporaryDirectory() as tmp:
        file=Path(tmp)/"protection.cir"
        for dt,tol in ((2,1e-4),(1,3e-4),(2,8e-4)):
            file.write_text(deck.replace(".tran 2u 250m 0 2u",f".tran {dt}u 250m 0 {dt}u").replace("reltol=1e-4",f"reltol={tol}"))
            p=subprocess.run([os.getenv("NGSPICE","ngspice"),"-b",file],capture_output=True,text=True)
            values=dict((k,float(v)) for k,v in re.findall(r"^(cold|high|last_local|last_main)\s*=\s*([\de.+-]+)",p.stdout,re.M))
            if p.returncode==0 and "aborted" not in (p.stderr+p.stdout).lower() and len(values)==4:
                return dict(R103_ohm=middle,corner=corner,input_load_A=amps,extra_diode_drop_V=additional_drop,
                            dt_us=dt,reltol=tol,**values)
    raise RuntimeError(f"Incomplete input protection case {case}")

if __name__=="__main__":
    cases=product((24300,20500,20200,20000,19600,19100),("early","late"),(.15,.8),(0,.14))
    with ThreadPoolExecutor(4) as pool, open(sys.argv[1],"w",newline="") as f:
        rows=list(pool.map(simulate,cases))
        w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
