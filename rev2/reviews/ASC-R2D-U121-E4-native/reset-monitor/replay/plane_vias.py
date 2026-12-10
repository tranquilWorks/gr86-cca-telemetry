"""Stitch disconnected ground fills where inner and outer copper overlap and the drill clears pads."""
import argparse
import json
import re
from pathlib import Path
import numpy as np
from shapely import Point,Polygon,LineString,STRtree,make_valid,union_all,contains_xy,intersects_xy
from grid_route import area
LAYERS={'F.Cu':0,'In1.Cu':1,'In2.Cu':2,'B.Cu':3}

def polygons(board):
    doc=board.read_text()
    for z in re.findall(r'^\t\(zone\n.*?^\t\)',doc,re.S|re.M):
        if '(net_name "GND")' not in z or '(keepout' in z:continue
        for fill in re.findall(r'^\t\t\(filled_polygon\n.*?^\t\t\)',z,re.S|re.M):
            layer=LAYERS[re.search(r'\(layer "([^"]+)"\)',fill)[1]]
            coords=[(float(x),float(y)) for x,y in re.findall(r'\(xy ([\d.\-]+) ([\d.\-]+)\)',fill)]
            if len(coords)<3:continue
            geom=make_valid(Polygon(coords))
            for p in getattr(geom,'geoms',[geom]):
                if p.geom_type=='Polygon' and p.area>.20:yield layer,p

def go(a):
    data=json.loads(a.geometry.read_text())
    bylayer=[[] for i in range(4)]
    for l,p in polygons(a.board):bylayer[l].append(p)
    polys=[];layers=[]
    for l,pp in enumerate(bylayer):
        g=union_all(pp)
        for p in getattr(g,'geoms',[g]):
            if p.geom_type=='Polygon':polys.append(p);layers.append(l)
    tree=STRtree(polys);parents=list(range(len(polys)))
    def root(x):
        while parents[x]!=x:parents[x]=parents[parents[x]];x=parents[x]
        return x
    def join(items):
        if items:
            for i in items[1:]:parents[root(i)]=root(items[0])
    obstacles=[];through=[];classes=data['classes']
    for net,ls,k,r,raw,uid in data['metal']:
        if k=='pad':g=area(raw)
        elif k=='line':g=LineString(raw).buffer(r,quad_segs=6)
        else:g=Point(raw[0]).buffer(r)
        if k=='pad':obstacles.append(g.buffer(max(.36,r+.32) if net=='GND' else max(.51,r+.32),quad_segs=6))
        if k=='via':
            obstacles.append(g.buffer(.27))
            if net=='GND':through.append((Point(raw[0]),ls))
        if net!='GND':
            sep=.60 if classes.get(net)=='HV100' else .25 if classes.get(net) in ('GATE','PROTECTED') else .15
            obstacles.append(g.buffer(.32+sep,quad_segs=6))
    for net,at,r,pth in data['holes']:
        obstacles.append(Point(at).buffer(r+.41))
        if pth and net=='GND':through.append((Point(at),range(4)))
    for ls,nt,nv,g in data['rules']:
        if nv:obstacles.append(area(g).buffer(.32))
    for point,ls in through:
        join([i for i in tree.query(point.buffer(.31),predicate='intersects') if layers[i] in ls])
    block=union_all(obstacles);outline=area(data['outline']).buffer(-.82)
    candidates=[]
    for i,p in sorted(enumerate(polys),key=lambda x:x[1].area):
        avail=p.buffer(-.305)
        if avail.is_empty:continue
        for j in tree.query(avail,predicate='intersects'):
            if layers[i]==layers[j] or root(i)==root(j):continue
            common=avail.intersection(polys[j].buffer(-.305))
            if common.is_empty:continue
            legal=common.intersection(outline).difference(block)
            if legal.is_empty:continue
            # Choose the point furthest inside the largest legal patch.
            shapes=[g for g in getattr(legal,'geoms',[legal]) if g.geom_type=='Polygon' and g.area>.001]
            if not shapes:continue
            from shapely.ops import polylabel
            patch=max(shapes,key=lambda v:v.area)
            q=polylabel(patch,tolerance=.025)
            candidates.append((patch.area,i,j,q))
    routes=[]
    for _,i,j,q in sorted(candidates,key=lambda c:-c[0]):
        if root(i)==root(j):continue
        center=[round(q.x,5),round(q.y,5)]
        if any(Point(s[1][0][1]).distance(q)<.9 for s in routes):continue
        routes.append(['GND',[[-1,center,center,.6]]])
        join([k for k in tree.query(q,predicate='intersects')])
    a.out.write_text(json.dumps({'routed':routes,'ground_fills':len(polys),'new_stitches':len(routes)},indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('board','geometry','out'):p.add_argument(field,type=Path)
    go(p.parse_args())
