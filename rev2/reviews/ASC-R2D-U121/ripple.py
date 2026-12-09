"""Measure Type-3 feedback ripple with the exported power-stage values in a forced CCM deck."""
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
from replay import bind

def run(xml,bom,output):
    values=bind(xml,bom)
    def measure(case):
        vi,vo,loss,diode,timing,divider,ra,ca,cb,density=case
        ron=values["R121"]*(1+(.004125 if timing>1 else -.004125))
        ton=ron*timing/(2.5e9*vi)
        hi=vi-loss
        period=ton*(hi+diode)/(vo+diode)
        deck=f"""U121 prescribed CCM feedback network
Vsw sw 0 PULSE({-diode} {hi} 0 1n 1n {ton-1e-9} {period})
Vout out 0 {vo}
Vsh ideal anode 2.5
Rd out ideal .275
Rby out anode {values['R129']}
Cby out anode {values['C130']}
Rtop anode fb {values['R122']*(1+.0006*divider)}
Rbot fb 0 {values['R123']*(1-.0006*divider)}
Ra sw ripple {values['R124']*(1+.0035*ra)}
Ca ripple out {values['C125']*(1+.013*ca)}
Cb ripple fb {values['C126']*(1+.013*cb)}
.tran {period/density} {950*period}
.meas tran ripplepp pp v(fb) from={948*period} to={950*period}
.end
"""
        result=subprocess.run([os.getenv("NGSPICE","ngspice"),"-b","/dev/stdin"],input=deck,
                              text=True,capture_output=True,check=True)
        found=re.search(r"^ripplepp\s*=\s*([\d.e+-]+)",result.stdout,re.M)
        if not found:
            raise ValueError("Missing FB measurement")
        return [*case,1000*float(found[1])]
    cases=[(vi,5,0,d,t,*signs,80) for vi,d,t in product([6,7.938,8,16],[.45,.9],[.85,1.15])
           for signs in product([-1,1],repeat=4)]
    cases += [(vi,vo,loss,d,t,*s,80) for vi,vo,loss,d,t,s in product(
        [6,6.5,7,7.5,7.938,8,16,20.3],[4.9,5.1],[0,.4],[.45,.9],[.85,1.15],[(-1,-1,-1,1),(1,1,1,-1)])]
    with ThreadPoolExecutor(int(os.getenv("BUILD_JOBS","4"))) as pool:
        rows=list(pool.map(measure,cases))
    for group in ([r for r in rows if r[0]>=7.938],rows):
        worst=min(group,key=lambda r:r[-1])
        rows.append(measure((*worst[:-2],240)))
    with output.open("w",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow("VIN_V forced_Vout_V switch_loss_V diode_V timing_scale divider_sign RA_sign CA_sign CB_sign steps_per_period FB_pp_mV".split())
        writer.writerows(rows)
if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
