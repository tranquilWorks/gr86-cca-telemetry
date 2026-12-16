"""Compare E9.5 fixed fixture targets with copper and original stencil from plotted Gerbers.
Run with a path to rev2/qualification/E9. Assumes axis-aligned apertures used by E9.5 only.
No fillet prediction. Negative paste clearance calls for measuring solder after reflow.
"""
import math, sys, csv, re, zipfile, pathlib
root=pathlib.Path(sys.argv[1])
def rows(p):
    with (root/p).open() as f:
        return list(csv.DictReader(f))
# Nominal body and positive half-span tolerance. R1403 family dimensions from
# https://www.resistor.today/upload/soft/datasheet/PTFR.pdf page 2.
# Confirm with supplier and check the actual lot.
sizes={'R1401':(1.55,.10),'R1403':(1.60,.20)}
with zipfile.ZipFile(root/'checks/plots-HOLD.zip') as z:
    def flashes(suffix):
        source=z.read(next(n for n in z.namelist() if n.endswith(suffix))).decode()
        assert '%FSLAX46Y46*%' in source
        shapes={}
        hits=[]
        for line in source.splitlines():
            m=re.fullmatch(r'%ADD(\d+)(R|RoundRect),([^*]+)\*%',line)
            if m:
                d,typ,params=m.groups()
                args=list(map(float,params.split('X')))
                shapes[d]=args[0]/2 if typ=='R' else max(args[1:9:2])+args[0]
            m=re.fullmatch(r'D(\d+)\*',line)
            if m:active=m[1]
            m=re.fullmatch(r'X(-?\d+)Y(-?\d+)D03\*',line)
            if m and active in shapes:
                hits.append((int(m[1])/1e6,-int(m[2])/1e6,shapes[active]))
        return hits
    copper,paste=flashes('gtl'),flashes('gtp')
def envelope(radius,reg,stroke=.70):
    return radius+reg+stroke*math.tan(math.radians(2))
for entry in rows('checks/234/targets.csv'):
    ref,pad=entry['ref'],entry['pad']
    x,y=float(entry['x_mm']),float(entry['y_mm'])
    def find(group):
        (xx,_,r),=[v for v in group if abs(v[0]-x)<.7 and abs(v[1]-y)<1e-5]
        return xx,r
    cx,cr=find(copper)
    px,pr=find(paste)
    sign=1 if cx>px else -1
    outer=cx+sign*cr
    edge=px+sign*pr
    mid=next(float(t['Mid X'].replace('mm','')) for t in rows('assembly/CPL.csv') if t['Designator']==ref)
    nominal,tol=sizes[ref]
    max_body=(nominal+tol)/2+.05
    trial=envelope(.1,.1)
    delta=abs(x-mid)-max_body
    print(ref,pad,entry['net'],'target',x,'stencil edge',round(edge,4),'outer copper',round(outer,4))
    for desc,num in [
        ('tip clearance to original printed aperture',sign*(x-edge)-trial),
        ('max fillet beyond worst placed body before tip overlap',delta-trial),
        ('inward tip margin at 0.15 mm fillet',delta-trial-.15),
        ('inward shank margin at 0.25 mm shank radius',delta-envelope(.25,.1)),
        ('outward margin at 0.05 mm mask loss',sign*(outer-x)-trial-.05),
    ]:print(' ',desc,round(num*1000,2),'um')
    alt=(outer+edge)/2
    reserve=abs(outer-edge)/2-.050-envelope(.04,.03)
    print('  Trial fine head at X',round(alt,3),'Y',y,'with 50 um mask and stencil allowances, equal margins',round(reserve*1000,2),'um before solder spread')
