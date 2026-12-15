"""E9 forward-path sensitivity. Requires the KiCad 10 pcbnew Python module.
Use the 125 C thin-foil assumptions of tools/paths.py. Forward conductors only.
The shared-path example allocates the other 45 mA at U601 and bulk at U153.
Neither scenario predicts an actual scope trace.
"""
import pcbnew as p, math, itertools as it, heapq, collections as co
import csv,sys
from pathlib import Path
e9=Path(sys.argv[1])
board=p.LoadBoard(str(e9/'cad/GR86_Rev1.kicad_pcb'))
Z={'F.Cu':0,'In2.Cu':.433,'In3.Cu':1.087,'B.Cu':1.520}
rho=.01724*(1+.00393*(125-20))
links=co.defaultdict(dict)
def add(a,b,r):
    if a!=b:
        links[a][b]=links[b][a]=min(links[a].get(b,1e12),r)
tts=[]
vs=[]
for t in board.GetTracks():
    if t.GetNetname()!='+3V3':continue
    if isinstance(t,p.PCB_VIA):
        x,y=t.GetPosition();vs.append((x,y,t.GetDrillValue()))
        for a,b in zip(Z,list(Z)[1:]):
            add((a,x,y),(b,x,y),rho*(Z[b]-Z[a])/(math.pi*t.GetDrillValue()/1e6*.02))
    else:
        l=board.GetLayerName(t.GetLayer())
        tts.append((l,*t.GetStart(),*t.GetEnd(),t.GetWidth()))
for l,x,y,u,v,w in tts:
    k=rho/(w/1e6*.90*(.03*30/35 if l.startswith('In') else .06))/1e6
    length=math.hypot(u-x,v-y)
    pts=[(l,x,y),(l,u,v)]
    for a,b in [(a,b)for a,b,_ in vs]+[(a,b)for ll,g,h,i,j,ww in tts if ll==l for a,b in [(g,h),(i,j)]]:
        if min(x,u)<=a<=max(x,u) and min(y,v)<=b<=max(y,v) and abs((a-x)*(v-y)-(b-y)*(u-x))<10*length:
            pts.append((l,a,b))
    for ll,a,b,c,d,ww in tts:
        if ll!=l:continue
        det=(u-x)*(d-b)-(v-y)*(c-a)
        if not det:continue
        t=((a-x)*(d-b)-(b-y)*(c-a))/det
        z=((a-x)*(v-y)-(b-y)*(u-x))/det
        if 0<t<1 and 0<z<1:pts.append((l,round(x+t*(u-x)),round(y+t*(v-y))))
    pts=sorted(set(pts))
    for a,b in zip(pts,pts[1:]):add(a,b,k*math.dist(a[1:],b[1:]))
    for a in pts:
        for b,c,d in vs:
            dist=math.dist(a[1:],(b,c))
            if dist<=d/2 and w>=d:add(a,(l,b,c),k*dist)
for f in board.GetFootprints():
    for pad in f.Pads():
        if pad.GetNetname()!='+3V3' or not pad.GetNumber():continue
        n=f.GetReference()+'.'+pad.GetNumber()
        for a in list(links):
            if isinstance(a,tuple) and a[0]==board.GetLayerName(f.GetLayer()) and pad.HitTest(p.VECTOR2I(a[1],a[2])):add(a,n,0)
q=[(0,0,'R153.2',[])]; c=it.count(1); D={}
while q:
    r,_,n,path=heapq.heappop(q)
    if n in D:continue
    D[n]=(r,path)
    if type(n)==str and n.startswith('U'):
        pass
    for n2,dd in links[n].items():
        if n2 not in D:heapq.heappush(q,(r+dd,next(c),n2,path+[(n,n2)]))

with (e9/'checks/routing/catalog-paths.csv').open() as f:
    original={r['load']:float(r['mOhm']) for r in csv.DictReader(f) if r['net']=='+3V3'}
for item,value in original.items():
    assert abs(value-D[item][0])<0.0001,(item,value,D[item][0])
print('Matched',len(original),'other +3V3 endpoints')
rsense,path=D['U202.5']
rcommon=12.5019+12.0
falling=3.07*1.015
print('R153.2 to U202.5 mOhm',round(rsense,5))
cases={'U201.2':.36,'U801.1':.18,'U153.1':.00344,'U1001.14':.040,'U301.3':.04,'U1002.3':.04,'U1102.8':.065,'U601.16':.045}
assert abs(sum(cases.values())-.77344)<1e-6
shared=sum(I*sum(links[a][b] for a,b in path if (a,b) in D[node][1]) for node,I in cases.items())
for label,drop_mV in [('All 773.44 mA on sense path',rsense*.77344),('Illustrative split across branches',shared)]:
    floor=3.20-.03-(.77344*rcommon+drop_mV)/1000
    print(f'{label}, sense floor {floor:.6f} V, reserve vs high falling threshold = {(floor-falling)*1000:.3f} mV')
print(f'Conservative release threshold with 2.5% hysteresis = {falling*1.025:.6f} V')
print('Do not apply the full-load row to reset release without testing sequencing.')
