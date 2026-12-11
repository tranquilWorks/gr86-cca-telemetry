"""Choose through-via fanouts from the fitted 0402 pads and both ends of each direct gate trace."""
import argparse,itertools,json,math
from pathlib import Path
import numpy as np
import shapely as sh
from grid_route import area
def run(src,out):
    data=json.loads((src/'geometry.json').read_text());nodes=('5V_LO','5V_LO_GATE');meta={};regions=[[],[]];ident=[[],[]]
    bounds=sh.box(48,28,56,35);xy0=np.stack(np.meshgrid(np.arange(48.8,55.1,.06),np.arange(28.8,34.5,.06)),axis=-1).reshape(-1,2)
    via_by={tuple(xy[0]):uid for n,ll,k,r,xy,uid in data['metal'] if k=='via'}
    def put(j,uid,shape):regions[j].append(shape);ident[j].append(uid)
    for n,ll,k,r,xy,uid in data['metal']:
        z=area(xy) if k=='pad' else sh.Point(xy[0]).buffer(r) if k=='via' else sh.LineString(xy).buffer(r)
        if not z.intersects(bounds):continue
        gap=max(.15,data['net_clearance_mm'].get(n,0),r if k=='pad' else 0,.25)+.008
        meta[uid]=(n,k,uid);put(0,uid,z.buffer(gap+.30))
        if 3 in ll:put(1,uid,z.buffer(gap+.10))
    for n,pt,r,pth in data['holes']:
        z=sh.Point(pt)
        if not z.intersects(bounds):continue
        uid=via_by.get(tuple(pt),'hole'+str(pt));meta.setdefault(uid,(n,'hole',uid));put(0,uid,z.buffer(r+.15+(.3 if pth else .25)+.006));put(1,uid,z.buffer(r+.10+(.3 if pth else .25)+.006))
    trees=[sh.STRtree(q) for q in regions];allrows=[]
    def cost(c):
        return sum(100 if k in ('hole','pad') or n in nodes else 16 if n in ('5V_VCC','5V_BST','5V_HO','5V_SW','5V_VIN_BLOCKED','5V_LS_SENSE') and k=='via' else 8 if k=='via' else 3 if n in ('5V_HO','5V_SW','5V_LS_SENSE','5V_VIN_BLOCKED') else 1 for n,k,u in map(meta.get,c))
    group={}
    for n in nodes:
        points=sh.points(xy0);vsets=[set() for v in xy0]
        for i,k in zip(*trees[0].query(points,predicate='intersects')):
            uid=ident[0][k]
            if meta[uid][0]!=n or meta[uid][1] in ('via','hole'):vsets[i].add(uid)
        ii=np.flatnonzero([cost(v)<16 for v in vsets]);xy=xy0[ii]
        lines=[v for v in data['metal'] if v[0]==n and v[2]=='line' and v[1]==[3]]
        anchors=np.concatenate([np.linspace(q[4][0],q[4][1],7) for q in lines])
        allv=[]
        for anchor in anchors:
            paths=sh.linestrings(np.stack([np.tile(anchor,(len(xy),1)),xy],axis=1));hits=[set(vsets[i]) for i in ii]
            for i,k in zip(*trees[1].query(paths,predicate='intersects')):
                uid=ident[1][k]
                if meta[uid][0]!=n:hits[i].add(uid)
            for j,(pt,cuts) in enumerate(zip(xy,hits)):
                score=cost(cuts)
                if score<14:allv.append((score,sh.length(paths[j]),tuple(np.round(pt,5)),tuple(np.round(anchor,5)),cuts))
        distinct={}
        for v in sorted(allv,key=lambda x:x[:4]):distinct.setdefault((v[2],frozenset(v[4])),v)
        group[n]=sorted(distinct.values(),key=lambda x:x[:4])[:400]
    sols={}
    for a,b in itertools.product(*[group[n] for n in nodes]):
        c=a[4]|b[4];score=cost(c);length=a[1]+b[1]
        if math.dist(a[2],b[2])<.855:continue
        x=sh.LineString([a[2],a[3]]);y=sh.LineString([b[2],b[3]])
        if sh.distance(x,y)<.455 or x.distance(sh.Point(b[2]))<.655 or y.distance(sh.Point(a[2]))<.655:continue
        key=frozenset(c)
        if key not in sols or length<sols[key][1]:sols[key]=(score,length,a,b)
    rows=[]
    for score,length,a,b in sorted(sols.values(),key=lambda x:x[:2])[:16]:
        rows.append(dict(cost=score,length_mm=length,cuts=[meta[i] for i in sorted(a[4]|b[4])],routed=[[n,[[3,v[3],v[2],.2],[-1,v[2],v[2],.6]]] for n,v in zip(nodes,(a,b))]))
    out.mkdir(exist_ok=True,parents=True)
    for i,v in enumerate(rows):(out/f'{i:02}.json').write_text(json.dumps(v))
    print([len(group[n]) for n in nodes],[(v['cost'],[c[0] for c in v['cuts']]) for v in rows[:6]])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('src',type=Path);p.add_argument('out',type=Path);run(**vars(p.parse_args()))
