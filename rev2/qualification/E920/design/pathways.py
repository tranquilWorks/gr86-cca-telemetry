"""Walk pad-to-pad paths on the native route. Lengths end at pad centers.

Report planar runs, land fan-in and actual used barrel lengths separately.
A series element breaks the copper path. Sum only the listed PCB segments,
never the IC internals. Nonlinear IC loading and via stub resonance need lab data.
"""
from pathlib import Path
from collections import defaultdict
import math
import itertools
import sys
import json
import heapq
import shapely as sh
from plotted import check,authority,F
from foil import Z

def graph(b,net):
    tracks=[t for t in b['t'] if t['n']==net]
    via=[v for v in b['v'] if v['n']==net]
    land=[(p['ref']+'.'+p['num'],p,sh.union_all([sh.Polygon(x) for x in p['poly'] if len(x)>2]))
          for p in b['p'] if p['n']==net and p['num']]
    adj=defaultdict(dict)
    def add(a,b,tag,mm):
        if a!=b and mm<adj[a].get(b,(1e99,None))[0]:
            adj[a][b]=adj[b][a]=(mm,tag)
    def node(pt,l):return round(pt[0],6),round(pt[1],6),l
    geos=[sh.LineString((t['a'],t['b'])) for t in tracks]
    for i,t in enumerate(tracks):
        l=t['l']
        line=geos[i]
        stations={node(t[s],l) for s in 'ab'}
        for j,o in enumerate(tracks):
            if i==j or l!=o['l']:continue
            pt=line.intersection(geos[j])
            if pt.geom_type=='Point' and not pt.is_empty:
                stations.add(node((pt.x,pt.y),l))
            for q in 'ab':
                if line.distance(sh.Point(o[q]))<.000002:stations.add(node(o[q],l))
        for v in via:
            if line.distance(sh.Point(v["xy"]))<.000002:stations.add(node(v['xy'],l))
        order=sorted(stations,key=lambda a:line.project(sh.Point(a[:2])))
        for a,c in zip(order,order[1:]):add(a,c,F[l],math.dist(a[:2],c[:2]))
        for a in stations:
            for v in via:
                d=math.dist(a[:2],v['xy'])
                if d<=v['d']/2 and t['w']>=v['d']:
                    add(a,node(v['xy'],l),F[l],d)
    used=(0,2,3,5)
    for v in via:
        for x,y in itertools.combinations(used,2):
            add(node(v['xy'],x),node(v['xy'],y),'via',Z[y]-Z[x])
    # Avoid inventing a cross-layer path through a plated connector, if a
    # through hole is ever used here. Follow its plated length explicitly.
    for a in list(adj):
        for pin,p,poly in land:
            if a[2] in p['l'] and poly.distance(sh.Point(a[:2]))<.000002:
                assert not max(p['drill']) or pin.startswith('J70'),(net,pin)
                add(a,pin,'land',math.dist(a[:2],p['xy']))
    return adj

def walk(g,net,u,v):
    serial=itertools.count()
    heap=[(0,next(serial),u,[])]
    done=set()
    while heap:
        length,_,p,path=heapq.heappop(heap)
        if p in done:continue
        done.add(p)
        if p==v:
            return path
        for q,(d,layer) in g[p].items():
            if q not in done:
                heapq.heappush(heap,(length+d,next(serial),q,path+[(p,q,layer,d)]))
    raise ValueError((net,u,v,list(g[u]),list(g[v])))

def channels():
    for end in 'AB':
        for side,r,j,m in (('DP','R1204',6,14),('DM','R1203',7,13)):
            yield f'USB-{end}-{side}',[(f'U201.{m}',r+'.1'),(r+'.2',f'J1201.{end}{j}')]
    for s,a,r,j in (('DP',1,'R1204',6),('DM',2,'R1203',7)):
        for end in 'AB':
            yield f'ESD-{end}-{s}',[(f'J1201.{end}{j}',f'D1201.{a}')]
    yield 'SD-CLK',[('U201.32','R807.1'),('R807.2','U806.3'),('U806.8','J801.5')]
    yield 'SD-CLK-SINK',[('U806.1','R822.1')]
    yield 'SD-CLK-PULL',[('U806.8','R818.1')]
    yield 'SD-CLK-ESD',[('J801.5','D801.1')]
    yield 'SD-CMD',[('U201.31','U802.5'),('U802.6','J801.3')]
    yield 'SD-DAT0',[('U201.34','U802.9'),('U802.8','J801.7')]
    yield 'SD-CD',[('U201.18','J801.9')]
    for nm,p,q,r in (('SCK',20,10,'R1008'),('MOSI',19,11,'R1007'),('CS',33,13,'R1010')):
        yield 'CAN2-'+nm,[(f'U201.{p}',r+'.1'),(r+'.2',f'U1001.{q}')]
    yield 'CAN2-MISO',[('U1001.12','R1009.2'),('R1009.1','U201.21')]
    for s,name in enumerate('HL'):
        yield 'CAN2-'+name,[(f'U1002.{7-s}',f'J706.{5+s}')]
    for s,name in enumerate('AB'):
        yield 'RS485-'+name,[(f'U1102.{6+s}',f'J705.{3+s}')]
    yield 'GNSS-RF',[('J401.1','L406.2')]

def routes(b):
    graphs={}
    pin={p['ref']+'.'+p['num']:p['n'] for p in b['p'] if p['num']}
    paths=[]
    sections=[]
    for nm,links in channels():
        total=defaultdict(float)
        changes=0
        for k,(a,c) in enumerate(links):
            net=pin[a]
            assert net==pin[c],(nm,a,c)
            if net not in graphs:graphs[net]=graph(b,net)
            path=walk(graphs[net],net,a,c)
            groups=[]
            for tag,group in itertools.groupby(path,key=lambda e:e[2]):
                leg=list(group)
                mm=sum(e[-1] for e in leg)
                groups.append((tag,mm))
                total[tag]+=mm
                if tag=='via':changes+=1
            sections.append(dict(channel=nm,order=k,net=net,start=a,end=c,
                mm=sum(q for _,q in groups),barrels=sum(s=='via' for s,_ in groups),
                sections_mm=' '.join(f'{s}={q:.7f}'for s,q in groups)))
        paths.append(dict(channel=nm,total_mm=sum(total.values()),planar_mm=sum(total.values())-total['via'],
                          barrels=changes,barrel_mm=total['via'],land_mm=total['land'],
                          L1_mm=total[F[0]],L3_mm=total[F[2]],L4_mm=total[F[3]],L6_mm=total[F[5]]))
    return paths,sections

def main(work,write):
    b,_=authority(work)
    paths,sections=routes(b)
    pmap={p['channel']:p for p in paths}
    assert len(pmap)==len(paths)==24
    assert pmap['SD-CLK']['barrels']==2 and pmap['SD-CLK']['planar_mm']<48.
    for tag in ('SINK','PULL','ESD'):
        assert pmap['SD-CLK-'+tag]['barrels']==0
    skew=[]
    for end in 'AB':
        pair=[pmap['USB-'+end+'-'+sig] for sig in ['DP','DM']]
        assert all(t['barrels']==6 and abs(t['barrel_mm']-7.55)<1e-6 for t in pair)
        delta=abs(pair[0]['total_mm']-pair[1]['total_mm'])
        assert delta<.001
        skew.append(dict(orientation=end,DP_mm=pair[0]['total_mm'],DM_mm=pair[1]['total_mm'],skew_mm=delta,
                         ESD_DP_mm=pmap['ESD-'+end+'-DP']['total_mm'],ESD_DM_mm=pmap['ESD-'+end+'-DM']['total_mm']))
    check('si/skew-HOLD.csv',skew,write)
    for p in paths:print(p['channel'],round(p['total_mm'],4),p['barrels'],round(p['barrel_mm'],4))
    for name,rows in (('paths',paths),('legs',sections)):
        check('si/'+name+'-HOLD.csv',rows,write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)>2)
