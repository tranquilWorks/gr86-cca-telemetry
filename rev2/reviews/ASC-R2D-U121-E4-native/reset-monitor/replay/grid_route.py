"""Route outstanding native connections against copper, holes, mask openings and keepouts."""
import argparse,ctypes,json,math,time
from pathlib import Path
import numpy as np
import shapely
from shapely import Polygon,Point,LineString,box,union_all,intersects_xy,contains_xy,STRtree

PITCH=.10
def area(polys):return union_all([Polygon(outer,holes) for outer,holes in polys])
def masks(layers):return sum(1<<k for k in layers)
def main(o,data=None):
    d=data if data is not None else json.loads(o.geometry.read_text());board=area(d['outline']);by=[[] for _ in range(4)];allitems=[];added=[]
    def register(n,layers,kind,geo,edge=0):
        index=len(allitems);allitems.append((n,kind,geo,edge,layers))
        for l in layers:by[l].append(index)
    for n,layers,kind,rad,raw,uid in d['metal']:
        if kind=='pad':g=area(raw)
        elif kind=='line':g=LineString(raw).buffer(rad,quad_segs=5)
        else:g=Point(raw[0]).buffer(rad,quad_segs=8)
        register(n,layers,kind,g,rad if kind=='pad' else 0)
    for n,at,r,pth in d['holes']:register(n,range(4),'hole',Point(at).buffer(r,quad_segs=8),.30 if pth else .25)
    for layers,no_tracks,no_vias,polys in d['rules']:
        if no_tracks or no_vias:register('',layers,'keepout' if no_tracks else 'via_keepout',area(polys))
    tree=STRtree([v[2] for v in allitems]);classes=d['classes'];route=ctypes.CDLL(str(o.kernel.resolve())).route
    arr=np.ctypeslib.ndpointer(dtype=np.uint8,flags='C_CONTIGUOUS');resptr=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
    route.argtypes=[ctypes.c_int,ctypes.c_int,arr,arr,*([ctypes.c_int]*6),ctypes.c_float,resptr,ctypes.c_int];route.restype=ctypes.c_int
    multi=getattr(o,'multi',False)
    if multi:
        kernel=ctypes.CDLL(str(o.multi.resolve())).connect_islands
        kernel.argtypes=[ctypes.c_int,ctypes.c_int,arr,arr,resptr,ctypes.c_int,resptr,ctypes.c_int,ctypes.c_float,resptr]
        kernel.restype=ctypes.c_int
    soft=d.get('displaceable',[])
    if soft:
        weighted=ctypes.CDLL(str(o.multi.resolve())).connect_with_obstructions
        weighted.argtypes=kernel.argtypes+[arr,arr];weighted.restype=ctypes.c_int
    ranks={'5V_HO':0,'5V_LO':0,'5V_BST':0,'5V_ILIM':0,'5V_LS_SENSE':1,'5V_SW':1,'5V_VCC':1,'5V_VIN_BLOCKED':1,'5V_COIL_RETURN':2,'5V_I_KPLUS':3,'5V_I_KMINUS':3,'5V_FB':3}
    def priority(item):n,a,b=item;return ranks.get(n,4),math.dist(a[:2],b[:2])
    def sep(n):
        default=.6 if classes.get(n)=='HV100' else .25 if classes.get(n)=='PROTECTED' or n=='5V_HO' else .15
        return max(default,d.get('net_clearance_mm',{}).get(n,0))
    def raster(n,a,b,width,border):
        p=o.pitch; x0=round((min(a[0],b[0])-border)/p)*p;y0=round((min(a[1],b[1])-border)/p)*p
        xs=np.arange(x0,max(a[0],b[0])+border+p,p);ys=np.arange(y0,max(a[1],b[1])+border+p,p);nx,ny=len(xs),len(ys)
        sx,sy=round((a[0]-x0)/p),round((a[1]-y0)/p);ex,ey=round((b[0]-x0)/p),round((b[1]-y0)/p)
        bbox=box(xs.min()-2,ys.min()-2,xs.max()+2,ys.max()+2)
        here=[allitems[i] for i in tree.query(bbox)]+[it for it in added if it[2].intersects(bbox)]
        windows=[[] for _ in range(4)];via=[];padwidth=width/2;outside=getattr(o,'guard',.025)
        for other,kind,geom,rule,ls in here:
            if kind=='via_keepout':via.append(geom.buffer(.31));continue
            if kind=='keepout':
                z=geom.buffer(padwidth+outside);via.append(geom.buffer(.31))
            elif kind=='hole':
                if n==other:continue
                z=geom.buffer(rule+padwidth+outside);via.append(geom.buffer(rule+.31))
            elif n==other:
                if kind=='pad':via.append(geom.buffer(.34))
                if kind=='via':via.append(geom.buffer(.32))
                continue
            else:
                c=max(sep(n),sep(other),rule)+outside;z=geom.buffer(c+padwidth,quad_segs=4)
                via.append(geom.buffer(max(c+.31,.36 if kind=='pad' else 0),quad_segs=4))
            for l in ls:windows[l].append(z)
        X,Y=np.meshgrid(xs,ys);allowed=contains_xy(board.buffer(-.5-padwidth),X,Y)
        ok=np.array([allowed&~intersects_xy(union_all(v),X,Y) for v in windows],dtype=np.uint8)
        # Through-via clearance uses the 0.60 mm land on each intervening layer.
        # The path search checks trace-width clearance on the two routing layers.
        via_ok=(allowed & ~intersects_xy(union_all(via),X,Y)).astype(np.uint8)
        # Boundary cells near dense IC pads can be blocked by rounding. Try up to four neighbours
        # that can be joined to the exact native pad/track anchor with the selected trace width.
        zones=[union_all(w) for w in windows]
        moving=[[] for _ in range(4)]
        if soft:
            track_cost=np.zeros_like(ok)
            drill_cost=np.zeros_like(via_ok)
            for other,layers,shape in soft:
                if not bbox.intersects(shape):continue
                gap=max(sep(other),sep(n))+.027
                for layer in layers:moving[layer].append(shape.buffer(gap+padwidth))
                drill=intersects_xy(shape.buffer(gap+.31),X,Y)
                drill_cost[drill]=np.minimum(drill_cost[drill].astype(np.uint16)+80,240)
            for layer,objects in enumerate(moving):
                for obj in objects:
                    mask=intersects_xy(obj,X,Y)
                    track_cost[layer,mask]=np.minimum(track_cost[layer,mask].astype(np.uint16)+22,240)
            soft_zones=[union_all(objects) for objects in moving]
        def anchors(end,ix,iy):
            variants=[]
            for i,j in [(ix,iy),(ix-1,iy),(ix+1,iy),(ix,iy-1),(ix,iy+1),(ix-1,iy-1),(ix+1,iy+1),(ix+1,iy-1),(ix-1,iy+1)]:
                ls=[l for l in end[2] if ok[l,j,i] and not LineString([end[:2],(xs[i],ys[j])]).intersects(zones[l])]
                if ls:variants.append((math.hypot(end[0]-xs[i],end[1]-ys[j]),i,j,masks(ls)))
            return min(variants) if variants else None
        ret=np.empty(nx*ny*4,dtype=np.int32)
        cost=14 if ranks.get(n,4)>1 else 45
        if multi:
            def reachable(end):
                lookup={}
                for pt in [end,*end[5]]:
                    x,y=pt[:2];ix,iy=round((x-x0)/p),round((y-y0)/p)
                    if not(1<=ix<nx-1 and 1<=iy<ny-1):continue
                    for l in pt[2]:
                        for di,dj in ((0,0),(-1,0),(1,0),(0,-1),(0,1)):
                            xx,yy=ix+di,iy+dj;cell=xx+nx*(yy+ny*l)
                            if cell in lookup or not ok[l,yy,xx]:continue
                            if LineString([(x,y),(xs[xx],ys[yy])]).intersects(zones[l]):continue
                            lookup[cell]=pt
                return lookup
            st,go=reachable(a),reachable(b)
            if not(st and go):return None
            ss=np.array(list(st),dtype=np.int32);gg=np.array(list(go),dtype=np.int32)
            inputs=(nx,ny,ok,via_ok,ss,len(ss),gg,len(gg),cost,ret)
            count=weighted(*inputs,track_cost,drill_cost) if soft else kernel(*inputs)
            if count<=0:return None
            a=st[ret[0]];b=go[ret[count-1]]
        else:
            s=anchors(a,sx,sy);t=anchors(b,ex,ey)
            if not s or not t:return None
            count=route(nx,ny,ok,via_ok,*s[1:],*t[1:],cost,ret,len(ret))
            if count<=0:return None
        nodes=[(int(k)//(nx*ny),(round(xs[int(k)%nx],5),round(ys[(int(k)//nx)%ny],5))) for k in ret[:count]]
        nodes=[(nodes[0][0],tuple(a[:2])),*nodes,(nodes[-1][0],tuple(b[:2]))];out=[]
        i=0
        while i<len(nodes)-1:
            l,u=nodes[i];j=i+1
            if nodes[j][0]!=l:
                out.append([-1,u,u,.6]);i+=1;continue
            while j+1<len(nodes) and nodes[j+1][0]==l:j+=1
            # Compress only when the complete straight segment clears the same native geometry.
            while j>i+1:
                segment=LineString([u,nodes[j][1]])
                if not segment.intersects(zones[l]) and (not soft or not segment.intersects(soft_zones[l])):break
                j-=1
            v=nodes[j][1]
            if v!=u:out.append([l,v,u,width])
            i=j
        return out
    def accessible(end,other):
        if len(end)<6:return [end]
        target=Point(other[:2]);group=end[5]
        chosen=sorted(group,key=lambda a:math.hypot(a[0]-target.x,a[1]-target.y))[:30]
        return [end,*chosen]
    routed=[];unrouted=[];beg=time.time();links=sorted(d['links'],key=priority)
    if o.limit:links=links[:o.limit]
    for idx,(n,a,b) in enumerate(links,1):
        if a[:2]==b[:2] and set(a[2])&set(b[2]):continue
        w={'POWER':.8,'PROTECTED':.8,'GATE':.3,'HV100':1.2}.get(classes.get(n),.2)
        if n in ('5V_BST','5V_HO','5V_LO'):w=.3
        if n=='5V_ILIM':w=.2
        # A signal-only branch feeding the IC or a sense divider carries no winding/load current.
        sense_branch=any((' of U121 ' in e[3] or ' of R125 ' in e[3]) for e in (a,b))
        if w>.3 and sense_branch:w=.30
        fixed_width=getattr(o,'trace_width',None)
        if fixed_width is not None:w=fixed_width
        if len(a)>5 and a[5] is b[5]:continue
        if len(a)>5 and not multi:
            attempts=[(a,b)]
            opts=sorted(((math.dist(x[:2],y[:2])+(.7 if not set(x[2])&set(y[2]) else 0),ix,iy,x,y) for ix,x in enumerate(accessible(a,b)) for iy,y in enumerate(accessible(b,a))),key=lambda k:k[:3])
            for _,_,_,x,y in opts:
                if any(math.dist(x[:2],s[:2])+math.dist(y[:2],t[:2])<.18 for s,t in attempts):continue
                attempts.append((x,y))
                if len(attempts)>=o.attempts:break
        else:attempts=[(a,b)]
        result=None
        for x,y in attempts:
            result=raster(n,x,y,w,o.margin)
            if result is not None:break
        if result is None and fixed_width is None and sense_branch:
            for x,y in attempts[:3]:
                result=raster(n,x,y,.17,o.margin)
                if result is not None:break
        if result is None and fixed_width is None and multi and n in ('5V_HO','5V_LO','5V_BST','5V_EN','5V_FB','5V_COMP','5V_SS','5V_SYNC','5V_RT'):
            result=raster(n,a,b,.17,o.margin)
        if result is None and fixed_width is None and getattr(o,'narrow',False) and (w<=.3 or sense_branch):
            result=raster(n,a,b,.15,o.margin)
        if result is None:unrouted.append([n,a[:5],b[:5]]);continue
        routed.append([n,result])
        for l,end,start,width in result:
            if l==-1:added.append((n,'via',Point(start).buffer(.30),0,[0,1,2,3]))
            else:added.append((n,'line',LineString([start,end]).buffer(width/2,quad_segs=4),0,[l]))
        if idx%10==0:print(idx,len(routed),round(time.time()-beg,1),flush=True)
    o.out.write_text(json.dumps({'routed':routed,'unrouted':unrouted,'pitch_mm':o.pitch,'margin_mm':o.margin},separators=(',',':')))
    print('attempted',len(links),'routed',len(routed),'unrouted',len(unrouted))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('geometry',type=Path);ap.add_argument('kernel',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--margin',type=float,default=4);ap.add_argument('--pitch',type=float,default=.10);ap.add_argument('--limit',type=int)
    main(ap.parse_args())
