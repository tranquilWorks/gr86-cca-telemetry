"""Independent comparison with frozen hardware (E9.5 through E9.7). Run with CAM Python and a trusted baseline E9 directory."""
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
assert sha(base/'cad/GR86_Rev1.kicad_pcb')=='38d688d84fc5fd6a5f78334933b105d93b2c180347ee456b30bd76555c5f81ad'
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def pins(d):
    entries=[(node.get('ref'),node.get('pin'),net.get('name'))
             for net in ET.parse(d/'checks/native.xml').findall('.//nets/net') for node in net]
    assert len(entries)==len(set(entries))
    return sorted(entries)
assert pins(base)==pins(home)
print('Same',len(pins(home)),'schematic pin assignments as E9.5')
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
print('All',len(paste),'front stencil objects match E9.5 by reference, bounds and area')
def shape(layer,r,p):
    obj,=[o for o in layer if isinstance(o.attrs,dict) and o.attrs.get('.P')==(r,p)]
    return object_shape(obj),obj.attrs['.N'][0]
def at(layer,point):
    found,=[object_shape(o) for o in layer if object_shape(o).covers(point)]
    return found
openings=[object_shape(o) for o in mask]
targets=[]
trials=[]
updated=[]
fresh={(r['ref'],r['pad']):r for r in read(home/'checks/07b/keepouts.csv')}
for row in read(home/'checks/82e/keepouts.csv'):
    r,p=row['ref'],row['pad']
    land,net=shape(cu,r,p)
    former,n=shape(old,r,p)
    assert n==net
    expected={'R1401':('SENSOR_REG','EXC_DIV_TOP'),'R1403':('EXC_FB','EXC_DIV_BOT')}[r][int(p)-1]
    assert net==expected
    aperture=at([o for o in paste if isinstance(o.attrs,dict) and o.attrs.get('.C')==(r,)],former.centroid)
    opening,=[o for o in openings if o.covers(former.centroid)]
    extension=.4 if r=='R1401' else .3
    assert former.equals(land)
    sign=1 if land.centroid.x>aperture.centroid.x else -1
    shift=2 if sign>0 else 0
    for j,(x,y) in enumerate(zip(land.bounds,aperture.bounds)):
        assert abs((x-y)-(sign*extension if j==shift else 0))<1e-6
    assert abs(land.area-aperture.area-extension*(land.bounds[3]-land.bounds[1]))<.00001
    print("mask to copper Hausdorff mm",round(opening.hausdorff_distance(land),6))
    assert all(abs(a-b)<.000001 for a,b in zip(opening.bounds,land.bounds))
    assert opening.hausdorff_distance(land)<.01 # polygonal mask vs circular land corners
    assert land.buffer(.00001).covers(aperture)
    mid,length,tol=(38.95,1.55,.10) if r=='R1401' else (42.7,1.60,.20)
    previous,=[t for t in read(base/'checks/234/targets.csv') if t['ref']==r and t['pad']==p]
    orig=float(previous['x_mm'])
    for name,x,tip,reg,stroke,shaft in [
        ('old',orig,.10,.10,.70,.25),
        ('outward',orig+(sign*.025 if r=='R1403' else 0),.10,.10,.70,.25),
        ('tighter',orig,.10,.05,.70,.20),
        ('F96',float(row['x_mm']),.03,.02,.50,.20),
        ('F98',float(fresh[r,p]['x_mm']),.03,.02,.50,.20)]:
        y=float(row['y_mm'])
        pt=sh.Point(x,-y)
        sweep=reg+stroke*math.tan(math.radians(2))
        inward=abs(x-mid)-(length+tol)/2-.05
        flat=inward-.15-tip-sweep
        if name=='F98':
            row=fresh[r,p]
            assert float(row['y_mm'])==y
        neighbor=float(row[{'F96':'distance_mm','F98':'distance_mm','outward':'trial_dist_mm'}.get(name,'old_dist_mm')])-.15-shaft-sweep
        shank=min(inward-shaft-sweep,neighbor)
        reserve=min(pt.distance(opening.boundary)-.05,pt.distance(land.boundary)-.025)-tip-sweep
        paste_margin=sign*(x-aperture.bounds[shift])-tip-sweep-.05
        assert opening.contains(pt) and land.contains(pt)
        record=dict(ref=r,pad=p,net=net,x_mm=round(x,3),y_mm=y,extension_mm=extension,
            stencil_mm2=round(aperture.area,6),tip_margin_mm=round(flat,6),
            mask_etch_margin_mm=round(reserve,6),shank_margin_mm=round(shank,6),
            paste_margin_mm=round(paste_margin,6),neighbor_mm=round(neighbor,6),
            scenario=name,radius_mm=tip,registration_mm=reg,stroke_mm=stroke,shank_radius_mm=shaft)
        if name=='F98':
            assert flat>0 and reserve>.025 and shank>.075 and paste_margin>0
            assert abs(pt.distance(aperture)-abs(x-aperture.bounds[shift]))<1e-6
            assert pt.distance(opening.boundary)>=reserve+tip+sweep+.05-1e-8
            updated.append(record)
            continue
        trials.append(record)
        if name=='F96':
            assert flat>0 and reserve>.025 and shank>.075 and paste_margin>0,record
            targets.append(record)
        elif name in ('old','outward') and r=='R1403':
            assert abs(shank-(.050555 if name=='old' else .075555))<.000001
with (home/'checks/82e/trials.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(trials[0]))
    w.writeheader()
    w.writerows(trials)
assert len(targets)==4
for r in ('R1401','R1403'):
    a,b=[x for x in targets if x['ref']==r]
    assert a['stencil_mm2']==b['stencil_mm2']
assert min(math.hypot(x['x_mm']-y['x_mm'],x['y_mm']-y['y_mm']) for x in targets for y in targets if x!=y)>1.8
with (home/'checks/82e/targets.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(targets[0]))
    w.writeheader()
    w.writerows(targets)
for x in targets:print(x['ref'],x['pad'],x['net'],'trial margins mm',x['tip_margin_mm'],x['mask_etch_margin_mm'],x['shank_margin_mm'])
print('HOLD until dimensions, mask, reflowed fillet, force and contact resistance are measured')

assert len(updated)==4 and all(math.hypot(a['x_mm']-b['x_mm'],a['y_mm']-b['y_mm'])>1.8
                             for a in updated for b in updated if a!=b)
with (home/'checks/07b/targets.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(updated[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(updated)
for r in updated:
    print('F98',r['ref'],r['pad'],r['net'],'mm mask/paste/tip/shank',
          *(r[k+'_mm'] for k in ('mask_etch_margin','paste_margin','tip_margin','shank_margin')))
