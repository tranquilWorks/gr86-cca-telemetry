"""Join native trace ends that used the same copper land before a passive was moved."""
import argparse
import json
import math
from pathlib import Path
from shapely import Point,LineString
from grid_route import area

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('geometry',type=Path);p.add_argument('meta',type=Path);p.add_argument('ref');p.add_argument('output',type=Path);a=p.parse_args()
    metal=json.load(a.geometry.open())['metal']
    f=json.load(a.meta.open())[a.ref];layer=f['layer'];plan=[]
    for num,uid,net,center in f['pads']:
        pad=next(area(raw) for n,ls,k,r,raw,u in metal if u==uid and layer in ls)
        sites={}
        for n,ls,k,r,raw,u in metal:
            if n!=net or layer not in ls or k=='pad':continue
            for v in raw:
                if pad.buffer(.0003).covers(Point(v)):sites[tuple(v)]=max(sites.get(tuple(v),0),2*r)
        if len(sites)<2:continue
        connected={min(sites)};pieces=[];left=set(sites)-connected
        while left:
            _,x,y=min((math.dist(x,y),x,y) for x in connected for y in left)
            width=min(sites[x],sites[y],.80)
            if not pad.buffer(.001).covers(LineString([x,y])):raise ValueError('nonconvex land')
            pieces.append([layer,x,y,width]);connected.add(y);left.remove(y)
        plan.append([net,pieces])
    a.output.write_text(json.dumps(dict(routed=plan),indent=2)+'\n')
