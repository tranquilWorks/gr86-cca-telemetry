"""Compare forward copper paths with shared-segment current. Model only."""
from pathlib import Path
from collections import defaultdict
import heapq, itertools, math, json, csv
import shapely as sh

root=Path(__file__).resolve().parent
reference=json.loads((root.parent/'reviews/ASC-R2D-B3-E6-engineering/evidence/board.json').read_text())
# Mid-foil z in mm. Two inner signal layers, no rail tracks on the references.
Z=[0,.2555,.4505,1.0595,1.2545,1.510]
# Each group is an independent stress case. Matches the board's land names.
LOADS={
 '5V_SOURCE':('L121.2',{'R128.1':.99}),
 '+5V':('R128.2',{'R151.1':.85,'U1401.12':.10,'R401.1':.04}),
 '+3V3':('R153.2',{'U201.2':.50,'U801.1':.25,'U1001.14':.05,'U301.3':.05,'U1002.3':.05}),
 'SD_3V3':('U801.6',{'J801.4':.25}),
 'SENSOR_REG':('U1401.8',{'U501.1':.075}),
 'OIL_EFUSE_OUT':('U501.15',{'R507.1':.075}),
 'OIL_5V':('R507.2',{'J70%d.1'%i:.01875 for i in range(1,5)})}

def network(b,net,temp,corner,*,inner_scale=1.,z=Z):
    rho=.01724*(1+.00393*(temp-20)) # mOhm mm
    g=defaultdict(dict)
    def add(a,d,r,idx=None):
        if a!=d and (d not in g[a] or r<g[a][d][0]):
            g[a][d]=g[d][a]=(r,idx)
    def node(xy,l):
        return round(xy[0],5),round(xy[1],5),l
    layers=[0,2,3,5]
    tracks=[(i,q,sh.LineString([q['a'],q['b']])) for i,q in enumerate(b['t']) if q['n']==net]
    vias=[q for q in b['v'] if q['n']==net]
    pads=[(p['ref']+'.'+p['num'],[layers[l] for l in p['l']],sh.union_all([sh.Polygon(u) for u in p['poly'] if len(u)>2])) for p in reference['p'] if p['n']==net]
    tree=sh.STRtree([s for i,q,s in tracks])
    for i,q,s in tracks:
        l=q['l']
        keys={node(q[k],l)for k in ('a','b')}
        for k in tree.query(s,'dwithin',.00001):
            j,u,other=tracks[k]
            if j==i or u['l']!=l:continue
            pt=s.intersection(other)
            if not pt.is_empty and pt.geom_type=='Point':keys.add(node(pt.coords[0],l))
            for end in ('a','b'):
                if sh.Point(u[end]).distance(s)<.00001:keys.add(node(u[end],l))
        for v in vias:
            if sh.Point(v['xy']).distance(s)<.00001:keys.add(node(v['xy'],l))
        thick=(.060 if corner else .070)/(2 if l in (2,3) else 1)
        if l in (2,3):thick*=inner_scale
        resistance=rho/(thick*q['w']*(.90 if corner else 1))
        order=sorted(keys,key=lambda a:s.project(sh.Point(a[:2])))
        for a,d in zip(order,order[1:]):
            add(a,d,math.dist(a[:2],d[:2])*resistance,i)
        for a in keys:
            for v in vias:
                dist=math.dist(a[:2],v['xy'])
                if dist<=v['d']/2 and q['w']>=v['d']:
                    add(a,node(v['xy'],l),resistance*dist,i)
    for v in vias:
        for l,m in zip(layers,layers[1:]):
            add(node(v['xy'],l),node(v['xy'],m),rho*(z[m]-z[l])/(math.pi*v['d']*.020))
    sites=[(a,sh.Point(a[:2]))for a in g]
    for ref,ls,poly in pads:
        for a,pt in sites:
            if a[2] in ls and pt.distance(poly)<.001:add(a,ref,0)
    return g

def solve(b,temp=100,corner=False,*,inner_scale=1.,z=Z):
    results=[]
    active=set()
    for net,(source,loads) in LOADS.items():
        g=network(b,net,temp,corner,inner_scale=inner_scale,z=z)
        todo=[(0,0,source,[])]; serial=itertools.count(1)
        paths={}
        while todo:
            r,_,a,path=heapq.heappop(todo)
            if a in paths:continue
            paths[a]=path
            for d,(ohm,i) in g[a].items():
                if d not in paths:heapq.heappush(todo,(r+ohm,next(serial),d,path+[(a,d)]))
        amps=defaultdict(float)
        for p,current in loads.items():
            if p not in paths:raise ValueError('Unresolved path '+p)
            for edge in paths[p]:
                amps[edge]+=current
                active.add(g[edge[0]][edge[1]][1])
        total=sum(amps[a,d]**2*g[a][d][0] for a,d in amps)
        for p,current in loads.items():
            r=sum(g[a][d][0] for a,d in paths[p])
            drop=sum(amps[a,d]*g[a][d][0] for a,d in paths[p])
            results.append((net,source,p,current,r,drop,total))
    active.discard(None)
    return results,active

if __name__=='__main__':
    import sys
    before,after=(json.loads(Path(arg).read_text()) for arg in sys.argv[1:3])
    with Path(sys.argv[3]).open('w') as out:
        w=csv.writer(out)
        w.writerow('net source load A temp_C min_copper E7_mOhm E8_mOhm E7_mV E8_mV E7_net_mW E8_net_mW'.split())
        for t,c in [(25,False),(100,False),(100,True),(125,True)]:
            for a,d in zip(solve(before,t,c)[0],solve(after,t,c)[0],strict=True):
                assert a[:4]==d[:4] and d[5]<=a[5]+1e-6
                w.writerow([*a[:4],t,int(c),*[round(y,5)for pair in zip(a[4:],d[4:])for y in pair]])

