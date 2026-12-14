import sys,heapq
from functools import lru_cache
from itertools import combinations
if sys.argv[1]=="E2":
 from basegeom import *
elif sys.argv[1]=="E5":
 from geom import *
else:raise ValueError("E2 or E5")
def mohm(length,mm,um):
 return length/mm*1.724e-8*(1+.00393*80)*1e9/um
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
  for a,b in zip(dv,dv[1:]):link(a,b,mohm(math.dist(a[:2],b[:2]),t['w'],70 if l in (0,3) else 35),'L'+str(l))
  # A track may terminate inside a drill without reaching its exact center.
  # Require copper at least as wide as the bore and a center inside the radius.
  for a in dv:
   for k in via_tree.query(Point(a[:2]),'dwithin',.20):
    via=V[k];node=station(via['xy'],l)
    if via['n']==n and t['w']>=via['d'] and math.dist(a[:2],node[:2])<=via['d']/2:
     link(a,node,mohm(math.dist(a[:2],node[:2]),t['w'],70 if l in (0,3) else 35),'L'+str(l))
   for k in closepad(Point(a[:2]),l,n):
    link(a,info(k),0,'land')
 for k in vidx[n]:
  for a,b in combinations([station(V[k]['xy'],l) for l in range(4)],2):
   link(a,b,mohm([0,.255,1.31,1.565][b[2]]-[0,.255,1.31,1.565][a[2]],math.pi*V[k]['d'],20),'via')
   for c in [a,b]:
    for i in closepad(Point(c[:2]),c[2],n):
     link(c,info(i),0,'land')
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

results=[]
for a,b in [('U1401.8','U501.1'),('L121.2','C131.1'),('L121.2','C136.1'),('C131.2','R131.1'),('C136.2','R136.1'),('R507.2','C507.1'),('U501.15','R507.1')]+[('R507.2','J70%d.1'%i) for i in range(1,5)]+[('U1401.8','C140%d.1'%i) for i in range(4,8)]:
 results.append(measure(a,b))
wr("branch-"+sys.argv[1],"net from to air_mm total_mohm planar_mohm via_changes via_mohm land_mohm front_mohm In1_mohm In2_mohm back_mohm",results)
