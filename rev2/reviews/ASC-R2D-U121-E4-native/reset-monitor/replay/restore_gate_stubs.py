"""Preserve every clear portion of the three displaced copper segments near the compact low-side gate."""
import argparse,json
from pathlib import Path
from shapely import LineString,Point,union_all
from grid_route import area
def build(orig,base,out):
    src=json.loads(orig.read_text());d=json.loads(base.read_text());result=[]
    ids={'61716c84-abba-46ed-9a81-3f1d5bb4bfd2','2721e18f-1e1a-44f5-8d3a-e72d1ffee311','28dda5cc-833b-465f-ae2f-79d65bf8c103'}
    gates={'5V_LO','5V_LO_GATE','5V_LS_SENSE'}
    for n,l,_,r,pts,u in src['metal']:
        if u not in ids:continue
        route=LineString(pts);obstacles=[]
        for other,ll,k,rr,raw,uid in d['metal']:
            if other not in gates or l[0] not in ll:continue
            shape=area(raw) if k=='pad' else Point(raw[0]).buffer(rr) if k=='via' else LineString(raw).buffer(rr)
            gap=max(.25,d['net_clearance_mm'].get(other,0),d['net_clearance_mm'].get(n,0))
            obstacles.append(shape.buffer(gap+r+.025))
        clear=route.difference(union_all(obstacles))
        pieces=[a for a in getattr(clear,'geoms',[clear]) if a.length>.10 and min(a.distance(Point(p)) for p in pts)<.00001]
        result.append([n,[[l[0],list(a.coords[0]),list(a.coords[-1]),r*2] for a in pieces]])
    assert len(result)==3
    out.write_text(json.dumps(dict(routed=result),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['orig','base','out']:p.add_argument(n,type=Path)
    build(**vars(p.parse_args()))
