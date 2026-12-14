"""Derive local edits from the preserved B3-E2 copper."""
from basegeom import *
import shapely as sh,re
rules=next(Path('prior').glob('*.kicad_dru')).read_text()
hv,raw=[set(re.findall(r"== '([^']+)'",ln)) for ln in rules.splitlines() if "A.NetName" in ln][:2]
def gap(n):return .6 if n in raw else .25 if n in hv else .15
ZK=union_all([poly(z['poly']) for z in Z if z['keep']])
keep=ZK.buffer(.36)
gs=[sh.from_wkb(Path(f'prior/gnd{i}.wkb').read_bytes()) for i in range(4)]
obj=[];meta=[]
for i,t in enumerate(T):
 obj.append(S[i]);meta.append((t['n'],[t['l']],t['w']/2,'t'))
for a,p in zip(A,P):
 obj.append(a);meta.append((p['n'],p['l'],0,'j' if p['ref']=='J201' else 'p'))
for q,v in zip(Vpts,V):
 obj.append(q);meta.append((v['n'],range(4),v['w']/2,'v'))
tree=STRtree(obj)
def clear(a,w,n,l,via=False):
 if (via and a.intersects(keep)) or not board.contains(a) or board.boundary.distance(a)<.4+w/2:return False
 for i in tree.query(a,'dwithin',w/2+2):
  m,ls,r,k=meta[i]
  if not via and l not in ls:continue
  if m==n and (not via or k=='t'):continue
  need=max(gap(n),gap(m),.52 if k=='j' else .15)+r+w/2
  if via and m==n and k=='p':need=.4
  if a.distance(obj[i])+1e-7<need+.002:return False
 return True
pt=lambda x:[round(float(z),6) for z in x]
changes=[];places=[];new=[]
def save(n,l,w,a,b,why):
 changes.append(dict(n=n,l=l,w=w,a=pt(a),b=pt(b),reason=why))
def can(a,w,n,l,via=False):
 if not clear(a,w,n,l,via):return False
 return all(nn==n or (not via and ll!=l) or a.distance(ss)>=(ww+w)/2+max(gap(nn),gap(n))+.002 for ss,ww,nn,ll in new)
def add(n,l,w,a,b,why):
 save(n,l,w,a,b,why);new.append((LineString([a,b]),w,n,l))
ends=defaultdict(list)
for i,t in enumerate(T):
 for j in 'ab':ends[t['n'],L[t['l']],*map(rd,t[j])].append((i,j))
mod={};notes=[]
def edit(i,**kw):
 mod[i]=dict(mod.get(i,T[i]),**kw)
# Move the long clock diagonal away from the interrupt line without adding a layer change.
for delta in (1.2,1,.8,.7,.65,.55,.45,.35,.25,.2,.1):
 a=[49.4393,41.2115+delta];b=[64.6437+delta,26.0071]
 if can(LineString([a,b]),.2,'CAN2_SCK',2):
  for i in idx['CAN2_SCK']:
   for j in 'ab':
    if T[i][j]==[49.4393,41.2115]:edit(i,**{j:pt(a)})
    if T[i][j]==[64.6437,26.0071]:edit(i,**{j:pt(b)})
  new.append((LineString([a,b]),.2,'CAN2_SCK',2));print('clock offset',delta);break
# Preserve matching shortening for USB on the two data lines.
for row in csv.DictReader(open('prior/bends.csv')):
 if row['review']!='inspect':continue
 n=row['net'];key=(n,row['layer'],float(row['x_mm']),float(row['y_mm']))
 if len(ends[key])!=2:continue
 (i,k),(j,h)=ends[key];t=mod.get(i,T[i]);u=mod.get(j,T[j]);l=t['l'];w=max(t['w'],u['w'])
 o=np.array(t[k]);d1=opening(t,o);d2=opening(u,o)
 if t[k]!=u[h] :continue
 l1=np.linalg.norm(d1);l2=np.linalg.norm(d2)
 sizes=[.135] if n in ('USB_DM','USB_DP') else [.85 if w>=.6 else .45,.35,.28,.2,.15,.1,.07,.05]
 for f in sizes:
  r=min(f,.8*min(l1,l2))
  if r<.035:continue
  a,b=pt(o+d1*(r/l1)),pt(o+d2*(r/l2))
  if not can(LineString([a,b]),w,n,l):continue
  edit(i,**{k:a});edit(j,**{h:b});add(n,l,w,a,b,'bend '+row['kind']);break
# Widen the supply paths where actual pad, trace and drill spacing permits.
for i,t in enumerate(T):
 n=t['n'];l=t['l'];w=t['w']
 if n not in ('C136_RETURN','C131_RETURN','5V_SOURCE','SD_3V3','3V3_VIN','3V3_SOURCE','5V_ANALOG','OIL_EXC_FILTERED','OIL_5V','5V_VIN'):continue
 if n=='5V_SOURCE' and min(t['a'][1],t['b'][1])<38:continue
 if S[i].length<.45:continue
 for width in (.85,.7,.6,.5,.4,.35,.3):
  if width<=w:break
  if can(S[i],width,n,l):
   edit(i,w=width);new.append((S[i],width,n,l));break
def viatest(q,n):
 if not can(q,.6,n,0,True) or any(q.distance(Point(v['p']))<.9 for v in places):return False
 return True
def place(q,n,label):
 places.append(dict(p=pt(q.coords[0]),n=n,reason=label))
for x,y in itertools.product([78.74,78.78,78.82,78.86,78.9,78.94,79],[64.75,64.71,64.68,64.64,64.61]):
 q=Point(x,y);n='SD_3V3'
 if not viatest(q,n):continue
 lines=[(0,[(77,64.815),(x-abs(64.815-y),64.815),(x,y)]),(3,[(x,y),(x,65.645-abs(79.775-x)),(79.775,65.645)])]
 if all(can(LineString(points),.30,n,l) for l,points in lines):
  place(q,n,'C803 to J801.4')
  for l,points in lines:
   for a,b in zip(points,points[1:]):add(n,l,.30,a,b,'SD bypass')
  break
targets=[]
for r in ['C152','C123','C803','C133','C1408','C127','C128','C1401','C1402','D501','D1201','D1001','C206']:
 for p in P:
  if p['ref']==r and p['n']=='GND':targets.append((r,p['xy'],p['l'][0]))
for v in V:
 n=v['n']
 if n.startswith(('USB_D','SD_CLK','SD_CMD','SD_DAT','CAN2_SCK','CAN2_MISO','CAN2_MOSI','I2C_S','GPS_PPS','ESP_EN','ADC_DRDY','CAN1_H','CAN1_L','CAN2_H','CAN2_L')):
  targets.append((n,v['xy'],None))
gposts=[v['xy'] for v in V if v['n']=='GND']
for name,xy,l in targets:
 before=min(math.dist(xy,p) for p in gposts)
 if before<=1.05:continue
 for radius in [.82,.9,.98,1.07,1.18,1.3,1.45,1.6,1.8]:
  if radius>before-.2:break
  best=None
  for j in range(32):
   ang=j*math.pi/16
   u=[round(xy[0]+radius*math.cos(ang),4),round(xy[1]+radius*math.sin(ang),4)]
   q=Point(u)
   if not viatest(q,'GND'):continue
   mask=[int(g.contains(q)) for g in gs]
   if sum(mask)<2 or not (mask[1] or mask[2]):continue
   if l!=None and not can(LineString([xy,u]),.35,'GND',l):continue
   score=2*(mask[1]+mask[2])+sum(mask)+(j%4==0)
   if best is None or score>best[0]:best=(score,q)
  if best:
   q=best[1];place(q,'GND',name);gposts.append(list(q.coords[0]))
   if l!=None:add('GND',l,.35,xy,q.coords[0],'local return '+name)
   break
# SD power shortcut, inner-layer clearance and aggressor offsets
def repath(n,l,a,b,points,w):
 ii=[i for i in idx[n] if T[i]['l']==l and T[i]['a']==list(a) and T[i]['b']==list(b)]
 assert len(ii)==1,n
 i=ii[0];mod[i]=None
 for a1,b1 in zip(points,points[1:]):add(n,l,w,a1,b1,'path '+n)
def slide(n,l,old,p):
 for i in idx[n]:
  if T[i]['l']!=l:continue
  for k in 'ab':
   if mod.get(i,True) is not None and T[i][k]==list(old):edit(i,**{k:list(p)})
slide('AUX3_AMP',2,(76.7283,66.395),(75.95,66.395))
repath('AUX3_AMP',2,(76.7283,66.395),(81.6688,61.4545),[(75.95,66.395),(79.4,62.945),(80.1783,62.945),(81.6688,61.4545)],.2)
slide('LED_OIL_K',1,(80.2362,64.7555),(80.9917,64))
repath('LED_OIL_K',1,(68.5027,64.7555),(80.2362,64.7555),[(68.5027,64.7555),(76.4,64.7555),(77.1555,64),(80.9917,64)],.2)
place(Point(78.73,64.64),'SD_3V3','C803 bypass')
add('SD_3V3',0,.3,(77,64.64),(78.73,64.64),'C803 bypass')
add('SD_3V3',3,.3,(78.73,64.64),(79.735,65.645),'C803 bypass')
add('SD_3V3',3,.3,(79.735,65.645),(79.775,65.645),'C803 bypass')
slide('CAN2_INT_MCU',2,(48.8389,41.2989),(48.8389,41.1589))
slide('CAN2_INT_MCU',2,(66.0069,24.1309),(65.8269,24.1309))
repath('CAN2_INT_MCU',2,(48.8389,41.2989),(66.0069,24.1309),[(48.8389,41.1589),(53.7,36.2978),(53.7,36.2578),(65.8269,24.1309)],.2)
repath('ADC_DRDY_N',0,(75.8036,51.8786),(80.75,56.825),[(75.8036,51.8786),(80.3,56.375),(80.3,56.575),(80.05,56.825),(79.7,56.825)],.2)
repath('ADC_DRDY_N',0,(80.75,56.825),(79.7,56.825),[],.2)
slide('SD_CLK',0,(76.3554,51.9329),(76.3554,51.5329))
slide('SD_CLK',0,(82.0147,57.5922),(82.0147,57.1922))
slide('AUX3_SIGNAL_RAW',3,(71.41,68.82),(71.41,69.12))
slide('AUX3_SIGNAL_RAW',3,(72.8425,68.82),(72.8425,69.12))
slide('AUX3_SIGNAL_RAW',3,(73.9125,67.75),(73.9125,68.05))
places=[v for v in places if v['p']!=[43.4,23.82]]
slide('ESP_EN',3,(69.5,6.3),(69.5,6.4))
for n,l,a,b in [('3V3_ENABLE',2,(42.7,13.3),(46.825,9.175)),('3V3_ENABLE',2,(46.825,5.275),(46.825,-.1)),('INPUT_OV',3,(28.625,27.5),(29.125,27.5)),('CAN2_INT_MCU',3,(69.0048,24.905),(68.4048,24.305)),('OIL_DVDT',3,(21.225,35.3902),(21.4471,35.6123)),('OIL_DVDT',3,(21.4471,35.6123),(21.225,35.3902))]:
 repath(n,l,a,b,[],.2)
slide('3V3_ENABLE',2,(42.7,13.3),(46.825,9.175))
slide('INPUT_OV',3,(28.625,27.5),(29.125,27.5))
slide('CAN2_INT_MCU',3,(69.0048,24.905),(68.4048,24.305))
repath('3V3_ENABLE',2,(51.2,4.8),(42.7,13.3),[(51.2,4.8),(47.108,8.892),(46.825,8.775)],.15)
slide('3V3_ENABLE',2,(46.825,9.175),(46.825,8.775))
repath('CAN2_INT_MCU',3,(68.2307,24.1309),(69.0048,24.905),[],.2)
repath('CAN2_INT_MCU',3,(68.4048,24.305),(67.654801,24.305),[],.2)
repath('CAN2_INT_MCU',3,(66.8863,24.1309),(68.2307,24.1309),[(66.8863,24.1309),(67.480701,24.1309),(67.654801,24.305)],.2)
moves={'R931':[73,68.05],'R1215':[13,65.1725]}

print('changes',len(mod),len(changes),'vias',len(places),[v['reason'] for v in places])
json.dump(dict(move=moves,edits=[[T[i],t] for i,t in mod.items()],add=changes,vias=places),open('review/plan.json','w'),indent=1)

