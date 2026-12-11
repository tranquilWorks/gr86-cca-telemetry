"""Extract lumped mutual capacitances from the routed conductors and filled copper on a finite-volume mesh."""
import argparse
import csv
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

AGGRESSORS = ['5V_SW','5V_HO','5V_BST','5V_LO','5V_LO_GATE','5V_SYNC','5V_SYNC_OUT','CAN2_SCK','CAN2_MOSI']
EPS0_PF_MM = .0088541878128

def run_solver(out, solver, grid, h, planes, eps, tol, steps):
    nz,ny,nx=grid.shape
    path=out/'mesh.txt'
    path.write_text(f'{nx} {ny} {nz} {h} {tol} {steps}\n'+' '.join(map(str,planes))+'\n'+' '.join(map(str,eps))+'\n')
    grid.tofile(out/'labels.bin')
    job=subprocess.run([str(solver.resolve()),str(path),str(out/'labels.bin')],capture_output=True,text=True)
    (out/'field.log').write_text(job.stdout+job.stderr)
    if job.returncode: raise ValueError(f'Field solve failed: {out}')
    rows=job.stdout.splitlines()
    return int(rows[0].split()[0]),float(rows[0].split()[1]),{int(k):float(v) for k,v in (s.split() for s in rows[1:])}

def plate_test(out,solver):
    # All nodes have the exact analytic potential. One-cell thick dielectric
    # tests face-flux units and sign independently of iteration count.
    out.mkdir(exist_ok=True,parents=True)
    h=.125
    a=np.zeros((4,53,61),np.uint8);a[1,:,:]=1;a[2,:,:]=2
    _,_,q=run_solver(out,solver,a,h,[0,.5,1,1.5],[4,4,4],1e-6,8)
    expected=EPS0_PF_MM*4*59*51*h*h/.5
    if abs(-q[2]/expected-1)>1e-7:raise AssertionError((q,expected))
    # Guard the central patch from lateral fringing with a coplanar ground.
    # Eight free dielectric planes exercise the iterative field solution.
    gap=.5; nz=11
    a=np.zeros((nz,53,61),np.uint8);a[1,:,:]=1;a[-1,:,:]=254
    a[-2,:,:]=254;a[-2,18:35,20:41]=2
    z=[(k-1)*gap/(nz-3) for k in range(nz)]
    other=out/'guarded';other.mkdir(exist_ok=True)
    _,_,q=run_solver(other,solver,a,h,z,[4]*(nz-1),5e-7,1200)
    analytic=EPS0_PF_MM*4*17*21*h*h/gap
    if abs(-q[2]/analytic-1)>.0005:raise AssertionError((q,analytic))
    (out/'validation.json').write_text(json.dumps(dict(face_pF=expected,guarded_exact_pF=analytic,guarded_computed_pF=-q[2]),indent=2)+'\n')
    return expected

def extract(data_dir, pcb, out, solver, victim, h, shield, halo, air):
    out.mkdir(exist_ok=True,parents=True)
    geom=data_dir/'geometry.json'; zones=data_dir/'zones.json'
    metal=json.loads(geom.read_bytes())['metal']
    fills=json.loads(zones.read_bytes())
    others=AGGRESSORS
    names={victim:1,**{s:i+2 for i,s in enumerate(others)}}
    x0,y0,x1,y1=1e6,1e6,-1e6,-1e6
    for net,_,kind,r,raw,_ in metal:
        if net!=victim:continue
        points=raw if kind!='pad' else [p for exterior,holes in raw for p in exterior]
        for x,y in points:x0,y0,x1,y1=min(x0,x-r),min(y0,y-r),max(x1,x+r),max(y1,y+r)
    x0-=halo;y0-=halo;x1+=halo;y1+=halo
    nx,ny=math.ceil((x1-x0)/h)+1, math.ceil((y1-y0)/h)+1
    # Copper centrelines from 70/35/35/70 um Cu and .203/1.020/.203 mm dielectrics.
    surfaces=[0,.2555,1.3105,1.566]
    z=[-air,-air/2,-air/4,-.15,0,.085,.170,.2555,.4305,.6055,.783,.9605,1.1355,1.3105,1.396,1.481,1.566,1.716,1.566+air/4,1.566+air/2,1.566+air]
    eps=[1 if (a+b)/2<0 or (a+b)/2>surfaces[-1] else 4.6 if surfaces[1]<(a+b)/2<surfaces[2] else 4.4 for a,b in zip(z,z[1:])]
    imgs=[Image.new('L',(nx,ny)) for _ in z]
    drawers=[ImageDraw.Draw(im) for im in imgs]
    def pixels(points):return [(round((x-x0)/h),round((y-y0)/h)) for x,y in points]
    def polygons(draw,shapes,value):
        for exterior,holes in shapes:
            draw.polygon(pixels(exterior),fill=value)
            for hole in holes:draw.polygon(pixels(hole),fill=0)
    filled_nets={}
    board=pcb.read_text()
    for block in board.split('\n\t(zone\n')[1:]:
        data=block.split('\n\t)',1)[0]; name=re.search(r'\(name "([^"]+)"\)',data);net=re.search(r'\(net_name "([^"]*)"\)',data)
        if name and net:filled_nets[name[1]]=net[1]
    for l,n,shapes in fills:
        if n not in filled_nets: raise ValueError(n)
        polygons(drawers[z.index(surfaces[l])],shapes,254)
    def raster(record):
        n,layers,kind,r,raw,uid=record
        if shield=='ground' and n not in names and n!='GND':return
        tag=names.get(n,254)
        levels=[z.index(surfaces[l]) for l in layers]
        if kind=='via':levels=range(min(levels),max(levels)+1)
        if kind=='pad':
            for l in levels:polygons(drawers[l],raw,tag)
            return
        centers=pixels(raw)
        for l in levels:
            dr=drawers[l]
            if kind=='line':dr.line(centers,fill=tag,width=max(1,round(2*r/h)))
            for x,y in centers:
                ri=r/h
                box=(math.ceil(x-ri),math.ceil(y-ri),math.floor(x+ri),math.floor(y+ri))
                if box[0]<=box[2] and box[1]<=box[3]:dr.ellipse(box,fill=tag)
    # Signal masks take priority at grid ties. Halve h to measure discretization sensitivity.
    for record in sorted(metal,key=lambda v:v[0] in names):raster(record)
    grid=np.stack([np.asarray(im) for im in imgs])
    count,res,q=run_solver(out,solver,grid,h,z,eps,2e-6,1200)
    rows=[dict(victim=victim,source=s,mutual_pF=-q.get(names[s],0.),mesh_mm=h,shield=shield,halo_mm=halo,air_mm=air) for s in others]
    with (out/'mutual.csv').open('w') as f:
        w=csv.DictWriter(f,rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
    summary=dict(geometry_sha256=hashlib.sha256(geom.read_bytes()).hexdigest(),pcb_sha256=hashlib.sha256(pcb.read_bytes()).hexdigest(),zones_sha256=hashlib.sha256(zones.read_bytes()).hexdigest(),extraction='electrostatic fixed conductors',mesh_mm=h,shape_zyx=grid.shape,source_total_pF=q[1],ground_pF=-q.get(254,0.),steps=count,maximum_last_update_V=res,xy_lower_mm=[x0,y0])
    (out/'result.json').write_text(json.dumps(summary,indent=2)+'\n')
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('geometry','pcb','out','solver'):p.add_argument(k,type=Path)
    p.add_argument('victim',choices=('5V_COMP_MON','5V_IAMP'));p.add_argument('step',type=float)
    p.add_argument('--shield',choices=('all','ground'),default='all')
    p.add_argument('--halo',type=float,default=3.);p.add_argument('--air',type=float,default=2.4)
    a=p.parse_args();plate_test(a.out/'parallel-plate',a.solver)
    extract(a.geometry,a.pcb,a.out,a.solver,a.victim,a.step,a.shield,a.halo,a.air)
