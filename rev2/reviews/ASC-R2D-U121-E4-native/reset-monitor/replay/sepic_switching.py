"""Measure SEPIC power-stage capability at a clamped bias output with independent, lossy inductors."""
import argparse
import csv
import json
import re
import subprocess
from pathlib import Path

def measure(out,spice,vin,load,vout,frequency,inductance,temperature, edge_ns=8, skip=1, profile="lt8330", switch_ohm=None):
    out.mkdir(parents=True,exist_ok=True)
    period=1/frequency
    config = {"lt8330": (.0695, 105e-9, 65e-9, .45, .9),
              "lt8364": (.0469, 110e-9, 75e-9, .10, 3.6)}
    copper, minimum_on, minimum_off, nominal_switch, current_guard = config[profile]
    resistance = nominal_switch if switch_ohm is None else switch_ohm
    dcr=copper*(1+.00393*(temperature-25))
    minimum=minimum_on*frequency
    maximum=1-minimum_off*frequency
    lo,hi=minimum,maximum
    rows=[]
    for i in range(13):
        duty=(lo+hi)/2
        # The fixture varies pulse width to find available DC current at a fixed
        # output. Initial inductor currents correspond to the requested load.
        deck=f"""Protected-input SEPIC output-current characterization, externally commanded PWM
Vinput in 0 {vin:g}
Rin in filter .035
Cin filter 0 4.7u IC={vin:g}
Rone filter a {dcr:g}
Lone a sw {inductance:g} IC={load*vout/vin:g}
Rcouple sw c .045
Ccouple c rect 2.2u IC={vin:g}
Rtwo 0 b {dcr:g}
Ltwo b rect {inductance:g} IC={load:g}
Drect rect out Schottky
.model Schottky D(Is=1n N=1.15 Rs=.14 Cjo=85p Vj=.5 M=.35)
Csw sw 0 75p
Lpackage sw drain 2n
Vsense drain chip 0
Bswitch chip 0 I={{v(chip)*(1e-8+(.5-.5*cos(3.14159265359*v(gate)))/{resistance:g})}}
Dbody 0 chip substrate
.model substrate D(Is=1n Rs=.12 N=1.25)
Vdrive gate 0 PULSE(0 1 10n {edge_ns:g}n {edge_ns:g}n {max(1e-9,period*duty-edge_ns*1e-9):g} {period*skip:g})
Bsum winding_sum 0 V={{i(Lone)+i(Ltwo)}}
Vhold out 0 {vout:g}
.temp {temperature:g}
.options method=gear reltol=.0005
.tran 4n 400u 0 4n uic
.meas tran current_A AVG i(Vhold) from=350u to=400u
.meas tran prior_A AVG i(Vhold) from=300u to=350u
.meas tran peak_A MAX i(Vsense) from=350u to=400u
.meas tran winding_A MAX v(winding_sum) from=350u to=400u
.meas tran drain_V MAX v(sw) from=350u to=400u
.meas tran rect_min MIN v(rect) from=350u to=400u
.meas tran in_A AVG i(Vinput) from=350u to=400u
.end
"""
        path=out/f'{i:02}.cir';path.write_text(deck)
        log=out/f'{i:02}.log'
        with log.open('w') as stream:job=subprocess.run([str(spice),'-b',str(path)],stdout=stream,stderr=stream)
        raw=log.read_text()
        if job.returncode or 'timestep too small' in raw.lower():raise RuntimeError(str(log))
        def read(k):return float(re.search(r'(?mi)^'+k+r'\s*=\s*([-+0-9.e]+)',raw)[1])
        amps=read('current_a')
        rows.append(dict(iteration=i,duty=duty,delivered_A=amps,prior_A=read('prior_a'),switch_peak_A=read('peak_a'),winding_sum_peak_A=read('winding_a'),drain_peak_V=read('drain_v'),diode_PIV_V=vout-read('rect_min'),input_A=-read('in_a')))
        if amps<load:lo=duty
        else:hi=duty
    best=min(rows,key=lambda row:abs(row['delivered_A']-load))
    info=dict(profile=profile,switch_ohm=resistance,current_guard_A=current_guard,vin_V=vin,load_A=load,clamped_V=vout,frequency_Hz=frequency,L_H=inductance,temp_C=temperature,edge_ns=edge_ns,one_pulse_per_base_periods=skip,**best)
    info['stage_pass']=abs(best['delivered_A']-load)<.004 and abs(best['prior_A']-best['delivered_A'])<.005 and best['switch_peak_A']<=current_guard and best['drain_peak_V']<60 and best['diode_PIV_V']+10<60
    (out/'result.json').write_text(json.dumps(info,indent=2)+'\n')
    with (out/'sweep.csv').open('w') as f:
        w=csv.DictWriter(f,rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
    print(out,info['stage_pass'],round(best['switch_peak_A'],3),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('out','spice'):p.add_argument(n,type=Path)
    for n in ('vin','load','vout','frequency','inductance','temperature'):p.add_argument(n,type=float)
    p.add_argument('--edge-ns',type=float,default=8);p.add_argument('--skip',type=int,default=1)
    p.add_argument("--profile",choices=("lt8330","lt8364"),default="lt8330")
    p.add_argument("--switch-ohm",type=float)
    measure(**vars(p.parse_args()))
