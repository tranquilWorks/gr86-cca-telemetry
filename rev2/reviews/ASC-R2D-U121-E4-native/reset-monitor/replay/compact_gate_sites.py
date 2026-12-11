"""Find low-side resistor sites with short same-face connections to the controller and MOSFET gate."""
import argparse,json,math
from pathlib import Path
import numpy as np
import shapely as sh
from grid_route import area

def search(base,pads,out):
    d=json.loads((base/'geometry.json').read_text());parts=json.loads(pads.read_text());n0,n1='5V_LO','5V_LO_GATE'
    target={n0:[53.54,30.43],n1:[50.775,31.255]}
    forbidden=[]
    for ref,f in parts.items():
        if f['layer']!=3 and not f['hole']:continue
        if ref=='R186':continue
        dx=-.55 if ref in ('Q121','Q122') else 0
        a,b,c,e=f['box'];forbidden.append(sh.box(a+dx,b,c+dx,e).buffer(.018))
    rooms=sh.STRtree(forbidden);orig={}
    for n,l,k,r,pts,u in d['metal']:
        if k=='pad' and any(v[4]==u and 'of R186 ' in v[3] for _,a,b in d['links'] for v in (a,b)):continue
        if 3 not in l:continue
        g=area(pts) if k=='pad' else sh.Point(pts[0]).buffer(r) if k=='via' else sh.LineString(pts).buffer(r)
        if g.intersects(sh.box(49,28.5,55,34)):orig[u]=(n,k,g,r)
    for n,pt,r,pth in d['holes']:
        if 48<pt[0]<55 and 28<pt[1]<34:
            u=next((k for k,v in orig.items() if v[0]==n and v[1]=='via' and v[2].centroid.distance(sh.Point(pt))<.001),'hole'+str(pt))
            if u not in orig:orig[u]=(n,'hole',sh.Point(pt).buffer(r+.1),0.)
    zone=[];names=[]
    for n,k,g,r in orig.values():
        zone.append(g.buffer(max(.15,d['net_clearance_mm'].get(n,0),r if k=='pad' else 0,d['net_clearance_mm'].get(n0,0))+.015))
    names=list(orig);tree=sh.STRtree(zone)
    x,y=np.meshgrid(np.arange(51.0,53.75,.07),np.arange(29.35,33.16,.07));points=np.stack([x.ravel(),y.ravel()],axis=-1);rows=[]
    # The KiCad 0402 nominal land is installed in the trial. B-side absolute angle conventions are read off its actual pads.
    # The unrotated pad 1 is to the left in the library and its negative x offset rotates into positive y at 90 degrees on this board.
    for ang in range(0,360,15):
        th=-np.deg2rad(ang);rot=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]])
        def polys(offset,hx,hy,pts):
            corners=np.array([[-hx,-hy],[-hx,hy],[hx,hy],[hx,-hy],[-hx,-hy]])+[offset,0]
            return sh.polygons(pts[:,None,:]+(corners@rot.T)[None,:,:])
        keep=np.ones(len(points),bool);keep[rooms.query(polys(0,.97,.51,points),predicate='intersects')[0]]=False
        pts=points[keep]
        if not len(pts):continue
        cut=[set() for q in pts];metal=[set() for q in pts]
        for net,sgn in [(n0,-1),(n1,1)]:
            off=.51*sgn
            for i,j in zip(*tree.query(polys(off,.27,.32,pts),predicate='intersects')):
                if orig[names[j]][0]!=net:metal[i].add(names[j])
            centers=pts+np.array([off,0])@rot.T;lines=sh.buffer(sh.linestrings(np.stack([centers,np.tile(target[net],(len(pts),1))],axis=1)),.102,quad_segs=4)
            for i,j in zip(*tree.query(lines,predicate='intersects')):
                if orig[names[j]][0]!=net:cut[i].add(names[j])
        for i,q in enumerate(pts):
            if any(orig[u][1] in ('hole','pad') for u in metal[i]|cut[i]):continue
            def cost(u):return (4 if orig[u][1]=='via' else 1)+(3 if orig[u][0] in ('5V_LS_SENSE','5V_SW','5V_VCC') else 0)
            ids=metal[i]|cut[i];length=sum(np.linalg.norm(q+np.array([.51*s,0])@rot.T-target[n]) for n,s in [(n0,-1),(n1,1)])
            rows.append(dict(x=round(q[0],5),y=round(q[1],5),angle=ang,length_mm=float(length),cost=sum(cost(j) for j in ids),pad_cost=sum(cost(j) for j in metal[i]),cuts=[[orig[u][0],orig[u][1],u] for u in sorted(ids)],pad_cuts=[[orig[u][0],orig[u][1],u] for u in sorted(metal[i])],layer=3))
    seen=set();cases=[]
    for item in sorted(rows,key=lambda r:(r['cost'],r['pad_cost'],r['length_mm'])):
        k=tuple((v[2] for v in item['cuts'])),item['angle']
        if k in seen:continue
        seen.add(k);cases.append(item)
        if len(cases)==50:break
    out.write_text(json.dumps(cases,indent=2)+'\n');print([(v['x'],v['y'],v['angle'],v['cost'],[c[0] for c in v['cuts']]) for v in cases[:5]])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base','pads','out'):p.add_argument(n,type=Path)
    search(**vars(p.parse_args()))
