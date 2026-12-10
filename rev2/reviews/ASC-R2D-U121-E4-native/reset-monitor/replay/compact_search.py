"""Find a switching-stage footprint cluster while keeping all other issued sheets fixed."""
import argparse,json,math
from pathlib import Path
import numpy as np
from shapely import Polygon,box,union_all,contains_xy,intersects_xy
def solve(o):
    d=json.loads(o.input.read_text());wx,wy=d['winding_switch'];xx,yy=np.meshgrid(np.arange(wx-32,wx+32,.45),np.arange(wy-32,wy+32,.45));bx=xx.ravel();by=yy.ravel()
    board=union_all([Polygon(p,h) for p,h in d['outline']]).buffer(-.50)
    best=[]
    for t in d['tiles']:
        side=t['side'];bodies=t['bodies']
        for ref,bb in bodies.items():
            for other,cc in bodies.items():
                if ref<other and box(*bb).distance(box(*cc))<.15:raise ValueError(('internal tile collision',ref,other))
        keep=['L121','TP121','TP122','TP123','TP124']
        fixed=[r['body'] for ref,r in d['original'].items() if ref not in bodies and (r['side']==side or r['pth']) and (not r['power'] or ref in keep)]
        keepouts=[Polygon(pp,hh).bounds for s,poly in d['obstacles'] for pp,hh in poly if s==side]
        possible=np.ones(len(bx),dtype=bool)
        for ref,(x0,y0,x1,y1) in bodies.items():
            for x,y in [(x0,y0),(x1,y0),(x0,y1),(x1,y1)]:possible &= contains_xy(board,bx+x,by+y)
            for a,b,c,e in fixed+keepouts:
                possible &= ~((bx+x1+.21>a)&(bx+x0-.21<c)&(by+y1+.21>b)&(by+y0-.21<e))
        idx=np.flatnonzero(possible)
        tx,ty=bx[idx],by[idx]
        if not len(tx):continue
        moved=np.zeros(len(tx),dtype=int)
        for ref,r in d['original'].items():
            if ref in bodies or ref in keep or not r['power'] or (r['side']!=side and not r['pth']):continue
            a,b,c,e=r['body'];hit=np.zeros(len(tx),dtype=bool)
            for x0,y0,x1,y1 in bodies.values():hit|=((tx+x1+.21>a)&(tx+x0-.21<c)&(ty+y1+.21>b)&(ty+y0-.21<e))
            moved+=hit
        x,y,_=t['locations']['Q122'];dist=np.hypot(tx+x-wx,ty+y-wy);score=dist+3*moved+(3 if side=='back' else 0);i=int(np.argmin(score))
        best.append(dict(origin=[tx[i],ty[i]],score=score[i],distance_to_winding_mm=dist[i],displaced_power_footprints=int(moved[i]),**t))
    result={'feasible_tile_orientations':len(best),'best':min(best,key=lambda x:x['score']) if best else None}
    o.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in (result['best'] or {}).items() if k not in ('bodies','locations')})
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('output',type=Path);solve(p.parse_args())
