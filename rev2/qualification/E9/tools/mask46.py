"""Compare real flashed stencil shapes with finished mask openings at the nine land pairs."""
import csv,sys
from pathlib import Path
from gerbonara import GerberFile
import shapely as sh
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
from cam_geometry import object_shape
d=Path(sys.argv[1])/'films'
def features(ext):
    objs=GerberFile.open(next(d.glob('*.'+ext))).objects
    assert all(o.polarity_dark for o in objs)
    return list(sh.get_parts(sh.union_all([object_shape(o) for o in objs])))
mask,paste=map(features,['gts','gtp'])
pads={}
for r in csv.DictReader(open(home/'checks/46c/lands.csv')):
    pads.setdefault((r['ref'],int(r['pad'])),[]).append(sh.Point(float(r['x_mm']),-float(r['y_mm'])))
def at(layer,ref,n):
    return sh.union_all([p for p in layer if any(p.covers(pt) for pt in pads[ref,n])])
for ref,pairs in [('U1301',[3,5,8,9,10,12,13]),('U1401',[9,10])]:
    for n in pairs:
        a,b=[at(mask,ref,i) for i in (n,n+1)]
        if ref=="U1401":
            c,e=[sh.union_all([q for q in paste if q.intersects(m)]) for m in (a,b)]
        else:c,e=[at(paste,ref,i) for i in (n,n+1)]
        assert not any(p.is_empty for p in (a,b,c,e)),(ref,n)
        assert c.distance(e)>0
        print(ref,n,n+1,'mask gap',round(a.distance(b),6),'paste gap',round(c.distance(e),6))
