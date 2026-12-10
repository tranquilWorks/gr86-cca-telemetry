"""Compare candidate ripple paths using the original two limiting 4,097-frequency return-ratio cases."""
import argparse,csv,json
from pathlib import Path
from native import read,verify
from refine_loop import trial
def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    data=json.loads(a.loop.read_text());a.out.mkdir(exist_ok=True,parents=True);records=[]
    for source,r,c in [('baseline',0,0),('sw',8200,3.3e-9),('sw',10000,3.3e-9),('clock',3300,3.3e-9),('clock',8200,3.3e-9)]:
        for label in ('phase','gain'):
            row=data[label+'_case'];profile=data['compensation_profiles'][int(row[label+'_profile'])]
            path=(r,c,2.2e-9,220,source) if r else None
            result=trial(parts,row,profile,0,a.out,f'{source}-{r}-{label}',injection=path)
            records.append([source,r,c,label,*result])
    with (a.out/'summary.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['excitation','R_ohm','C_F','baseline_limiting_case','crossings','unity_Hz','phase_deg','gain_dB']);w.writerows(records)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('xml','contract','loop','out'):p.add_argument(field,type=Path)
    run(p.parse_args())
