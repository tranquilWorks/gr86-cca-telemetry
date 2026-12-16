"""Independent comparison with E9.4. Run with CAM Python and a trusted baseline E9 directory."""
from pathlib import Path
from xml.etree import ElementTree as ET
from tempfile import TemporaryDirectory
import csv,hashlib,json,sys,zipfile,math,re
import shapely as sh
from gerbonara import GerberFile
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
from cam_geometry import object_shape
base=Path(sys.argv[1])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(base/'cad/GR86_Rev1.kicad_pcb')=='5d36dbe2abd73b13bf3adcf0351e5d1d0725ce015c654124d39df4109270a7fd'
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def pins(d):
    entries=[(node.get('ref'),node.get('pin'),net.get('name'))
             for net in ET.parse(d/'checks/native.xml').findall('.//nets/net') for node in net]
    assert len(entries)==len(set(entries))
    return sorted(entries)
assert pins(base)==pins(home)
print('Same',len(pins(home)),'schematic pin assignments as E9.4')
def parts(d):
    return {r:(a['MPN'],a['LCSC Part #'],a['Manufacturer']) for a in read(d/'assembly/BOM.csv')
            for r in a['Designator'].split(',')}
assert parts(home)==parts(base) and len(parts(home))==366
for f in ('CPL','SMT','manual'):
    assert read(home/('assembly/'+f+'.csv'))==read(base/('assembly/'+f+'.csv'))
print('Same 366 factory parts, 356 SMT and 10 manual placements. U401 owner.')
def layers(d):
    with TemporaryDirectory() as folder,zipfile.ZipFile(d/'checks/plots-HOLD.zip') as z:
        ret=[]
        for suffix in ('gtl','gts','gtp'):
            p=Path(folder)/suffix
            p.write_bytes(z.read(next(n for n in z.namelist() if n.endswith('.'+suffix))))
            ret.append(GerberFile.open(p).objects)
        return ret
old,oldmask,oldpaste=layers(base)
cu,mask,paste=layers(home)
def flashes(layer):
    return sorted((str(o.attrs),tuple(round(n,6) for corners in o.bounding_box() for n in corners),
                   round(object_shape(o).area,8)) for o in layer)
assert flashes(oldpaste)==flashes(paste)
print('All',len(paste),'front stencil objects match E9.4 by reference, bounds and area')
def shape(layer,r,p):
    obj,=[o for o in layer if isinstance(o.attrs,dict) and o.attrs.get('.P')==(r,p)]
    return object_shape(obj),obj.attrs['.N'][0]
def at(layer,point):
    found,=[object_shape(o) for o in layer if object_shape(o).covers(point)]
    return found
openings=[object_shape(o) for o in mask]
targets=[]
for row in read(home/'checks/882/contacts.csv'):
    if (row['surface'],row['profile'],row['fillet_mm'],row['compression_mm'])!=('flat toe','standard','0.15','0.7'):continue
    r,p=row['ref'],row['pad']
    land,net=shape(cu,r,p)
    former,n=shape(old,r,p)
    assert n==net
    expected={'R1401':('SENSOR_REG','EXC_DIV_TOP'),'R1403':('EXC_FB','EXC_DIV_BOT')}[r][int(p)-1]
    assert net==expected
    aperture=at([o for o in paste if isinstance(o.attrs,dict) and o.attrs.get('.C')==(r,)],former.centroid)
    opening,=[o for o in openings if o.covers(former.centroid)]
    extension=.4 if r=='R1401' else .3
    sign=1 if land.centroid.x>former.centroid.x else -1
    shift=2 if sign>0 else 0
    for j,(x,y) in enumerate(zip(land.bounds,former.bounds)):
        assert abs((x-y)-(sign*extension if j==shift else 0))<1e-6
    assert aperture.symmetric_difference(former).area<.00001
    print("mask to copper Hausdorff mm",round(opening.hausdorff_distance(land),6))
    assert all(abs(a-b)<.000001 for a,b in zip(opening.bounds,land.bounds))
    assert opening.hausdorff_distance(land)<.01 # polygonal mask vs circular land corners
    assert land.buffer(.00001).covers(aperture)
    x=float(row['target_x_mm'])
    y=float(row['target_y_mm'])
    # Worst independent inward loss of 50 um for mask or 25 um copper.
    # Keep the original probe center to ease inspection transfer.
    tip=.10+.10+.70*math.tan(math.radians(2))
    pt=sh.Point(x,-y)
    reserve=min(pt.distance(opening.boundary)-.050,pt.distance(land.boundary)-.025)-tip
    assert opening.contains(pt) and land.contains(pt) and reserve>.025
    # Insulated shank radius 0.25 at the part plane. Include tilt and
    # registration and retain 0.15 around neighboring courtyard outlines.
    body=min(float(row['neighbor_mm'])-.15,float(row['x_reserve_mm'])+.15-.15)
    assert body>.075
    targets.append(dict(ref=r,pad=p,net=net,x_mm=x,y_mm=y,extension_mm=extension,
                        stencil_mm2=round(aperture.area,6),tip_margin_mm=row['x_reserve_mm'],
                        mask_etch_margin_mm=round(reserve,6),shank_margin_mm=round(body,6)))
assert len(targets)==4
for r in ('R1401','R1403'):
    a,b=[x for x in targets if x['ref']==r]
    assert a['stencil_mm2']==b['stencil_mm2']
assert min(math.hypot(x['x_mm']-y['x_mm'],x['y_mm']-y['y_mm']) for x in targets for y in targets if x!=y)>1.8
with (home/'checks/234/targets.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(targets[0]))
    w.writeheader()
    w.writerows(targets)
for x in targets:print(x['ref'],x['pad'],x['net'],'trial margins mm',x['tip_margin_mm'],x['mask_etch_margin_mm'],x['shank_margin_mm'])
print('HOLD until dimensions, mask, reflowed fillet, force and contact resistance are measured')
