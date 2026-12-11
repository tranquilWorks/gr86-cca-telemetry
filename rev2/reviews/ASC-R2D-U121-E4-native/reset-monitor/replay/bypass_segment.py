"""Reroute a local crossing within its original signal width and reconnect the exact retained endpoints."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from grid_route import main as route

def main(a):
    g=json.loads(a.geometry.read_text());m={t[-1]:t for t in g['metal']};net,ls,kind,radius,coords,uid=m[a.uid]
    coord=lambda v:tuple(round(t,6) for t in v)
    bypt=defaultdict(list)
    for n,l,k,r,xy,u in m.values():
        if n!=net or not set(ls)&set(l) or k=='pad':continue
        for pt in {coord(v) for v in xy}:bypt[pt].append(u)
    a.out.mkdir(exist_ok=True,parents=True)
    for extend in a.extend:
        chain={uid};ends=[coord(p) for p in coords]
        for j in (0,1):
            for _ in range(extend):
                options=[u for u in bypt[ends[j]] if u not in chain]
                if len(options)!=1:break
                u=options[0];n,l,k,r,xy,_=m[u]
                if k!='line' or l!=ls or abs(r-radius)>1e-8:break
                end=next((coord(q) for q in xy if coord(q)!=ends[j]),None)
                if end is None:break
                ends[j]=end;chain.add(u)
        start,end=([*p,ls,net,uid,[]] for p in ends)
        data=dict(g,metal=[v for v in g['metal'] if v[-1] not in chain],links=[[net,start,end]])
        # Use the original width for this repair.
        for pitch in a.pitch:
            f=a.out/f'{extend}-{pitch}.json'
            cfg=SimpleNamespace(kernel=a.kernel,multi=a.multi,pitch=pitch,margin=a.margin,out=f,limit=None,narrow=False,guard=.007,trace_width=a.local_width or 2*radius)
            route(cfg,data);j=json.loads(f.read_text())
            if not j['routed']:continue
            j['cuts']=[[net,'line',u] for u in sorted(chain)];f.write_text(json.dumps(j,separators=(',',':')))
            return
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['geometry','kernel','multi','out']:p.add_argument(k,type=Path)
    p.add_argument('uid');p.add_argument('--margin',type=float,default=9)
    p.add_argument('--local-width',type=float,help='Explicit width for a local branch segment to be checked by resistance extraction')
    p.add_argument('--extend',nargs='+',type=int,default=[0,1,2,4])
    p.add_argument('--pitch',nargs='+',type=float,default=[.065,.043]);main(p.parse_args())
