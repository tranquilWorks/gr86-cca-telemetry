from geom import *
import shapely
from itertools import combinations
import heapq
from functools import lru_cache
from assembly import layer
rr=[]
for l,ps,ms in [(0,'gtp','gts'),(3,'gbp','gbs')]:
 paste=layer(ps);mask=layer(ms);pt=STRtree(paste);mt=STRtree(mask)
 for k,v in enumerate(V):
  q=Vpts[k];b=q.buffer(v['d']/2,quad_segs=128)
  for i in mt.query(b,'dwithin',.1):
   m=mask[i];lands=' '.join(info(i) for i in pad_tree.query(m,'intersects') if l in P[i]['l'])
   w=b.intersection(m); ap=union_all([paste[a] for a in pt.query(b,'intersects')])
   r=w.intersection(ap).area
   rr.append([L[l],lands,*v['xy'],v['n'],v['d'],rd(max(0,q.distance(m)-v['d']/2),4),rd(w.area,6),rd(r,6),rd(r/b.area*100,2)])
wr('overlap','side lands x_mm y_mm net drill_mm clear_web_mm bore_in_mask_mm2 bore_in_mask_and_paste_mm2 pct_bore_under_paste',rr)
ref=[shapely.from_wkb(Path('capture/gnd%d.wkb'%l).read_bytes()) for l in range(4)]
def region(name,g):
 rows=[]
 for l in range(4):
  lengths=defaultdict(float)
  for i in trk_tree.query(g,'intersects'):
   if T[i]['l']==l:lengths[T[i]['n']]+=S[i].intersection(g).length
  for a,b in (sorted(lengths.items()) or [('none',0.)]):
   rows.append([name,L[l],rd(g.area),rd(ref[l].intersection(g).area/g.area*100,3),a,rd(b)])
 return rows
r=[]
for n,g in [('U401 keepout',box(47.7,0,61.3,17.4)),('U1301 courtyard',C['U1301']),('Y1001 courtyard',C['Y1001']),('U201 courtyard',C['U201']),('U121 courtyard',C['U121']),('U151 courtyard',C['U151']),('J801 courtyard',C['J801'])]:
 r+=region(n,g)
wr('regions','area layer total_mm2 GND_coverage_percent track_net track_mm',r)
@lru_cache(None)
def graph(n):
 G=defaultdict(dict)
 def link(a,b,d,kind):
  if a==b:return
  if b not in G[a] or G[a][b][0]>d:G[a][b]=G[b][a]=(d,kind)
 def station(q,l):return (*[round(float(a),5) for a in q],int(l))
 for i in idx[n]:
  t=T[i];l=t['l'];s=S[i]
  div={station(t[k],l) for k in ('a','b')}
  for m in trk_tree.query(s,'dwithin',.00001):
   if i!=m and T[m]['n']==n and T[m]['l']==l:
    q=s.intersection(S[m])
    if q.geom_type=='Point' and not q.is_empty:div.add(station((q.x,q.y),l))
    for a in 'ab':
     if s.distance(Point(T[m][a]))<.00001:div.add(station(T[m][a],l))
  for k in via_tree.query(s,'dwithin',.0001):
   if V[k]['n']==n:div.add(station(V[k]['xy'],l))
  dv=sorted(div,key=lambda a:s.project(Point(a[:2])))
  for a,b in zip(dv,dv[1:]):link(a,b,math.dist(a[:2],b[:2]),'L'+str(l))
  # A track may terminate inside a drill without reaching its exact center.
  # Require copper at least as wide as the bore and a center inside the radius.
  for a in dv:
   for k in via_tree.query(Point(a[:2]),'dwithin',.20):
    via=V[k];node=station(via['xy'],l)
    if via['n']==n and t['w']>=via['d'] and math.dist(a[:2],node[:2])<=via['d']/2:
     link(a,node,math.dist(a[:2],node[:2]),'L'+str(l))
   for k in closepad(Point(a[:2]),l,n):
    link(a,info(k),math.dist(a[:2],P[k]['xy']),'land')
 for k in vidx[n]:
  for a,b in combinations([station(V[k]['xy'],l) for l in range(4)],2):
   link(a,b,[0,.255,1.31,1.565][b[2]]-[0,.255,1.31,1.565][a[2]]+1e-9,'via')
   for c in [a,b]:
    for i in closepad(Point(c[:2]),c[2],n):
     link(c,info(i),math.dist(c[:2],P[i]['xy']),'land')
 return G
def measure(a,b):
 n=pad(a)['n'];assert n==pad(b)['n'],(a,b,n,pad(b)['n'])
 g=graph(n);h=[(0,0,a,[])];done=set();it=itertools.count(1)
 while h:
  d,_,u,ls=heapq.heappop(h)
  if u in done:continue
  done.add(u)
  if u==b:
   la=defaultdict(float)
   for l,w in ls:la[l]+=w
   return [n,a,b,rd(math.dist(pad(a)['xy'],pad(b)['xy'])),rd(d),rd(d-la['via']),sum(l=='via' for l,w in ls),rd(la['via']),rd(la['land']),*[rd(la['L'+str(l)]) for l in range(4)]]
  for v,(w,l) in g[u].items():
   if v not in done:heapq.heappush(h,(d+w,next(it),v,ls+[(l,w)]))
 return [n,a,b,rd(math.dist(pad(a)['xy'],pad(b)['xy'])),'unresolved']
paths=[]
for n,elt in nets.items():
 if n=='GND' or len(elt)<2:continue
 pins=[a+'.'+b for a,b in elt if not fp[a]['dnp'] and any(p['ref']==a and p['num']==b for p in P)]
 for a,b in combinations(pins,2):
  if a.split('.')[0]==b.split('.')[0]:continue
  if len(elt)>12 and not ((a.startswith('C') and b.startswith('U')) or a.startswith('J') or b.startswith('J') or a.startswith('R153') or a.startswith('R128')):continue
  paths.append(measure(a,b))
wr('paths','net start end air_mm graph_mm planar_mm via_changes via_mm land_mm F_mm In1_mm In2_mm B_mm',paths)
print('paths',len(paths),'unresolved',sum(len(p)==5 for p in paths))
pgo=[i for i,p in enumerate(P) if p['n']=='GND' and p['attr']==0]
dec=[];tp=[]
for a in sorted(fp):
 if fp[a]['dnp']:continue
 l=fp[a]['l']
 if a.startswith('C'):
  ns=[(p['n'],i) for i,p in enumerate(P) if p['ref']==a]
  for net,i in ns:
   if net=='GND':continue
   us=sorted((math.dist(P[i]['xy'],P[k]['xy']),k) for k in pads[net] if P[k]['ref'].startswith(('U','J')) and not fp[P[k]['ref']]['dnp'])
   gds=sorted((math.dist(P[m]['xy'],V[k]['xy']),k) for b,m in ns if b=='GND' for k in vidx['GND'])
   if not us:continue
   d,u=us[0];pa=measure(info(i),info(u))
   dec.append([a,fp[a]['value'],L[l],net,info(u),L[fp[P[u]['ref']]['l']],rd(d),pa[4],pa[6] if len(pa)>6 else '',rd(gds[0][0]) if gds else 'other return'])
 if a.startswith('TP'):
  p=pad(a+'.1');d,u=min((C[m].distance(Point(p['xy'])),m) for m in fp if fp[m]['l']==l and not (fp[m]['dnp'] or fp[m]['exc']) and not C[m].is_empty)
  pos=min((math.dist(p['xy'],v['xy']),v['xy']) for v in V if v['n']=='GND')
  probe=min((math.dist(p['xy'],k['xy']),k['ref']) for k in P if k['ref'].startswith('TP') and k['n']=='GND' and l in k['l'] and k['ref']!=a)
  tp.append([a,p['n'],L[l],*p['xy'],rd(d),u,rd(probe[0]),probe[1],rd(pos[0])])
wr('capacitors','reference value side net nearest_IC_or_jack other_side pad_center_mm graph_mm via_changes GND_pad_to_via_mm',dec)
