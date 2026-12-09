"""Measure LM5013 feedback ripple using a switched AC source and the trial feedback network."""
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

def simulate(case):
    vin,diode,rt_sign,ra_sign,ca_sign,cb_sign=case
    ton=14700*.999/(2.5e9*vin)
    period=ton*(vin+diode)/(5+diode)
    # The shunt is already biased. Its incremental resistance and bypass cap
    # are explicit. The ideal DC offset source has zero incremental voltage.
    deck=f"""ASC-R2D U121 steady-state feedback ripple
Vsw sw 0 PULSE({-diode} {vin} 0 1n 1n {ton-1e-9} {period})
Vout out 0 5
Vsh ideal anode 2.5
Rd out ideal .275
Rby out anode 22k
Cby out anode 10n
Rtop anode fb {2490*(1+.0006*rt_sign)}
Rbot fb 0 {2340*(1-.0006*rt_sign)}
Ra sw ripple {4220*(1+.0035*ra_sign)}
Ca ripple out {10e-9*(1+.013*ca_sign)}
Cb ripple fb {91e-12*(1+.013*cb_sign)}
.tran {period/80} {950*period}
.meas tran ripplepp pp v(fb) from={948*period} to={950*period}
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"feedback.cir"; path.write_text(deck)
        log=subprocess.check_output([os.getenv("NGSPICE","ngspice"),"-b",path],text=True,stderr=subprocess.DEVNULL)
    match=re.search(r"^ripplepp\s*=\s*([\d.e+-]+)",log,re.M)
    if match is None:
        raise ValueError("Incomplete feedback transient")
    return (*case,float(match[1])*1000)

if __name__=="__main__":
    cases=product((6,8,16),(.45,.9),(-1,1),(-1,1),(-1,1),(-1,1))
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(simulate,cases))
    with Path(sys.argv[1]).open("w",newline="") as out:
        writer=csv.writer(out,lineterminator="\n")
        writer.writerow("input_V diode_V divider_sign RA_sign CA_sign CB_sign FB_peak_to_peak_mV".split())
        writer.writerows(rows)
    print(min(row[-1] for row in rows))
    sys.exit(any(row[-1]<12 for row in rows))
