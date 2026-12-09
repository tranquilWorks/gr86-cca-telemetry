"""Necessary transient response budget for two alternative 5 V buck architectures."""
import csv
from itertools import product
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def main():
    with (ROOT/"verification/core-corners.csv").open() as f:board=list(csv.DictReader(f))
    rows=[]
    # +/-0.01% initial and +/-5 ppm/K through 100 K per divider component.
    t=.0001+.000005*100
    for chip,vref,err in (("LM5146QRGYRQ1",.8,.01),("LMR38020FSQDDARQ1",1.,.015)):
        for vin,bank,sign in product((8,16),(0,.15),(-1,1)):
            retained=[r for r in board if float(r["source_V"])==vin and float(r["bank_ohm"])==bank and float(r["step_A"])==.85 and r["bank_start"]=="precharged"]
            pin_min=min(float(r["ic_vin_min_V"]) for r in retained)
            setpoint=vref*(1+sign*err)*(1+(5/vref-1)*(1+sign*t)/(1-sign*t))
            # Do not credit the switched bank at a fast edge. Assume a 35% effective
            # fraction of the two 22 uF local caps and 30 mOhm total local ESR/path.
            effective_cap=44e-6*.35;esr=.030;step=.25;lmax=12e-6
            headroom=(setpoint-4.9) if sign<0 else (5.1-setpoint)
            slope=((pin_min-setpoint) if sign<0 else setpoint)/lmax
            mandatory_charge=step**2/(2*slope)
            remain=headroom-esr*step-mandatory_charge/effective_cap
            rows.append(dict(controller=chip,upstream_V=vin,bank_ohm=bank,ref_sign=sign,chip_pin_min_proxy_V=pin_min,
                             static_V=setpoint,static_margin_mV=headroom*1000,minimum_slew_droop_mV=1000*mandatory_charge/effective_cap,
                             max_additional_response_delay_us=remain*effective_cap/step*1e6))
    with (ROOT/"verification/core-alternatives.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)


if __name__=="__main__":main()

