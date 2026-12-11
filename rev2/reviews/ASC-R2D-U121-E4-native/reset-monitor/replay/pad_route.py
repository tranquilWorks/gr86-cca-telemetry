"""Search the continuous pad and copper surfaces for legal four-layer connections."""
import argparse
import ctypes
import json
import math
from pathlib import Path
import numpy as np
from shapely import LineString, Point, box, intersects_xy, union_all
from grid_route import area
from island_route import endpoints

def solve(d,link,pitch,width,margin,library,terminal_faces=None,via_land=.60,via_hole=.30):
    if via_hole<=0 or via_land<via_hole+.20:raise ValueError('invalid via annulus')
    vr=via_land/2;hr=via_hole/2
    net,a,b=link
    rect=box(min(a[0],b[0])-margin,min(a[1],b[1])-margin,max(a[0],b[0])+margin,max(a[1],b[1])+margin)
    x,y,X,Y=rect.bounds;xs=np.arange(x,X+pitch,pitch);ys=np.arange(y,Y+pitch,pitch)
    xx,yy=np.meshgrid(xs,ys);nx=len(xs);ny=len(ys)
    material=[[] for _ in range(4)];drill=[];surfaces=[[[] for _ in range(4)] for end in (a,b)]
    ids=[{v[4] for v in end[5]} for end in (a,b)];clear=d['net_clearance_mm']
    for n,ls,k,r,raw,uid in d['metal']:
        sh=area(raw) if k=='pad' else Point(raw[0]).buffer(r) if k=='via' else LineString(raw).buffer(r)
        if not sh.intersects(rect.buffer(1)):continue
        if n==net:
            if k=='pad' and uid not in d.get('allow_capped_vias_on',()):drill.append(sh.buffer(vr+.045))
            if k=='via':drill.append(sh.buffer(vr+.005))
            for i,group in enumerate(ids):
                if uid in group:
                    if net=='5V_SW' and (k=='line' and r<.22 or k=='pad' and uid in ('c6ee7ee3-b6c5-40d2-9c2c-16011e6038e2','42c4396b-b415-4534-973e-29439a203601')):continue
                    for layer in ls:surfaces[i][layer].append(sh.buffer(-min(.06,r*.3 if k!='pad' else .06)))
        else:
            sep=max(.15,clear.get(n,0),clear.get(net,0),r if k=='pad' else 0)+.004
            dr=sh.buffer(vr+sep)
            for layer in ls:material[layer].append(sh.buffer(width/2+sep))
            drill.append(dr)
    if terminal_faces is not None:
        for i,faces in enumerate(terminal_faces):
            for layer,surface in faces:
                clipped=surface.intersection(rect).buffer(-.02)
                if not clipped.is_empty:surfaces[i][layer].append(clipped)
    for n,pt,r,pth in d['holes']:
        sh=Point(pt)
        if not rect.buffer(1).covers(sh):continue
        drill.append(sh.buffer(r+hr+(.30 if pth else .25)+.008))
        if n!=net:
            for v in material:v.append(sh.buffer(r+width/2+(.30 if pth else .25)+.004))
    for ls,nt,nv,polys in d['rules']:
        sh=area(polys)
        if nt:
            for layer in ls:material[layer].append(sh.buffer(width/2+.004))
        if nt or nv:drill.append(sh.buffer(vr+.005))
    board=area(d['outline']).buffer(-.55-width/2)
    allowed=intersects_xy(board,xx,yy)
    zones=[union_all(v) for v in material]
    ok=np.ascontiguousarray([allowed&~intersects_xy(z,xx,yy) for z in zones],dtype=np.uint8)
    vo=np.ascontiguousarray(allowed&~intersects_xy(union_all(drill),xx,yy),dtype=np.uint8)
    terms=[]
    for s in surfaces:
        masks=np.array([intersects_xy(union_all(sh),xx,yy) for sh in s])
        terms.append(np.flatnonzero(masks&ok).astype(np.int32))
    st,go=terms
    if not len(st) or not len(go):return []
    lib=ctypes.CDLL(str(library.resolve())).connect_islands
    arr=np.ctypeslib.ndpointer(dtype=np.uint8,flags='C_CONTIGUOUS')
    index=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
    lib.argtypes=[ctypes.c_int,ctypes.c_int,arr,arr,index,ctypes.c_int,index,ctypes.c_int,ctypes.c_float,index]
    ret=np.empty(4*nx*ny,dtype=np.int32)
    count=lib(nx,ny,ok,vo,st,len(st),go,len(go),2.3/pitch,ret)
    if count<=0:return []
    nodes=[(int(i)//(nx*ny),[round(xs[int(i)%nx],6),round(ys[(int(i)//nx)%ny],6)]) for i in ret[:count]]
    i=0;out=[]
    while i<len(nodes)-1:
        l,p=nodes[i];j=i+1
        if nodes[j][0]!=l:
            out.append([-1,p,p,via_land]);i+=1;continue
        while j+1<len(nodes) and nodes[j+1][0]==l:j+=1
        while j>i+1 and zones[l].intersects(LineString([p,nodes[j][1]])):j-=1
        if zones[l].intersects(LineString([p,nodes[j][1]])):return []
        out.append([l,p,nodes[j][1],width]);i=j
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('geometry',type=Path);p.add_argument('library',type=Path);p.add_argument('dest',type=Path)
    p.add_argument('--nets',nargs='+');p.add_argument('--width',type=float,default=.16)
    p.add_argument('--pitch',type=float,default=.06);p.add_argument('--margin',type=float,default=6)
    a=p.parse_args();d=endpoints(json.load(a.geometry.open()));a.dest.mkdir(parents=True,exist_ok=True)
    for i,link in enumerate(d['links']):
        if a.nets and link[0] not in a.nets:continue
        if link[1][5] is link[2][5]:continue
        path=solve(d,link,a.pitch,a.width,a.margin,a.library)
        if path:
            (a.dest/f'{i:02}.json').write_text(json.dumps(dict(cuts=[],routed=[[link[0],path]]),separators=(',',':')))
        print(i,link[0],len(path),flush=True)
