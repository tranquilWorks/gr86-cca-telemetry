"""Test identified Schottky parts and series impedance in the captured low-side driver circuit."""
import argparse
import csv
import hashlib
import itertools
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares

def diode_model(name,amps,drops,cap_pf):
    # Fit the piecewise datasheet points to the forward equation at 25 C.
    vthermal=.02569258
    def predict(p):
        current,n,resistance=p
        return n*vthermal*np.log1p(np.array(amps)/np.exp(current))+resistance*np.array(amps)
    sol=least_squares(lambda p:predict(p)-drops,[-18,1.1,.1],bounds=([-35,.8,.0001],[-5,3,8]))
    log_is,ideality,resistance=sol.x;vj=.45;m=.36
    cj=cap_pf*(1+1/vj)**m
    line=f'.model {name} D(Is={np.exp(log_is):.13g} N={ideality:.13g} Rs={resistance:.13g} Cjo={cj:.10g}p Vj={vj} M={m} Tnom=25)'
    fits=[dict(current_A=i,table_V=v,fit_V=h) for i,v,h in zip(amps,drops,predict(sol.x))]
    return line,fits

def run(a):
    pmeg=[.001,.010,.100,.5,.7,1.]
    table={'BAT54H-Q-max':diode_model('din',[.0001,.001,.01,.03,.1],[.240,.320,.400,.500,.800],10),
           'PMEG4010CEJ-Q-typ':diode_model('dout',pmeg,[.210,.270,.340,.420,.450,.490],69),
           'PMEG4010CEJ-Q-max':diode_model('dout',pmeg,[.240,.310,.390,.490,.520,.570],77)}
    a.out.mkdir(exist_ok=True,parents=True)
    (a.out/'models.json').write_text(json.dumps(table,indent=2)+'\n')
    def one(item):
        name,cap,rs,delay,fall=item
        source=a.source/'13ns-100pF-7.5V-1.2V-13ns-both/edge.cir';raw=source.read_text()
        assert 'in_bypass' in raw and raw.count('.model fastd ')==1
        src=raw.replace('.model fastd D(Is=5n N=1.08 Rs=.5 Cjo=12p)',table['BAT54H-Q-max'][0]+'\n'+table[name][0])
        src=src.replace('Dfastin filtered sensein fastd','Rin_return filtered din_a 33\nDfastin din_a sensein din')
        src=src.replace('Dfastout local_gate senseout fastd',f'Rout_return local_gate dout_a {rs}\nDfastout dout_a senseout dout')
        src=src.replace('Cgate_input filtered ls 100p',f'Cgate_input filtered ls {cap}p').replace('TD=13n',f'TD={delay}n')
        src=src.replace('Vt=1.7 Vh=.5',f'Vt={fall+.5:g} Vh=.5')
        src=src.replace('.options method=','.temp 25\n.options method=')
        label=f'{name}-{cap}pF-{rs:g}ohm-{delay}ns-{fall:g}V';d=a.out/label;d.mkdir(exist_ok=True)
        (d/'edge.cir').write_text(src)
        row=dict(profile=label,diode_curve=name,C_pF=cap,discharge_R_ohm=rs,delay_ns=delay,fall_V=fall,
                 deck_sha256=hashlib.sha256(src.encode()).hexdigest(),solve='incomplete')
        with (d/'solver.log').open('wb') as f:r=subprocess.run([a.spice,'-b','edge.cir'],cwd=d,stdout=f,stderr=subprocess.STDOUT)
        if r.returncode or re.search(rb'(?im)timestep too small|aborted|^Error:',(d/'solver.log').read_bytes()):return row
        x=np.loadtxt(d/'edge.dat',skiprows=1);assert x.shape[1]==14 and x[-1,0]>260e-9
        t=x[:,0];common=np.maximum(0,np.minimum(x[:,5],x[:,6]));intg=np.trapezoid if hasattr(np,'trapezoid') else np.trapz
        row.update(solve='measured',common_A=common.max(),overlap_nJ=1e9*intg(common*(x[:,3]+x[:,4]),t),
                   input_diode_peak_A=x[:,12].max(),output_diode_peak_A=x[:,11].max(),
                   driver_supply_peak_A=-x[:,13].min(),initial_lower_VGS_min=x[t<50e-9,2].min())
        return row
    cases=itertools.product(list(table)[1:],(100,180,270),(.5,3.3),(4,26),(.8,1.2))
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(one,cases))
    with (a.out/'rated.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('source','out'):p.add_argument(n,type=Path)
    p.add_argument('--spice',default='ngspice');run(p.parse_args())
