"""Locate acute copper tips in the union of native zone, pad and track contours for DRC repair."""
import argparse,json,math
from pathlib import Path
import pcbnew as p
def run(a):
    b=p.LoadBoard(str(a.board));results=[]
    for layer in (p.B_Cu,p.In2_Cu):
        merged=p.SHAPE_POLY_SET()
        for z in b.Zones():
            if z.IsOnLayer(layer) and not z.GetIsRuleArea() and z.HasFilledPolysForLayer(layer):
                merged.Append(z.GetFilledPolysList(layer).CloneDropTriangulation())
        for item in [*b.GetTracks(),*b.GetPads(),*b.GetDrawings(),*[g for f in b.GetFootprints() for g in f.GraphicalItems()]]:
            if item.IsOnLayer(layer):item.TransformShapeToPolygon(merged,layer,0,20000,p.ERROR_INSIDE)
        merged.Simplify()
        for ring in range(merged.OutlineCount()):
            shape=merged.COutline(ring);points=[(shape.CPoint(i).x/1e6,shape.CPoint(i).y/1e6) for i in range(shape.PointCount())]
            if len(points)<=5:continue
            sign=math.copysign(1,sum(x*y2-x2*y for (x,y),(x2,y2) in zip(points,points[1:]+points[:1])))
            for j,q in enumerate(points):
                u=points[j-1];n=len(points);k=j
                near=lambda p,t:max(abs(p[0]-t[0]),abs(p[1]-t[1]))<.0008
                while near(u,q) and k-j<n:
                    k+=1;q=points[k%n]
                tail=k+1;v=points[tail%n]
                while near(v,q) and tail-k<n:
                    tail+=1;v=points[tail%n]
                if math.dist(u,v)<=.08:continue
                x,y=u[0]-q[0],u[1]-q[1];X,Y=v[0]-q[0],v[1]-q[1]
                cross=x*Y-y*X
                if cross*sign>=0:continue
                angle=math.degrees(math.atan2(abs(cross),x*X+y*Y))
                if .02<angle<20:results.append(dict(layer=b.GetLayerName(layer),at_mm=q,neighbors_mm=[u,v],angle_deg=angle))
    a.out.write_text(json.dumps(results,indent=2)+'\n');print(len(results),'acute copper tips')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','out'):ap.add_argument(k,type=Path)
    run(ap.parse_args())
