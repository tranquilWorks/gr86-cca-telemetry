"""Route between accessible points on each copper island, preserving the original open connections for audit."""
import argparse, itertools, json, math
from pathlib import Path
from types import SimpleNamespace
import shapely
from shapely import Polygon,Point,LineString,STRtree
from grid_route import area

def endpoints(d):
    bynet={};parents={};anchors={};metal={}
    def root(i):
        while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
        return i
    def join(a,b):
        x,y=root(a),root(b)
        if x!=y:parents[x]=y
    for n,layers,k,rad,raw,u in d['metal']:
        parents.setdefault(u,u)
        if k=='pad':
            geo=area(raw);pt=geo.representative_point();samples=[(pt.x,pt.y)]
            # Points lie inside the solderable pad. They also allow a narrow signal to escape
            # fine-pitch pins at the outer end without violating the nearby pad clearance.
            x,y,X,Y=geo.bounds
            for dx,dy in [(.83,0),(-.83,0),(0,.83),(0,-.83),(.5,.5),(-.5,-.5)]:
                v=Point(pt.x+dx*(X-x)/2,pt.y+dy*(Y-y)/2)
                if geo.buffer(-.018).contains(v):samples.append((v.x,v.y))
        elif k=='line':
            line=LineString(raw);geo=line.buffer(rad,quad_segs=5)
            samples=[*raw,*[(p.x,p.y) for p in [line.interpolate(fr,normalized=True) for fr in (.2,.5,.8)] if line.length>1]]
        else:geo=Point(raw[0]).buffer(rad);samples=[raw[0]]
        for l in layers:bynet.setdefault((n,l),[]).append((u,geo))
        anchors.setdefault(u,[]).extend([x,y,layers,'island '+k,u] for x,y in samples)
        metal[u]=k
    involved={n for n,_,_ in d['links']}
    for (n,l),items in bynet.items():
        if n not in involved:continue
        gs=[x[1] for x in items];tree=STRtree(gs)
        for i,j in zip(*tree.query(gs,predicate='dwithin',distance=.0003)):
            if i<j:join(items[i][0],items[j][0])
    groups={}
    for u,aa in anchors.items():groups.setdefault(root(u),[]).extend(aa)
    for n,a,b in d['links']:
        aa=groups[root(a[4])];bb=groups[root(b[4])]
        a.append(aa);b.append(bb)
    return d

if __name__=='__main__':
    import grid_route
    app=argparse.ArgumentParser(description=__doc__)
    for arg in ('geometry','kernel','out'):app.add_argument(arg,type=Path)
    app.add_argument('--pitch',type=float,default=.10);app.add_argument('--margin',type=float,default=6);app.add_argument('--limit',type=int);app.add_argument('--attempts',type=int,default=6)
    app.add_argument('--multi',type=Path,help='multi-source island search kernel')
    app.add_argument('--narrow',action='store_true');app.add_argument('--guard',type=float,default=.025)
    opt=app.parse_args();grid_route.main(opt,endpoints(json.loads(opt.geometry.read_text())))
