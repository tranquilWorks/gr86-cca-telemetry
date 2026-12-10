"""Find local copper obstructions to remaining traces and measure the minimum displacement for each trial."""
import argparse,json,math,sys
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
from shapely import Point,LineString,STRtree
from grid_route import area,main as router
from island_route import endpoints

def run(a):
    d=json.loads(a.geometry.read_text());d=endpoints(d);metal=d['metal'];gs=[];ids=[]
    for n,l,k,r,raw,u in metal:
        gs.append(area(raw) if k=='pad' else Point(raw[0]).buffer(r) if k=='via' else LineString(raw).buffer(r));ids.append(u)
    tree=STRtree(gs);a.out.mkdir(parents=True,exist_ok=True);results=[]
    for pos,(net,start,end) in enumerate(d['links']):
        if a.start>pos or pos>=a.stop or net in ('GND','+3V3','+5V'):continue
        links=[(net,start,end)];displace=set()
        for pt in (start,end):
            spot=Point(pt[:2])
            for i in tree.query(spot,predicate='dwithin',distance=a.halo):
                other,layers,kind,_,_,uid=metal[i]
                if other!=net and kind in ('line','via') and other not in ('5V_HO','5V_LO','5V_SW','5V_VIN_BLOCKED') and d['classes'].get(other)!='HV100':displace.add(i)
        if not displace:continue
        vias={(metal[i][0],*metal[i][4][0]) for i in displace if metal[i][2]=='via'}
        view={**d,'links':links,'metal':[m for i,m in enumerate(metal) if i not in displace],
              'holes':[h for h in d['holes'] if (h[0],*h[1]) not in vias]}
        file=a.out/f'{pos:02}.json'
        opt=SimpleNamespace(out=file,kernel=a.kernel,multi=a.multi,pitch=.09,margin=8,limit=None)
        router(opt,view);paths=json.loads(file.read_text())['routed']
        if not paths:continue
        crossed=set()
        for _,items in paths:
            for layer,v,w,width in items:
                g=Point(w).buffer(.30) if layer==-1 else LineString([v,w]).buffer(width/2)
                for i in tree.query(g,predicate='dwithin',distance=.70):
                    if i not in displace:continue
                    n,ls,kind,r,raw,uid=metal[i]
                    clearance=max(.15,d['net_clearance_mm'].get(n,0),d['net_clearance_mm'].get(net,0))
                    if (layer==-1 or layer in ls) and g.distance(gs[i])<clearance+.025:crossed.add(i)
                    if layer==-1 and kind=='via' and Point(w).distance(Point(raw[0]))<.56:crossed.add(i)
        cut=[(metal[i][0],metal[i][2],ids[i]) for i in sorted(crossed)]
        item={'link':pos,'net':net,'cuts':cut,'routed':paths,'length_mm':sum(math.dist(v,w) for _,steps in paths for _,v,w,_ in steps)}
        results.append(item);file.write_text(json.dumps(item,separators=(',',':')))
        print('candidate',net,len(cut),[x[0] for x in cut],flush=True)
    (a.out/'summary.json').write_text(json.dumps(sorted(results,key=lambda r:(len(r['cuts']),r['length_mm'])),indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('geometry','kernel','multi','out'):ap.add_argument(k,type=Path)
    ap.add_argument('--halo',type=float,default=2.2);ap.add_argument('--start',type=int,default=0);ap.add_argument('--stop',type=int,default=1000);run(ap.parse_args())
