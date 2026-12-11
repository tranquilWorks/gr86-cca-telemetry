"""Recover the former return paths of pads isolated by a candidate trace and protect them during rerouting."""
import argparse,heapq,json,math
from pathlib import Path
import numpy as np
import shapely as sh
from shapely import Point,LineString,union_all,box
from grid_route import area

def surface(folder):
    shapes=[area(poly) for l,_,poly in json.load((folder/'zones.json').open()) if l==0]
    for n,ls,k,r,raw,_ in json.load((folder/'geometry.json').open())['metal']:
        if n=='GND' and 0 in ls:
            shapes.append(area(raw) if k=='pad' else Point(raw[0]).buffer(r) if k=='via' else LineString(raw).buffer(r))
    copper=union_all(shapes);return list(getattr(copper,'geoms',[copper]))

def run(a):
    gs=surface(a.original);after=surface(a.trial);geometry=json.load((a.original/'geometry.json').open());pads=json.load(a.pads.open())
    targets=[]
    for ref in a.refs:
        q,=[p[-1] for p in pads[ref]['pads'] if p[2]=='GND'];targets.append(q)
    isolated=[next(g for g in after if g.covers(Point(q))) for q in targets]
    main=union_all([g for g in after if all(g!=p for p in isolated)])
    additions=[]
    for ref,(x,y),isle in zip(a.refs,targets,isolated):
        before=next(g for g in gs if g.covers(Point(x,y)))
        target=main.intersection(before).difference(isle.buffer(.7))
        # The explicit reservation follows the centre of pre-existing ground.
        # Previously plated or return-dependent copper is preserved by native refill and DRC.
        b=box(x-7,y-7,x+7,y+7);target=target.intersection(b);pitch=.04
        xs=x+np.arange(-175,176)*pitch;ys=y+np.arange(-175,176)*pitch
        X,Y=np.meshgrid(xs,ys);dest=sh.intersects_xy(target.buffer(-.115),X,Y);route=None
        for radius in (.11,.09,.075,.055,.03):
            good=sh.intersects_xy(before.intersection(b.buffer(.2)).buffer(-radius),X,Y)
            step={};heap=[(0.,175,175)];seen=set()
            while heap:
                cost,i,j=heapq.heappop(heap)
                if (i,j) in seen:continue
                seen.add((i,j))
                if dest[i,j]:
                    path=[];cell=(i,j)
                    while cell in step:path.append([xs[cell[1]],ys[cell[0]]]);cell=step[cell][1]
                    path.append([x,y]);path.reverse();route=path;break
                for di,dj in ((1,0),(-1,0),(0,1),(0,-1),(-1,-1),(-1,1),(1,-1),(1,1)):
                    ii,jj=i+di,j+dj
                    if not(0<=ii<len(ys) and 0<=jj<len(xs)) or not good[ii,jj] or (ii,jj) in seen:continue
                    if di and dj and not (good[ii,j] and good[i,jj]):continue
                    c=cost+math.hypot(di,dj)*pitch
                    if (ii,jj) not in step or c<step[ii,jj][0]:
                        step[ii,jj]=(c,(i,j));heapq.heappush(heap,(c,ii,jj))
            if route:break
        if not route:raise ValueError('cannot identify past ground path for '+ref)
        coords=list(LineString(route).simplify(.012).coords)
        for i,(v,w) in enumerate(zip(coords,coords[1:])):
            additions.append(['GND',[0],'line',.14,[v,w],f'virtual-{ref}-{i}'])
        print(ref,radius,round(LineString(coords).length,3),coords[0],coords[-1])
    geometry['metal']+=additions;geometry['links']=[ln for ln in geometry['links'] if ln[0]==a.net]
    a.out.write_text(json.dumps(geometry,separators=(',',':')))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('original','trial','pads','out'):p.add_argument(k,type=Path)
    p.add_argument('net');p.add_argument('refs',nargs='+');run(p.parse_args())
