"""Place a power component against the copper islands it must actually join."""
import argparse
import ctypes
import json
import math
from pathlib import Path
import numpy as np
import shapely as sh
from shapely import Point,LineString,STRtree,box,union_all
from grid_route import area
from island_route import endpoints

def main(a):
    vr=a.via_land/2;hr=a.via_hole/2
    src=a.base;d=endpoints(json.load((src/'geometry.json').open()))
    pads=json.load((src/'pads.json').open());axes=json.load((src/'axes.json').open())
    outline=area(d['outline']).buffer(-.50)
    pitch=a.pitch; xs=np.arange(24.,86.,pitch);ys=np.arange(10.,82.,pitch)
    X,Y=np.meshgrid(xs,ys);ny,nx=X.shape;cells=nx*ny
    board=sh.intersects_xy(outline,X,Y)
    cs=d['net_clearance_mm'];geo=[]
    for n,ls,k,r,raw,u in d['metal']:
        g=area(raw) if k=='pad' else Point(raw[0]).buffer(r) if k=='via' else LineString(raw).buffer(r)
        geo.append((n,ls,k,r,raw,u,g))
    holes=[(n,Point(pt),r,pth) for n,pt,r,pth in d['holes']]
    rules=[(ls,nt,nv,area(raw)) for ls,nt,nv,raw in d['rules']]
    filled={l:union_all([area(poly) for layer,_,poly in json.load((src/'zones.json').open()) if l==layer]) for l in (0,3)}
    lib=ctypes.CDLL(str(a.lib.resolve())).field
    arr=lambda t:np.ctypeslib.ndpointer(dtype=t,flags='C_CONTIGUOUS')
    lib.argtypes=[ctypes.c_int,ctypes.c_int,arr(np.uint8),arr(np.uint8),arr(np.uint8),ctypes.c_float,arr(np.float32),arr(np.int32)]
    a.out.mkdir(exist_ok=True,parents=True)
    for ref in a.refs:
        f=pads[ref];omitted={r[1] for r in f['pads']};fields={};options=[]
        for num,uid,n,at in f['pads']:
            groups=[{q[-1] for q in e[5]} for nn,s,t in d['links'] if nn==n for e in (s,t)]
            own=next((g for g in groups if uid in g),set())
            # A free terminal can be placed on any of the other native islands.
            # A connected terminal must reach its original island again after moving.
            padids={v[1] for ff in pads.values() for v in ff['pads']}
            keep=(own if (own-omitted)&padids else set().union(*(g for g in groups if uid not in g))) if groups else {u for nn,_,_,_,_,u,_ in geo if nn==n}
            if ref in ('C122','C129') and n=='5V_VIN_BLOCKED' and groups:
                source=next(q[1] for q in pads['Q121']['pads'] if q[0]=='5')
                keep=set(next(g for g in groups if source in g))
            keep-=omitted
            width=.8 if ref in ('R128','C122','C127','C131','C148','R174','R175') else .30 if n=='5V_VIN_BLOCKED' else .22 if n=='5V_BST' else .17
            if a.cap_width is not None and ref in ('C122','C129'):
                width=a.cap_width
            obstacles=[[] for _ in range(4)];drills=[];target=[[] for _ in range(4)]
            metalpad={l:[] for l in (0,3)}
            for other,ls,k,r,raw,u,g in geo:
                if u in omitted:continue
                if other==n:
                    if u in keep:
                        inner=g.buffer(-.025)
                        for l in ls:target[l].append(inner)
                    if k in ('via','pad'):drills.append(g.buffer(vr+.04))
                    if k=='via':
                        for l in (0,3):metalpad[l].append(g.buffer(.07))
                    continue
                sep=max(.15,cs.get(n,0),cs.get(other,0),r if k=='pad' else 0)+.008
                mask=g.buffer(width/2+sep,quad_segs=6);drills.append(g.buffer(vr+sep,quad_segs=6))
                for l in ls:
                    obstacles[l].append(mask)
                    if l in (0,3):metalpad[l].append(g.buffer(sep,quad_segs=6))
            for other,pt,r,pth in holes:
                clearance=.30 if pth else .25
                drills.append(pt.buffer(r+hr+clearance+.008))
                if other!=n:
                    mask=pt.buffer(r+width/2+clearance+.008)
                    for l in range(4):obstacles[l].append(mask)
            for ls,nt,nv,g in rules:
                if nt:
                    for l in ls:obstacles[l].append(g.buffer(width/2+.008))
                if nt or nv:drills.append(g.buffer(vr+.005))
            if n=='GND':
                for l in (0,3):target[l].append(filled[l].buffer(-.22))
            blocked=[union_all(v) for v in obstacles]
            via_clear=union_all(drills)
            ok=np.ascontiguousarray([board&~sh.intersects_xy(v,X,Y) for v in blocked],dtype=np.uint8)
            vo=np.ascontiguousarray(board&~sh.intersects_xy(via_clear,X,Y),dtype=np.uint8)
            tar=np.ascontiguousarray([sh.intersects_xy(union_all(v),X,Y) for v in target],dtype=np.uint8)
            dist=np.empty((4,ny,nx),dtype=np.float32);prev=np.empty((4,ny,nx),dtype=np.int32)
            if n.startswith("unconnected-(") or n in a.defer_net:
                dist.fill(0);prev[:]=np.arange(4*cells,dtype=np.int32).reshape((4,ny,nx))
            else:
                lib(nx,ny,ok,vo,tar,2.5/pitch,dist,prev)
            fields[n]=(width,dist,prev.ravel(),blocked,{l:STRtree(v) for l,v in metalpad.items()})
        def branch(net,l,pt,index):
            w,dist,prev,blocked,tree=fields[net]
            nodes=[]
            while True:
                j=index;nodes.append((j//cells,[round(xs[j%nx],6),round(ys[j//nx%ny],6)]))
                index=int(prev[j])
                if index==j:break
                if index<0:raise ValueError('unreachable placement')
            nodes.insert(0,(l,pt));out=[];i=0
            while i+1<len(nodes):
                ll,start=nodes[i];j=i+1
                if nodes[j][0]!=ll:out.append([-1,start,start,a.via_land]);i=j;continue
                while j+1<len(nodes) and nodes[j+1][0]==ll:j+=1
                while j>i+1 and blocked[ll].intersects(LineString([start,nodes[j][1]])):j-=1
                end=nodes[j][1]
                if start!=end:
                    if blocked[ll].intersects(LineString([start,end])):return None
                    out.append([ll,start,end,w])
                i=j
            return out
        for layer,angle,court,pp in axes[ref]:
            parts=[box(*ff['box']).buffer(.06,join_style='mitre') for other,ff in pads.items() if other!=ref and (ff['layer']==layer or ff['hole'])]
            parts.extend(g for ls,nt,nv,g in rules if nt and layer in ls)
            stride=a.site_stride;x=X[::stride,::stride].ravel();y=Y[::stride,::stride].ravel()
            courts=sh.box(x+court[0],y+court[1],x+court[2],y+court[3])
            ok=sh.contains(outline,courts);ok[STRtree(parts).query(courts,predicate='intersects')[0]]=False
            x,y=x[ok],y[ok];cost=np.zeros(len(x));data=[]
            for num,n,offset,size in pp:
                xp=x+offset[0];yp=y+offset[1];w,dist,prev,blocked,ptree=fields[n]
                ix=np.rint((xp-xs[0])/pitch).astype(int);iy=np.rint((yp-ys[0])/pitch).astype(int)
                inside=(ix>=0)&(ix<nx)&(iy>=0)&(iy<ny);ix=np.clip(ix,0,nx-1);iy=np.clip(iy,0,ny-1)
                padboxes=sh.box(xp-size[0]/2,yp-size[1]/2,xp+size[0]/2,yp+size[1]/2)
                inside[ptree[layer].query(padboxes,predicate='intersects')[0]]=False
                if a.diagnostics:
                    near_ref={'C122':'Q121','C129':'Q121','C127':'R142','U130':'U121','U128':'U126'}.get(ref,'U121')
                    near_xy=pads[near_ref]['xy'];sep=np.hypot(x-near_xy[0],y-near_xy[1]);valid=inside & np.isfinite(dist[layer,iy,ix])
                    print(ref,layer,angle,num,n,'clear',int(inside.sum()),'reachable',int(valid.sum()),'closest mm',round(float(sep[valid].min()),1) if valid.any() else None,flush=True)
                cost+=np.where(inside,dist[layer,iy,ix]*pitch,np.inf)
                data.append((n,layer*cells+iy*nx+ix,xp,yp,padboxes))
            if a.near:
                anchor,radius=a.near;limit=float(radius)
                dist_anchor=np.hypot(x-pads[anchor]['xy'][0],y-pads[anchor]['xy'][1])
                cost+=.4*dist_anchor;cost[dist_anchor>limit]=np.inf
            if ref in ('R121','C124','R124','C137','R135','R184'):
                sep=np.hypot(x-pads['U121']['xy'][0],y-pads['U121']['xy'][1])
                cost+=.35*sep;cost[sep>(a.control_radius_mm if ref in ('R121','C124') else 25)]=np.inf
            if ref in ('C122','C127'):
                center=pads['Q121' if ref=='C122' else 'R142']['xy']
                spacing=np.hypot(x-center[0],y-center[1]);cost+=.70*spacing
                cost[spacing>19]=np.inf
            if ref=='U126':
                sense=np.hypot(x-pads['R142']['xy'][0],y-pads['R142']['xy'][1]);cost[sense>15]=np.inf;cost+=.6*sense
            if ref=='C129':
                sep=np.hypot(x-pads['Q121']['xy'][0],y-pads['Q121']['xy'][1]);cost[sep>a.input_cap_radius_mm]=np.inf;cost+=.40*sep
            cost+=.04*np.hypot(x-f['xy'][0],y-f['xy'][1])
            if a.vacate:
                moved=np.hypot(x-f['xy'][0],y-f['xy'][1]);cost[moved<a.vacate]=np.inf
                if ref=='C140':
                    # Favor the actual monitored input when relocating its low-pass capacitor.
                    target_xy=pads['U125']['xy'];dmon=np.hypot(x-target_xy[0],y-target_xy[1])
                    cost[dmon>10]=np.inf;cost+=.45*dmon
                if ref=='C147':cost[moved>8]=np.inf
            if a.diagnostics:print(ref,layer,angle,'legal courts',len(x),'reachable',int(np.isfinite(cost).sum()),'min cost',float(cost.min()) if len(cost) else None,flush=True)
            for j in np.argsort(cost)[:a.site_limit]:
                if not np.isfinite(cost[j]):break
                if any(o['layer']==layer and math.dist(o['xy'],(x[j],y[j]))<.9 and o['score']<=cost[j] for o in options):continue
                if a.sites_only:
                    options.append(dict(ref=ref,xy=[round(x[j],6),round(y[j],6)],angle=angle,layer=layer,routed=[],score=round(float(cost[j]),5)))
                    continue
                routes=[];shapes=[];valid=True
                for k,(net,idx,xp,yp,padboxes) in enumerate(data):
                    path=[] if net.startswith("unconnected-(") or net in a.defer_net else branch(net,layer,[round(xp[j],6),round(yp[j],6)],int(idx[j]))
                    if path is None:valid=False;break
                    neighbors=[(v[0],v[4][j]) for v in data if v[0]!=net]
                    for ll,p,q,w in path:
                        sh1=Point(p).buffer(vr) if ll==-1 else LineString([p,q]).buffer(w/2)
                        if ll==-1 and any(sh1.distance(o[4][j])<.055 for o in data):valid=False;break
                        if ll in (-1,layer) and any(sh1.distance(other)<max(.15,cs.get(net,0),cs.get(othernet,0))+.004 for othernet,other in neighbors):valid=False;break
                        if any(key!=net and (L==ll or L==-1 or ll==-1) and sh1.distance(s)<max(.15,cs.get(net,0),cs.get(key,0))+.004 for key,L,s in shapes):valid=False;break
                        shapes.append((net,ll,sh1))
                    if not valid:break
                    if path:routes.append([net,path])
                if valid:options.append(dict(ref=ref,xy=[round(x[j],6),round(y[j],6)],angle=angle,layer=layer,routed=routes,score=round(float(cost[j]),5)))
        chosen=[]
        for o in sorted(options,key=lambda x:x['score']):
            if any(o['layer']==v['layer'] and math.dist(o['xy'],v['xy'])<1.15 for v in chosen):continue
            chosen.append(o)
            if len(chosen)==a.count:break
        (a.out/(ref+'.json')).write_text(json.dumps(chosen,indent=2)+'\n');print(ref,len(chosen),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base','lib','out'):p.add_argument(n,type=Path)
    p.add_argument('refs',nargs='+');p.add_argument('--pitch',type=float,default=.14);p.add_argument('--count',type=int,default=5);p.add_argument('--vacate',type=float,default=0)
    p.add_argument('--diagnostics',action='store_true');p.add_argument('--near',nargs=2,metavar=('REFERENCE','RADIUS_MM'));p.add_argument('--site-limit',type=int,default=240);p.add_argument('--site-stride',type=int,default=3)
    p.add_argument('--sites-only',action='store_true',help='Export candidate placements for a fresh native refill and pad-aware routing')
    p.add_argument('--defer-net',action='append',default=[],help='Retain native clearances for this terminal and route it after the placement is checked')
    p.add_argument('--cap-width',type=float,help='Trial route width for the input bypass capacitor, including its ground connection')
    p.add_argument('--input-cap-radius-mm',type=float,default=11.5,help='Maximum C129 centre distance from the input MOSFET')
    p.add_argument('--control-radius-mm',type=float,default=12.,help='Maximum distance from controller center to the timing resistor or bootstrap capacitor center');p.add_argument('--via-land',type=float,default=.6);p.add_argument('--via-hole',type=float,default=.3)
    main(p.parse_args())
