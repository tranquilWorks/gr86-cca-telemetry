"""Fit legends at their original text size against native glyph and pad geometry."""
import argparse,json,itertools,math
from pathlib import Path
from shapely import STRtree,box
from shapely.affinity import translate
from grid_route import area
def go(a):
    d=json.loads(a.input.read_text());outline=area(d['outline']).buffer(-.30)
    fixed={s:[area(v) for side,v in d['blocked'] if v and side==s] for s in ('front','back')}
    moved=[]
    for uid,side,name,pos,forms in sorted(d['movable'],key=lambda r:len(r[2]),reverse=True):
        geometries=[(angle,area(v)) for angle,v in forms];tree=STRtree(fixed[side])
        extent=20 if len(name)>8 else 8
        step=.3;bound=math.ceil(extent/step)
        options=sorted((x*x+y*y+.8*turn,turn,x*step,y*step) for (x,y),turn in itertools.product(itertools.product(range(-bound,bound+1),repeat=2),range(len(forms))) if (x*x+y*y)*step**2<=extent**2)
        for score,turn,dx,dy in options:
            angle,shape=geometries[turn];candidate=translate(shape,xoff=dx,yoff=dy)
            if not outline.contains(candidate) or len(tree.query(candidate,predicate='dwithin',distance=.19)):continue
            fixed[side].append(candidate);moved.append([uid,angle,dx,dy]);break
        else:fixed[side].append(geometries[0][1])
    a.output.write_text(json.dumps(moved,indent=2)+'\n');print(len(moved),'of',len(d['movable']))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('input','output'):ap.add_argument(k,type=Path)
    go(ap.parse_args())
