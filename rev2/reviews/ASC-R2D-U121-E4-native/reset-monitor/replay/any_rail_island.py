"""Connect disjoint power-copper islands without assuming the native ratsnest's nearest pair is routable."""
import argparse
import itertools
import json
import math
from pathlib import Path
from island_route import endpoints
from pad_route import solve

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('geometry','kernel','out'):p.add_argument(field,type=Path)
    p.add_argument('nets',nargs='+')
    p.add_argument('--pitch',type=float,default=.1);p.add_argument('--width',type=float,default=.38)
    p.add_argument('--margin',type=float,default=22);a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True);d=endpoints(json.loads(a.geometry.read_text()))
    results=[]
    for net in a.nets:
        groups={}
        for n,u,v in d['links']:
            if n==net:
                for pt in (u,v):groups[id(pt[5])]=pt
        for idx,(u,v) in enumerate(itertools.combinations(groups.values(),2)):
            # Centre the window on the closest known anchors across these two islands.
            aa=u[5];bb=v[5]
            x,y=min(itertools.product(aa,bb),key=lambda ab:math.dist(ab[0][:2],ab[1][:2]))
            route=solve(d,(net,[*x,aa],[*y,bb]),a.pitch,a.width,a.margin,a.kernel)
            if route:
                dest=a.out/f'{net}-{idx}.json'
                dest.write_text(json.dumps(dict(routed=[[net,route]])))
            results.append(dict(net=net,pair=idx,start=x[:2],end=y[:2],parts=len(route),length_mm=sum(math.dist(m[1],m[2]) for m in route)))
            print(net,idx,len(route),flush=True)
    (a.out/'outcomes.json').write_text(json.dumps(results,indent=2)+'\n')
