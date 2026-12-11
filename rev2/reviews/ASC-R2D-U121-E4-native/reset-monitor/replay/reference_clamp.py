"""Tabulate the manufacturer's soft-start reference diode and retain its input current."""
import argparse
import bisect
import csv
import json
import math
import re
import shutil
from pathlib import Path
from equivalent_macro import transform
IS=1e-15
RS=.005
N=.001
VT=8.617333262e-5*(273.15+27)
R=10000.
def dc(ss):
    # Find diode junction voltage at the intersection of its I–V curve and R4.
    v=ss-.8;lo=min(-1.3,v-.05);hi=min(.004,max(.003,v+.05))
    for _ in range(70):
        vd=(lo+hi)/2
        current=IS*math.expm1(min(110,vd/(VT*N)))
        if vd+(R+RS)*current>v:hi=vd
        else:lo=vd
    return .8+(lo+hi)/2+RS*(v-(lo+hi)/2)/(R+RS)
def run(a):
    origin=a.source/'controller.lib';macro=transform(origin.read_bytes()).decode('latin1')
    axis=sorted(set([-.5,-.05,0,.5,.75,.79,.795,.798,.799,1.,1.5,2,3.3,5]+[.799+i*.00001 for i in range(301)]+[.802+i*.00025 for i in range(193)]+[.85+i*.005 for i in range(31)]))
    axis=sorted({round(x,10) for x in axis+[1+i*.025 for i in range(161)]})
    values=[dc(x) for x in axis]
    max_error=0
    for i,(u,v) in enumerate(zip(axis,axis[1:])):
        for j in range(1,16):
            f=j/16;ss=u+(v-u)*f;max_error=max(max_error,abs(dc(ss)-values[i]*(1-f)-values[i+1]*f))
    # Only E5 senses VREF. The 10 kΩ input branch still loads SS/TRK.
    for pattern in (r'^D_U1_D3 .*$',r'^V_U1_V1 .*$',r'^I_U1_I1 .*$',r'^R_U1_R4 .*$'):
        macro,n=re.subn(pattern,'',macro,flags=re.M);assert n==1
    assert 'U1_N01140' not in macro
    pairs=',\n+ '.join(f'{x:.10g},{v:.12g}' for x,v in zip(axis,values))
    block=f'B_U1_REF VREF AGND V={{pwl(v(SS_TRK,AGND),{pairs})}}\nR_U1_R4 SS_TRK VREF 10k\nI_U1_I1 AGND SS_TRK DC 10u\n'
    macro=macro.replace('G_U1_E5 AGND COMP',block+'G_U1_E5 AGND COMP',1)
    a.out.mkdir(exist_ok=True,parents=True)
    for n in ('.spiceinit','cold.cir'):shutil.copyfile(a.source/n,a.out/n)
    (a.out/'controller.lib').write_bytes(macro.encode('latin1'))
    with (a.out/'dc-transfer.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['SS_V','reference_V']);w.writerows(zip(axis,values))
    (a.out/'reference.json').write_text(json.dumps({'max_interpolation_error_V':max_error,'T_C':27,'diode_transit_time_omitted_s':10e-12,'R_ohm':R,'R_series_ohm':RS,'emission_coefficient':N,'saturation_A':IS,'checks_per_interval':15,'supply_current_source_A':10e-6},indent=2)+'\n')
    assert max_error<3e-6
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('source',type=Path);ap.add_argument('out',type=Path);run(ap.parse_args())
