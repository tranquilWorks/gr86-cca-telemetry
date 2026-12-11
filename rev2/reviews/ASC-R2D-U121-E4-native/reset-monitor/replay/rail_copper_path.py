"""Estimate load paths through the connected, multilayer native 5 V copper."""
import argparse
import collections
import csv
import heapq
import itertools
import json
import math
from pathlib import Path
from shapely import Point,LineString,STRtree
from shapely.ops import nearest_points
from grid_route import area

def components(data,net,hot_width_fraction=.90,hot_plating_mm=.020):
    if not (0 < hot_width_fraction <= 1 and hot_plating_mm > 0):raise ValueError("invalid hot copper dimensions")
    objs=[];sources=collections.defaultdict(list);surface=[[] for _ in range(4)]
    for n,ls,k,r,raw,u in data['metal']:
        if n!=net:continue
        for layer in ls:
            base=area(raw) if k=='pad' else Point(raw[0]) if k=='via' else LineString(raw)
            shape=base if k=='pad' else base.buffer(r)
            i=len(objs);objs.append((u,layer,k,r,base,shape));sources[u].append(i);surface[layer].append(i)
    segments={i:{0.,o[4].length} for i,o in enumerate(objs) if o[2]=='line'}
    edges=[]
    def node(i,p):
        if i not in segments:return (i,0.)
        distance=round(objs[i][4].project(p),7)
        segments[i].add(distance);return (i,distance)
    for layer,ids in enumerate(surface):
        if not ids:continue
        shapes=[objs[i][5] for i in ids];indices=STRtree(shapes)
        for ii,jj in zip(*indices.query(shapes,predicate='dwithin',distance=.0001)):
            if ii>=jj:continue
            i=ids[ii];j=ids[jj];g=objs[i][4];h=objs[j][4]
            hit=g.intersection(h)
            hits=[]
            for ent in getattr(hit,'geoms',[hit]):
                if ent.is_empty:continue
                if ent.geom_type=='Point':hits.append((ent,ent))
                if ent.geom_type=='LineString':hits.extend((p,p) for p in (Point(ent.coords[0]),Point(ent.coords[-1])))
            if not hits:hits=[nearest_points(g,h)]
            for p,q in hits:edges.append((node(i,p),node(j,q),0.,0.,0.,'contact',''))
    for i,pts in segments.items():
        u,layer,_,radius,geom,_=objs[i];width=2*radius;t=.07 if layer in (0,3) else .035;tmin=.06 if layer in (0,3) else .030
        ss=sorted(pts)
        for lo,hi in zip(ss,ss[1:]):
            length=hi-lo
            r20=.01724*length/(1000*width*t)
            rhot=.01724*(1+.00393*105)*length/(1000*hot_width_fraction*width*tmin)
            edges.append(((i,lo),(i,hi),r20,rhot,length,('F.Cu','In1.Cu','In2.Cu','B.Cu')[layer],u))
    holes={tuple(pt):(2*r,pth) for n,pt,r,pth in data['holes'] if n==net}
    for uid,ids in sources.items():
        if len(ids)<2:continue
        ids=sorted(ids,key=lambda i:objs[i][1]);obj=objs[ids[0]]
        pt=obj[4] if obj[2]=='via' else obj[4].centroid
        hole=min(holes,key=lambda v:Point(v).distance(pt));diam,_=holes[hole]
        if Point(hole).distance(pt)>.08:raise ValueError(('unmatched plated hole',uid))
        # Layer-center positions from the native stack, scaled to 1.67 mm for the hot case.
        z=[.035,.2905,1.3455,1.601];plating=.020
        for i,j in zip(ids,ids[1:]):
            dl=z[objs[j][1]]-z[objs[i][1]]
            r=.01724*dl/(1000*math.pi*diam*plating)
            edges.append(((i,0.),(j,0.),r,r*(1+.00393*105)*1.67/1.6*plating/hot_plating_mm,dl,'barrel',uid))
    graph=collections.defaultdict(list)
    for k,(s,t,*_) in enumerate(edges):
        graph[s].append((t,k));graph[t].append((s,k))
    return sources,edges,graph

def path(graph,edges,start,ends):
    dist={s:0 for s in start};prev={};seq=itertools.count();queue=[(0,next(seq),s) for s in start];heapq.heapify(queue)
    while queue:
        cost,_,p=heapq.heappop(queue)
        if cost>dist[p]:continue
        if p in ends:
            steps=[]
            while p in prev:p,k=prev[p];steps.append(edges[k])
            return steps[::-1]
        for q,k in graph[p]:
            nc=cost+edges[k][3]
            if nc<dist.get(q,math.inf):
                dist[q]=nc;prev[q]=(p,k);heapq.heappush(queue,(nc,next(seq),q))
    return None

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('geometry',type=Path);p.add_argument('metadata',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    d=json.load(a.geometry.open());meta=json.load(a.metadata.open());pins={ref+'.'+num:(u,n) for ref,fp in meta.items() for num,u,n,pt in fp['pads']};rows=[];details=[]
    for net,source in [('+5V','R128.2'),('5V_SOURCE','TP122.1')]:
        objects,edges,graph=components(d,net);go=[(i,0.) for i in objects[pins[source][0]]]
        for dest,(u,n) in sorted(pins.items()):
            if n!=net or dest==source:continue
            steps=path(graph,edges,go,{(i,0.) for i in objects[u]})
            row=dict(net=net,source=source,destination=dest,connected=steps is not None)
            if steps is not None:
                row.update(length_mm=sum(e[4] for e in steps if e[5] not in ('contact','barrel')),nominal_mohm=1000*sum(e[2] for e in steps),hot_mohm=1000*sum(e[3] for e in steps),via_barrels=len({e[6] for e in steps if e[5]=='barrel'}))
                for e in steps:
                    if e[5]!='contact':details.append(dict(source=source,destination=dest,layer=e[5],native_uuid=e[6],length_mm=e[4],hot_mohm=e[3]*1000))
            rows.append(row)
    a.out.mkdir(exist_ok=True,parents=True)
    for name,records in [('pin-paths.csv',rows),('segments.csv',details)]:
        with (a.out/name).open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in records for k in r)),lineterminator='\n');w.writeheader();w.writerows(records)
