from pathlib import Path
import json,math,csv,collections,itertools,sys
from collections import Counter,defaultdict
import numpy as np
from shapely import affinity,union_all,STRtree,prepare,contains_xy
from shapely.geometry import Point,Polygon,LineString,box,MultiPoint
from xml.etree import ElementTree as ET
j=json.load(open('evidence/board.json'));fp=j['fp'];T=j['t'];V=j['v'];P=j['p'];Z=j['z']
L=['F.Cu','In1','In2','B.Cu']
out=Path('review');out.mkdir(exist_ok=True)
x=ET.parse('evidence/native.xml')
parts={c.get('ref'):c for c in x.findall('components/comp')}
nets={n.get('name'):[(p.get('ref'),p.get('pin')) for p in n.findall('node')] for n in x.findall('nets/net')}
def wr(name,keys,rows):
 with (out/(name+'.csv')).open('w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(keys.split());w.writerows(rows)
def table(p):return list(csv.DictReader(open('evidence/'+p+'.csv')))
def poly(s):return union_all([Polygon(a).buffer(0) for a in s if len(a)>2])
def fmt(a):return ','.join(str(round(k,3)) for k in a)
def rd(a,n=3):return round(float(a),n)
def coord(t):return (np.array(t['a'])+t['b'])/2
def isconn(n):return n.startswith('J') or n=='F1'
def normal(name):return name and not name.startswith('unconnected-')
def pad(id):
 r,n=id.split('.');return next(p for p in P if p['ref']==r and p['num']==n)
S=[LineString([t['a'],t['b']]) for t in T]
A=[poly(p['poly']) for p in P]
C={k:poly(f['court']) for k,f in fp.items()}
Vpts=[Point(v['xy']) for v in V]
via_tree=STRtree(Vpts);pad_tree=STRtree(A);trk_tree=STRtree(S)
board=Polygon(json.load(open('tools/outline.json')))
def info(i):return P[i]['ref']+'.'+P[i]['num']
def lab(i):return T[i]['n']+'@'+fmt(T[i]['a'])
def closepad(q,l,n,extra=0.001):
 return [i for i in pad_tree.query(q,predicate='dwithin',distance=extra) if l in P[i]['l'] and n==P[i]['n']]
def along(g):
 if g.geom_type=='LineString':return [g] if g.length>0 else []
 return [z for a in getattr(g,'geoms',[]) for z in along(a)]
vidx=defaultdict(list);idx=defaultdict(list);pads=defaultdict(list)
for i,v in enumerate(V):vidx[v['n']].append(i)
for i,t in enumerate(T):idx[t['n']].append(i)
for i,p in enumerate(P):pads[p['n']].append(i)
def vsource(k):
 v=V[k];q=Vpts[k];ls={T[i]['l'] for i in trk_tree.query(q,'dwithin',.001) if T[i]['n']==v['n']}
 return sorted(ls)
def feet(i):
 s=S[i];t=T[i];w=t['w'];d=np.array(t['b'])-t['a'];return d/s.length
def opening(t,o):
 return np.array(t['b'] if list(o)==t['a'] else t['a'])-o
if __name__=='__main__':
 print('board',board.bounds,board.is_valid,board.area,'parts',len(fp),len(parts))
 print('Pad shape empties',sum(p.is_empty for p in A),'GND zone stats',[(z['l'],len(z['fill']),rd(poly(z['fill']).area)) for z in Z if z['name']=='GND_REFERENCE'])
 print('angle deg',Counter(round(math.degrees(math.atan2(*feet(i)))%45,3) for i in range(len(T))).most_common(10))
 print('sides',Counter((v['l'],v['dnp'],v['exc'],v['nopos']) for v in fp.values()))
 print('vias',Counter(len(vsource(i)) for i in range(len(V))))
 print('extra',sorted(set(fp)-set(parts)))
 print('cross-check',[(r,f['xy'],f['angle'],rd(C[r].area),tuple(map(rd,C[r].bounds))) for r,f in fp.items() if isconn(r) or r in ['U201','U401']])
 for n in sorted(nets):
  if n.startswith(('USB','5V_','3V3_','CAN','SD_','ADC_','GPS_ANT','GPS_EXT','I2C_','EXC_')) or n in ('CORE_RAILS_GOOD','PROTECTED_12V','SENSOR_REG','OIL_5V','+3V3','+5V','GND'):
   print(n,*[rd(sum(S[i].length for i in idx[n] if T[i]['l']==l),1) for l in range(4)],len(vidx[n]),'/'.join(str(k) for k in sorted({T[i]['w'] for i in idx[n]})),','.join(i[0] for i in nets[n])[:52])
