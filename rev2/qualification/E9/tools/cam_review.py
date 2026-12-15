"""Audit one six-layer CAM export, including unlabelled groups and L4 return coverage."""
import json,sys
from pathlib import Path
import shapely as sh
from gerbonara import GerberFile
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root.parent),str(root.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools')]
from cam_geometry import object_shape
from copper6 import compare

work,geometry,output=map(Path,sys.argv[1:])
films=work/'films'
front,=films.glob('*.gtl')
pads=[object_shape(obj) for obj in GerberFile.open(front).objects
      if isinstance(obj.attrs,dict) and list(obj.attrs.get('.P',()))[:2]==['C532','2']]
assert len(pads)==1,len(pads)
tracks=json.loads(geometry.read_text())['t']
result={}
def inspect(layer,islands,names):
    if layer==1:
        oil=sh.union_all([p for p,n in zip(islands,names) if n=={'OIL_5V'}])
        assert not oil.is_empty
        result['C532_2_to_OIL_5V_mm']=pads[0].distance(oil)
    if layer not in (2,3,5):return
    ground=sh.union_all([p for p,n in zip(islands,names) if n=={'GND'}])
    other=sh.union_all([p for p,n in zip(islands,names) if n!={'GND'}])
    for net in ('USB_DP','USB_DM'):
        lines=[sh.LineString([(x,-y) for x,y in (t['a'],t['b'])]) for t in tracks
               if t['l']==3 and t['n']==net]
        path=sh.union_all(lines)
        result[f'{net}_L4_over_L{layer}']=dict(trace_mm=path.length,
            ground_mm=path.intersection(ground).length,other_mm=path.intersection(other).length,
            projected_ground_fraction=path.intersection(ground).length/path.length)

r=compare(films,work/'test.d356',inspect)
r.update(result)
output.write_text(json.dumps(r,indent=2)+'\n')
print(output.name,r['nets'],r['unprobed_conductive_groups'],result)
sys.exit(int(any(r[k] for k in ('unmatched','opens','shorts','unprobed_conductive_groups'))))
