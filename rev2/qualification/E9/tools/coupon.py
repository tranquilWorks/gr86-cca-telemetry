"""Quasi-static screening sections, including absent L3 and broadened launches."""
from pathlib import Path
from itertools import product
import io,csv,subprocess,sys
home=Path(__file__).resolve().parents[1]
exe=Path(sys.argv[1])/'modes'
jobs=[]
# L5 reference for L4. Bound upper return with L3, deeper L2, or absent.
for stack,inner,foil,core in [('E9',.160,.035,.574),('7628B',.150,.030,.624)]:
    for layer,w,h,t,dk in [('L6',.21,.203,.07,4.4),('L4',.15,inner,foil,4.6),('L1-launch',.22,.203,.07,4.4)]:
        for back,side,etch in product(([core,core+foil+inner,1.2] if layer=='L4' else [1.2]),[.3505,1.],[-.1,-.05,0,.05,.1]):
            width=w*(1-etch)
            jobs.append([stack,layer,etch,int(layer=='L4'),2,width,w+.23-width,h*(1+etch),t*(1-etch),dk-etch*2,side,back])
data=''.join(' '.join(map(str,[i,*job[3:]]))+'\n' for i,job in enumerate(jobs))
results=subprocess.check_output([exe],input=data,text=True)
rows={int(r['id']):list(map(float,list(r.values())[1:])) for r in csv.DictReader(io.StringIO(results))}
assert len(rows)==len(jobs)==100
with (home/'checks/46c/coupons.csv').open('w') as f:
    out=csv.writer(f)
    out.writerow('stack layer etch inner mesh width gap h copper Dk side back differential_ohm ps_per_mm within_81_99'.split())
    for i,job in enumerate(jobs):
        z=2*rows[i][0]
        out.writerow([*job,z,rows[i][1],81<=z<=99])
        if not job[2] and job[-2]<1:print(job[:2],job[-1],z)
