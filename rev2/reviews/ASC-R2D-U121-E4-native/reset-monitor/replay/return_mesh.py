"""Mesh KiCad ground pours, tracks, pads and via barrels for a four-layer DC sheet solve."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely as sh
from shapely import LineString, Point, Polygon, box
from grid_route import area

SCALE = 1_000_000

def triangles(sheet, pitch):
    """Clip before triangulation so plane interiors have nodes at a reproducible spacing."""
    x0,y0,x1,y1=sheet.bounds
    batches=[]
    for x in np.arange(np.floor(x0/pitch)*pitch,x1,pitch):
        strip=sh.intersection(sheet,box(x,y0-1,x+pitch,y1+1),grid_size=1/SCALE)
        strip=sh.union_all([p for p in sh.get_parts(strip) if p.geom_type in ('Polygon','MultiPolygon')])
        if strip.is_empty:continue
        ys=np.arange(np.floor(strip.bounds[1]/pitch)*pitch,strip.bounds[3],pitch)
        tiles=sh.box(np.full(ys.shape,x-1),ys,np.full(ys.shape,x+pitch+1),ys+pitch)
        cells=sh.intersection(strip,tiles,grid_size=1/SCALE)
        parts=sh.get_parts(sh.constrained_delaunay_triangles(cells))
        if not len(parts):continue
        coords=sh.get_coordinates(parts)
        if len(coords)!=4*len(parts):raise ValueError('expected a collection of triangles')
        batches.append(np.rint(coords.reshape(-1,4,2)[:,:3]*SCALE).astype(np.int64))
    faces=np.concatenate(batches)
    vertices,indices=np.unique(faces.reshape(-1,2),axis=0,return_inverse=True)
    return vertices,indices.reshape(-1,3)

def build(a):
    data=json.loads(a.geometry.read_text())
    pads=json.loads(a.pads.read_text())
    labels={p[1]:ref+'.'+p[0] for ref,f in pads.items() for p in f['pads'] if p[2]=='GND'}
    metal=[[] for _ in range(4)]
    for l,_,polys in json.loads(a.zones.read_text()):
        for outer,holes in polys:
            if len(outer)>2:metal[l].append(sh.make_valid(Polygon(outer,holes)))
    through=defaultdict(set);sites={}
    for n,ls,kind,r,raw,uid in data['metal']:
        if n!='GND':continue
        if kind=='line':g=LineString(raw).buffer(r,quad_segs=8)
        elif kind=='via':
            center=Point(raw[0]);g=center.buffer(r,quad_segs=16)
            sites[uid]=center;through[uid].update(ls)
        else:
            g=area(raw);sites[uid]=g.representative_point();through[uid].update(ls)
        for l in ls:metal[l].append(g)
    holes=[(Point(pt),r) for n,pt,r,_ in data['holes'] if n=='GND']
    htree=sh.STRtree([p for p,_ in holes])
    rings=[{} for _ in range(4)];barrels={}
    for uid,ls in through.items():
        q=sites[uid]
        if len(ls)>1:
            p,r=holes[htree.nearest(q)]
            if p.distance(q)>.08:raise ValueError(('unmatched drill',uid))
            q=p;barrels[uid]=2*r
        else:
            # A small area at the centre of the solder land acts as the measurement contact.
            shape=next(area(raw) for n,l,k,_,raw,u in data['metal'] if u==uid and k=='pad')
            r=min(.18,.50*shape.boundary.distance(q))
            if r<.025:raise ValueError(('small contact radius',uid,r))
        disk=sh.set_precision(q.buffer(r,quad_segs=8),1/SCALE)
        for l in ls:rings[l][uid]=disk
    a.out.mkdir(exist_ok=True,parents=True);mesh={};contacts=[];offset=0
    for l in range(4):
        sheet=sh.union_all(metal[l],grid_size=1/SCALE)
        sheet=sh.difference(sheet,sh.union_all(list(rings[l].values()),grid_size=1/SCALE),grid_size=1/SCALE)
        coords,tris=triangles(sheet,a.pitch)
        pts=sh.points(coords/SCALE);tree=sh.STRtree(pts)
        expected=sheet.area;xy=coords[tris].astype(float)/SCALE
        v,w=xy[:,1]-xy[:,0],xy[:,2]-xy[:,0];area2=np.abs(v[:,0]*w[:,1]-v[:,1]*w[:,0])
        if abs(area2.sum()/2-expected)>max(.0002,expected*2e-7):raise ValueError(('mesh area',l,area2.sum()/2,expected))
        if np.any(area2<=1e-13):raise ValueError(('zero area triangle',l))
        for uid,g in rings[l].items():
            ids=tree.query(g.boundary,predicate='dwithin',distance=2e-6)
            if len(ids)<4:raise ValueError(('missing contact perimeter',l,uid,len(ids)))
            contacts.append([uid,l,(ids+offset).tolist()])
        mesh['xy'+str(l)]=coords
        mesh['tri'+str(l)]=tris.astype(np.int32)
        print('layer',l,'vertices',len(coords),'triangles',len(tris),'area mm2',round(expected,3),flush=True)
        offset+=len(coords)
    np.savez_compressed(a.out/'sheets.npz',**mesh)
    (a.out/'contacts.json').write_text(json.dumps(dict(pads=labels,contacts=contacts,barrel_diameter_mm=barrels,pitch_mm=a.pitch),separators=(',',':')))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('geometry','zones','pads','out'):p.add_argument(name,type=Path)
    p.add_argument('--pitch',type=float,default=2.0);build(p.parse_args())
