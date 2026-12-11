"""Find legal power branches between low-resistance portions of the existing board nets."""
import argparse
import csv
import heapq
import json
import math
from pathlib import Path
from pad_route import solve
from rail_copper_path import components

def near_pin(objects,edges,g,pin,budget):
    start=[(i,0.) for i in objects[pin]]
    dist={s:0. for s in start};q=[(0.,s) for s in start];heapq.heapify(q);keep={pin}
    while q:
        d,p=heapq.heappop(q)
        if d>dist[p]:continue
        for n,k in g[p]:
            e=edges[k];nd=d+e[3]
            if nd>budget:continue
            if e[6]:keep.add(e[6])
            if nd<dist.get(n,math.inf):dist[n]=nd;heapq.heappush(q,(nd,n))
    return keep

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('geometry','meta','lib','out'):p.add_argument(key,type=Path)
    p.add_argument('--width',type=float,default=.8);p.add_argument('--margin',type=float,default=30);p.add_argument('--pitch',type=float,default=.11);p.add_argument('--budget-mohm',type=float,default=24);a=p.parse_args()
    d=json.load(a.geometry.open());meta=json.load(a.meta.open());pads={r+'.'+num:(uid,net,pt) for r,f in meta.items() for num,uid,net,pt in f['pads']};a.out.mkdir(exist_ok=True,parents=True)
    pairs={'+5V':[('R128.2',n) for n in ('R151.1','C1401.1','TP121.1','R401.1')],'5V_SOURCE':[('TP122.1',n) for n in ('R128.1','U122.4','C127.1','R129.1')]}
    rows=[]
    for net,targets in pairs.items():
        obj,e,g=components(d,net)
        for s,t in targets:
            link=[net]
            groups=[]
            for label in (s,t):
                uid,signal,pt=pads[label];assert signal==net
                keep=near_pin(obj,e,g,uid,a.budget_mohm/1000)
                groups.append(keep);link.append([*pt,[],label,uid,[[0,0,[],label,x] for x in keep]])
            if groups[0]&groups[1]:continue
            path=solve(d,link,a.pitch,a.width,a.margin,a.lib)
            if path:
                (a.out/(s+'-'+t+'.json')).write_text(json.dumps(dict(routed=[[net,path]]),separators=(',',':')))
            rows.append((s,t,len(path),sum(math.dist(x,y) for _,x,y,w in path)));print(rows[-1],flush=True)
    with (a.out/'results.csv').open('w') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow(['source','destination','objects','added_length_mm']);w.writerows(rows)
