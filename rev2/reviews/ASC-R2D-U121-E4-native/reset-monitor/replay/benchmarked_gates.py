"""Apply the minimum-error 80 V resistive benchmark fits to the populated regulator fixtures."""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from smooth_pair import run

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('benchmark','direct','changed','out'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=4);p.add_argument('--max-ns',type=float,default=2);p.add_argument('--method',default='gear');a=p.parse_args()
    with a.benchmark.open() as f:rr=list(csv.DictReader(f))
    a.channel_fits={}
    for label,part in [('upper','BUK9M43-100E'),('lower','BUK9M120-100E')]:
        best=min((r for r in rr if r['part']==part and r['solve']=='measured'),key=lambda r:float(r['maximum_relative_error']))
        a.channel_fits[label]=dict(part=part,roll=float(best['roll_V']),rg=float(best['internal_gate_ohm']),plateau=float(best['plateau_V']),max_relative_timing_error=float(best['maximum_relative_error']))
    a.out.mkdir(exist_ok=True,parents=True);(a.out/'fits.json').write_text(json.dumps(a.channel_fits,indent=2)+'\n')
    cases=['16-3.3-3.3-0.503-0.04-0.15-420','8-3.267-3.135-0.503-0.16-0.99-420']
    jobs=[(label,path/'clock-locked'/name,a.channel_fits['lower']['plateau']) for label,path in [('direct',a.direct),('high-4p7',a.changed)] for name in cases]
    with ThreadPoolExecutor(a.jobs) as ex:rows=list(ex.map(lambda j:run(j,a),jobs))
    with (a.out/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
