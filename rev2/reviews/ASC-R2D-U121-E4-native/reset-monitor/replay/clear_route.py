"""Repair a single copper crossing by moving a proposed via or locally bridging the crossed trace."""
import argparse
import json
import math
from pathlib import Path
from shapely import LineString, Point, STRtree, box, union_all
from grid_route import area

class Clearance:
    def __init__(self, data, net, skipped, region):
        self.obstacles=[[] for _ in range(4)]
        self.via=[]
        clearance=data['net_clearance_mm']
        def add(g, ls, gap):
            for l in ls:self.obstacles[l].append(g.buffer(gap))
            self.via.append(g.buffer(gap))
        for n,ls,k,r,raw,u in data['metal']:
            if u in skipped:continue
            g=area(raw) if k=='pad' else Point(raw[0]).buffer(r) if k=='via' else LineString(raw).buffer(r)
            if not region.intersects(g):continue
            gap=max(.15,clearance.get(n,0),clearance.get(net,0),r if k=='pad' else 0)+.004
            if n!=net:add(g,ls,gap)
            elif k=='pad':self.via.append(g.buffer(.06))
            elif k=='via':self.via.append(g.buffer(.02))
        for n,at,r,plated in data['holes']:
            g=Point(at).buffer(r)
            if not region.intersects(g):continue
            self.via.append(g.buffer(.30 if plated else .25))
            if n!=net:add(g,range(4),.254)
        for ls,no_tracks,no_vias,polys in data['rules']:
            g=area(polys)
            if not region.intersects(g):continue
            if no_tracks:
                for l in ls:self.obstacles[l].append(g)
            if no_tracks or no_vias:self.via.append(g)
        self.layers=[union_all(g) for g in self.obstacles]
        self.drills=union_all(self.via)
    def clear(self,path):
        for layer,a,b,width in path:
            if layer==-1:
                if self.drills.distance(Point(a))<.30:return False
            elif self.layers[layer].distance(LineString([a,b]))<width/2:return False
        return True

def copper(path):
    return [(set(range(4)) if l==-1 else {l},Point(a).buffer(.30) if l==-1 else LineString([a,b]).buffer(w/2)) for l,a,b,w in path]
def compatible(a,b,gap):
    return all(not ls.intersection(lt) or g.distance(h)>=gap for ls,g in a for lt,h in b)
def trace(l,pts,width):
    return [[l,a,b,width] for a,b in zip(pts,pts[1:]) if math.dist(a,b)>.000001]
def run(a):
    d=json.load(a.geometry.open());plan=json.load(a.plan.open());cut,=plan['cuts']
    obj=next(v for v in d['metal'] if v[-1]==cut[-1])
    if obj[2]!='line':raise ValueError('crossing must be a trace')
    other,ls,_,radius,(p,q),uid=obj;layer,=ls;net,path=plan['routed'][0]
    center=LineString([p,q]);region=center.envelope.buffer(7)
    new=Clearance(d,net,{uid},region);old=Clearance(d,other,{uid},region)
    gap=max(.15,d['net_clearance_mm'].get(net,0),d['net_clearance_mm'].get(other,0))+.004
    options=[(0,path)]
    for ll,v,_,_ in path:
        if ll!=-1 or Point(v).distance(center)>1:continue
        for dx in range(-22,23):
            for dy in range(-22,23):
                if dx==dy==0:continue
                moved=[round(v[0]+.065*dx,6),round(v[1]+.065*dy,6)]
                variant=[[k,moved if x==v else x,moved if y==v else y,w] for k,x,y,w in path]
                changed=[s for s,t in zip(variant,path) if s!=t]
                if new.clear(changed):options.append((math.dist(v,moved),variant))
    choices=[(0,trace(layer,[p,q],2*radius))]
    delta=[q[i]-p[i] for i in range(2)];length=math.hypot(*delta);nx,ny=-delta[1]/length,delta[0]/length
    def point(t,s):return [round(p[0]+delta[0]*t+s*nx,6),round(p[1]+delta[1]*t+s*ny,6)]
    for t1,t2 in ((.15,.85),(.10,.50),(.40,.9),(.30,.75),(.05,.95)):
        for i in (*range(-28,0),*range(1,29)):
            bend=trace(layer,[p,point(t1,i*.07),point(t2,i*.07),q],2*radius)
            if old.clear(bend):choices.append((abs(i*.07)+.04,bend))
    for s1 in (0,.25,-.25,.55,-.55,1,-1):
        for s2 in (0,.25,-.25,.55,-.55,1,-1):
            for t1,t2 in ((0,1),(.10,.90),(.2,.8),(-.05,1.05)):
                v,w=point(t1,s1),point(t2,s2)
                for bridge in range(4):
                    if bridge==layer:continue
                    route=trace(layer,[p,v],2*radius)+[[-1,v,v,.6],*trace(bridge,[v,w],2*radius),[-1,w,w,.6]]+trace(layer,[w,q],2*radius)
                    if old.clear(route):choices.append((2+abs(s1)+abs(s2),route))
    original=copper(choices[0][1]);ret=[]
    for cost,variant in sorted(options,key=lambda o:o[0]):
        body=copper(variant)
        for extra,bend in choices:
            if compatible(body,original if not extra else copper(bend),gap):
                change=dict(plan,routed=[[net,variant]],cuts=[cut] if extra else [],retained=[[other,bend]] if extra else [])
                ret.append((cost+extra,change))
    a.out.mkdir(parents=True,exist_ok=True)
    for i,(_,v) in enumerate(sorted(ret,key=lambda o:o[0])[:8]):
        (a.out/f'{i}.json').write_text(json.dumps(v,separators=(',',':')))
    print(net,other,len(options),'via positions',len(choices),'neighbor options',len(ret),'compatible')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('geometry','plan','out'):p.add_argument(k,type=Path)
    run(p.parse_args())
