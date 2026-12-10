"""Search both faces for the SYNCOUT network using actual copper polygons and original courtyards."""
import argparse,json
from pathlib import Path
import numpy as np
import shapely as sh
from grid_route import area

def run(a):
    d=json.loads(a.geometry.read_text());courts=json.loads(a.courts.read_text());sides=[0,3]
    bodies={l:[] for l in sides};metal={l:[] for l in sides};board=area(d['outline']).buffer(-.6)
    for ref,bb,l,hole in courts:
        for side in sides:
            if l==side or hole:bodies[side].append(sh.box(*bb).buffer(.18,join_style='mitre'))
    for layers,tracks,vias,poly in d['rules']:
        if tracks or vias:
            for side in sides:
                if side in layers:bodies[side].append(area(poly).buffer(.05))
    for net,layers,k,r,raw,uid in d['metal']:
        if k=='pad':geo=area(raw)
        elif k=='line':geo=sh.LineString(raw).buffer(r)
        else:geo=sh.Point(raw[0]).buffer(r)
        sep=.61 if d['classes'].get(net)=='HV100' else max(.26,r if k=='pad' else 0)
        for l in layers:
            if l in sides:metal[l].append(geo.buffer(max(.36 if k=='via' else 0,sep),quad_segs=4))
    for net,pt,r,pth in d['holes']:
        for l in sides:metal[l].append(sh.Point(pt).buffer(r+.31))
    placements={};anchor={'5V_FB':(56.84,28.93,3),'5V_SYNC_OUT':(56.84,29.93,3)}
    for ref,n1,n2 in [('R184','5V_SYNC_OUT','5V_RIPPLE_RAMP'),('R185','5V_RIPPLE_AC','5V_FB'),('C184','5V_RIPPLE_RAMP','5V_RIPPLE_AC'),('C183','5V_RIPPLE_RAMP','GND')]:
        choices=[];lists=[np.arange(36,78,.25),np.arange(17.5,53,.25)];gx,gy=np.meshgrid(*lists);gx=gx.ravel();gy=gy.ravel()
        for l in sides:
            bb=sh.STRtree(bodies[l]);cu=sh.STRtree(metal[l])
            for angle,dx,dy in [(0,1,0),(90,0,-1),(180,-1,0),(-90,0,1)]:
                # Flipping around the Y axis exchanges the local X direction.
                sign=-1 if l==3 else 1
                xoff=.825*dx*sign;yoff=.825*dy*sign
                w,h=(1.525,.775) if dx else (.775,1.525)
                rect=sh.box(gx-w,gy-h,gx+w,gy+h);ok=np.ones(len(gx),bool)
                ok[bb.query(rect,predicate='intersects')[0]]=False
                x,y=gx[ok],gy[ok]
                if not len(x):continue
                ok=np.ones(len(x),bool);pw,ph=(.42,.495) if dx else (.495,.42)
                for off in (-1,1):ok[cu.query(sh.box(x+off*xoff-pw,y+off*yoff-ph,x+off*xoff+pw,y+off*yoff+ph),predicate='intersects')[0]]=False
                x=x[ok];y=y[ok]
                if not len(x):continue
                cost=.3*np.hypot(x-57,y-29.4)+(0 if l==3 else 4)
                for net,off in [(n1,-1),(n2,1)]:
                    if net in anchor:
                        ax,ay,al=anchor[net];cost+=np.hypot(x+off*xoff-ax,y+off*yoff-ay)+(3 if l!=al else 0)
                j=np.argmin(cost);xx,yy=float(x[j]),float(y[j])
                box=sh.box(xx-w-.18,yy-h-.18,xx+w+.18,yy+h+.18)
                if board.covers(box):choices.append((float(cost[j]),xx,yy,l,angle,xoff,yoff,box))
        if not choices:raise ValueError(ref+' has no clear placement')
        _,x,y,l,angle,dx,dy,box=min(choices,key=lambda z:z[0])
        anchor[n1]=(x-dx,y-dy,l);anchor[n2]=(x+dx,y+dy,l)
        bodies[l].append(box);placements[ref]={'x':x,'y':y,'layer':l,'angle':angle}
    a.out.write_text(json.dumps(placements,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('courts','geometry','out'):p.add_argument(key,type=Path)
    run(p.parse_args())
