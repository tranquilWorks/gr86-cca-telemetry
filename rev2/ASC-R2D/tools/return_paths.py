"""DC sheet model of the routed local sensor returns, using filled copper from the factory films."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import numpy as np
import pcbnew as pcb
from shapely import contains_xy, prepare, union_all
from shapely.geometry import box, LineString, Point, GeometryCollection
from check_copper_connectivity import film_islands
from drill_artwork import read_excellon

ROOT=Path(__file__).resolve().parents[1]
RHO=.00001724*(1+.00393*80)  # ohm mm, 100 C
LAYERS=("gtl","g1","g2","gbl")
MIN_THICK=(.060,.030,.030,.060)

def run(films, pitch):
    board=pcb.LoadBoard(str(ROOT/'cad/GR86_Rev1.kicad_pcb'))
    # Truncate the board locally. Copper outside this rectangle provides parallel paths.
    bounds=(21.,-84.,72.,-62.)
    window=box(*bounds)
    xx=np.arange(bounds[0],bounds[2],pitch); yy=np.arange(bounds[1],bounds[3],pitch)
    x,y=np.meshgrid(xx,yy);ny,nx=x.shape
    films_used=[];cut=[];plated=[]
    for kind in ('PTH','NPTH'):
        path,=films.glob('*-'+kind+'.drl');films_used.append(path)
        for h in read_excellon(path,kind,4):
            shape=(Point(h.start) if h.start==h.end else LineString([h.start,h.end])).buffer(h.diameter/2,quad_segs=24)
            if not shape.intersects(window):continue
            cut.append(shape)
            if kind=='PTH':plated.append((h,shape))
    cutouts=union_all(cut);nodes=[];edges=[];conduct=[];total=0
    for idx,suffix in enumerate(LAYERS):
        path,=films.glob('*.'+suffix);films_used.append(path)
        # Preserve Gerber polarity, bore cutouts and a 10% allowance on 0.15 mm traces.
        # Erode the drawing on both edges by 7.5 um as a separate etch sensitivity.
        local=union_all([s.intersection(window) for s in film_islands(path,cutouts) if s.intersects(window)]).buffer(-.0075)
        prepare(local);active=contains_xy(local,x,y);ids=np.full(x.shape,-1,dtype=int)
        ids[active]=np.arange(total,total+np.count_nonzero(active));total+=np.count_nonzero(active);nodes.append(ids)
        for dx,dy in ((1,0),(0,1)):
            l=ids[:ny-dy,:nx-dx];r=ids[dy:,dx:];both=(l>=0)&(r>=0)
            # Require intermediate points too, so a narrow routed clearance cannot short this mesh.
            both &= contains_xy(local,x[:ny-dy,:nx-dx]+pitch*dx/2,y[:ny-dy,:nx-dx]+pitch*dy/2)
            edges.append(np.column_stack((l[both],r[both])))
            conduct.append(np.full(np.count_nonzero(both),MIN_THICK[idx]/RHO))
    def grid(layer,px,py,rad,select=None):
        i0=max(0,int((px-rad-xx[0])/pitch));i1=min(nx,int((px+rad-xx[0])/pitch)+2)
        j0=max(0,int((py-rad-yy[0])/pitch));j1=min(ny,int((py+rad-yy[0])/pitch)+2)
        region=np.s_[j0:j1,i0:i1];ids=nodes[layer][region]
        dist=np.hypot(x[region]-px,y[region]-py);mask=(dist<=rad)&(ids>=0)
        if select is not None:mask &= select(dist)
        return ids[mask]
    # Restrict interlayer bridges to native GND plated features. Other nets cannot carry return.
    targets=[]
    for t in board.GetTracks():
        if isinstance(t,pcb.PCB_VIA) and t.GetNetname()=='GND':
            a=t.GetPosition();targets.append((pcb.ToMM(a.x),-pcb.ToMM(a.y),pcb.ToMM(t.GetDrillValue())/2))
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute()==pcb.PAD_ATTRIB_PTH and p.GetNetname()=='GND':
                a=p.GetPosition();targets.append((pcb.ToMM(a.x),-pcb.ToMM(a.y),pcb.ToMM(p.GetDrillSize().x)/2))
    for px,py,radius in targets:
        if not window.contains(Point(px,py)):continue
        # Use the true hole annulus. Its distinct-net clearance exceeds the mesh reach.
        group=[grid(i,px,py,radius+pitch*.80,lambda d:d>=radius) for i in range(4)]
        for i in range(3):
            a,b=group[i],group[i+1]
            if not len(a) or not len(b):continue
            wire_g=(math.pi*2*radius*.020)/(RHO*(1.67/3))
            edges.append(np.array([(n,m) for n in a for m in b],dtype=int))
            conduct.append(np.full(len(a)*len(b),wire_g/(len(a)*len(b))))
    ends=np.vstack(edges);g=np.concatenate(conduct)
    def terminal(ref,pin,ring):
        p=next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber()==pin)
        pt=p.GetPosition();px=pcb.ToMM(pt.x);py=-pcb.ToMM(pt.y)
        if ring:
            radius=pcb.ToMM(p.GetDrillSize().x)/2
            return grid(0,px,py,radius+.20,lambda d:d>=radius)
        # Subset wholly within the top-side output capacitor's return pad.
        return grid(0,px,py,.40)
    ground=terminal('C1404','2',False)
    if len(ground)==0:raise ValueError("No sampled output capacitor ground pad")
    from collections import deque
    # The graph includes isolated foreign copper; solve only the component connected to C1404.2.
    near=[[] for _ in range(total)]
    for a,b in ends:near[a].append(b);near[b].append(a)
    active=np.zeros(total,dtype=bool);todo=deque(ground);active[ground]=True
    while todo:
        for n in near[todo.popleft()]:
            if not active[n]:active[n]=True;todo.append(n)
    ids=np.full(total,-1,dtype=int);ids[active]=np.arange(np.count_nonzero(active))
    keep=active[ends[:,0]];pairs=ids[ends[keep]];u,v=pairs.T;g=g[keep];size=int(active.sum())
    # Jacobi-preconditioned conjugate gradient with an equipotential current sink.
    diag=np.bincount(u,g,size)+np.bincount(v,g,size); fixed=ids[ground]
    def apply(z):
        q=(z[u]-z[v])*g
        out=np.bincount(u,q,size)-np.bincount(v,q,size);out[fixed]=z[fixed];return out
    results={}
    for ref in ('J701','J702','J703','J704'):
        port=terminal(ref,'2',True)
        if not len(port) or not np.all(active[port]):raise ValueError(f"{ref}.2 is disconnected at mesh pitch {pitch}")
        inject=ids[port];rhs=np.zeros(size);rhs[inject]=1/len(inject)
        z=np.zeros(size);r=rhs.copy();h=r/diag;d=h.copy();rq=np.dot(r,h)
        for iteration in range(7000):
            ad=apply(d);step=rq/np.dot(d,ad);z+=step*d;r-=step*ad;r[fixed]=0
            norm=np.linalg.norm(r)
            if norm<1e-8:break
            h=r/diag;new=np.dot(r,h);d=h+(new/rq)*d;rq=new
        else:raise ValueError("Return solve did not converge")
        results[ref]=dict(ohm_at_100C=float(np.mean(z[inject])),residual_A=float(norm),iterations=iteration+1)
    return dict(pitch_mm=pitch,window_mm=bounds,reference='C1404.2, output capacitor return',
                finish_min_um=[60,30,30,60],plating_um=20,board_depth_mm=1.67,ports=results,
                film_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in films_used},
                scope="Sampled local sheet conductance with native GND barrels only. Conductive paths outside the crop, contact/solder resistance, harness return, self-heating and nonuniform etch require measurement. Mesh resolution is a sensitivity, not a supplier guarantee.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("films",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--pitch",type=float,default=.15);a=p.parse_args();a.out.write_text(json.dumps(run(a.films,a.pitch),indent=2)+"\n")
