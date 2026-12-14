from geom import *
Path("capture").mkdir(exist_ok=True)
# Preserve layer and net identity. Use filled ground pours and conductor artwork for reference screening.
import shapely as sh
from shapely.ops import nearest_points
G=[];holes=union_all([q.buffer(v['d']/2,quad_segs=12) for q,v in zip(Vpts,V)]+[Point(p['xy']).buffer(max(p['drill'])/2,quad_segs=12) for p in P if max(p['drill'])])
for l in range(4):
 gnd=[poly(z['fill']) for z in Z if z['n']=='GND' and z['l']==l and z['fill']]
 gnd+=[S[i].buffer(T[i]['w']/2) for i in idx['GND'] if T[i]['l']==l]
 gnd+=[A[i] for i in pads['GND'] if l in P[i]['l']]
 gnd+=[Vpts[i].buffer(V[i]['w']/2) for i in vidx['GND']]
 geom=union_all(gnd)-holes;prepare(geom);G.append(geom)
 print('gnd coverage',L[l],rd(geom.area/board.area*100),len(geom.geoms))
 Path('capture/gnd'+str(l)+'.wkb').write_bytes(sh.to_wkb(geom))
bypt=defaultdict(list);angles=[];launch=[];gaps=[];missing=Counter();worst=Counter();turns=Counter();review=Counter()
near=defaultdict(set)
for i,(t,s) in enumerate(zip(T,S)):
 n,l=t['n'],t['l']
 for a in ('a','b'):
  key=(n,l,tuple(t[a]));bypt[key].append(i)
 if n!='GND':
  # Outer signal to its adjacent inner foil. On inner traces study the nearest OUTER foil separately.
  ref=[1,0,3,2][l]
  for g in along(s.difference(G[ref])):
   missing[n,l]+=g.length;worst[n,l]=max(worst[n,l],g.length)
   if g.length>.05:gaps.append([n,L[l],L[ref],rd(g.length),*map(rd,g.coords[0]),*map(rd,g.coords[-1]),'inner trace / near face' if l in [1,2] else 'outer trace / adjacent foil'])
for (n,l,a),items in bypt.items():
 q=Point(a);pj=closepad(q,l,n);v=[i for i in via_tree.query(q,'dwithin',.001) if V[i]['n']==n];pos=np.array(a)
 for i in items:
  v1=opening(T[i],pos);d1=v1/np.linalg.norm(v1)
  for p in pj:
   pad=P[p]
   if not isconn(pad['ref']):continue
   wh=pad['size'];ang=(math.degrees(math.atan2(d1[1],d1[0]))+pad['ang'])%180
   axis=0 if wh[0]>wh[1] else 90
   dif=abs((ang-axis+90)%180-90)
   ends=S[i].difference(A[p])
   launch.append([info(p),n,L[l],*map(rd,pad['xy']),rd(S[i].length),rd(T[i]['w']),rd(ang,1),rd(dif,1) if abs(wh[0]-wh[1])>.01 else 'round/square',rd(ends.length)])
 if len(items)<2:continue
 for i,k in itertools.combinations(items,2):
  a1=opening(T[i],pos);a2=opening(T[k],pos)
  theta=math.degrees(math.acos(np.clip(np.dot(a1,a2)/(S[i].length*S[k].length),-1.,1.)))
  if theta>134.99:continue
  ctx='via' if v else 'pad' if pj else 'branch' if len(items)>2 else 'bend'
  prox=[info(pi) for pi in pad_tree.query(q,'dwithin',2.) if P[pi]['n']==n and isconn(P[pi]['ref']) and l in P[pi]['l']]
  cat='acute' if theta<89.99 else 'square' if theta<=90.01 else 'obtuse'
  angles.append([n,L[l],*map(rd,a),rd(theta,2),ctx,cat,rd(S[i].length),rd(S[k].length),';'.join(prox)])
  if ctx=='bend' and theta<=90.01:turns[n]+=1
angles.sort(key=lambda a:(a[5],a[4],a[0]));print('angle categories',Counter((a[5],a[6]) for a in angles))
print('bends',turns.most_common(15));print('near connector bends', [a for a in angles if a[-1] and a[5]=='bend' and a[4]<=90.01][:16])
wr('vertices','net layer x_mm y_mm included_deg context kind leg1_mm leg2_mm same_net_connector_pads_within_2mm',angles)
wr('launches','pin net layer pad_x pad_y leg_mm width_mm local_deg degrees_off_long_axis length_outside_pad_mm',sorted(launch))
wr('reference','net trace_layer checked_layer mm x1 y1 x2 y2 screen',sorted(gaps,key=lambda r:-r[3]))
returns=[];dvia=defaultdict(list);gposts=[(v['xy'],'via') for v in V if v['n']=='GND']+[(p['xy'],p['ref']+'.'+p['num']) for p in P if p['n']=='GND' and p['attr']==0]
for k,v in enumerate(V):
 n=v['n'];xy=v['xy']
 if n=='GND':continue
 d,q,label=min((math.dist(xy,q),q,l) for q,l in gposts)
 ls=vsource(k);dvia[n].append(d)
 returns.append([n,*map(rd,xy),v['d'],v['w'],'/'.join(L[l] for l in ls),rd(d),*map(rd,q),label])
wr('transitions','net x_mm y_mm drill_mm OD_mm track_end_layers nearest_ground_barrel_mm ground_x ground_y type',sorted(returns,key=lambda a:-a[6]))
parallel=[];minsep=defaultdict(lambda:100);pairs=defaultdict(float);longest=defaultdict(float);nearby=defaultdict(float)
for i,t in enumerate(T):
 l=t['l'];s=S[i];n=t['n'];v1=feet(i)
 for k in trk_tree.query(s,predicate='dwithin',distance=2.8):
  if k<=i:continue
  u=T[k];m=u['n']
  if m==n or u['l']!=l:continue
  clear=s.distance(S[k])-(t['w']+u['w'])/2
  minsep[n]=min(minsep[n],clear);minsep[m]=min(minsep[m],clear)
  if clear>.8 or abs(np.dot(v1,feet(k)))<.99999:continue
  b0,b1=sorted(np.dot(np.array(u[a])-t['a'],v1) for a in ['a','b'])
  start=max(0,b0);end=min(s.length,b1)
  overlap=end-start
  if overlap<.01:continue
  pair=tuple(sorted([n,m]));pairs[pair]+=overlap;longest[pair]=max(longest[pair],overlap)
  if overlap>.25:parallel.append([*pair,L[l],rd(clear),rd(overlap),*map(rd,np.array(t['a'])+v1*start),*map(rd,np.array(t['a'])+v1*end),t['n']])
wr('parallel','net_1 net_2 layer edge_gap_mm overlap_mm x1 y1 x2 y2 position_on_net',sorted(parallel,key=lambda r:-r[4]))
res=[]
for n in sorted(nets):
 lens=[sum(S[i].length for i in idx[n] if T[i]['l']==l) for l in range(4)]
 widths=[T[i]['w'] for i in idx[n]]
 res.append([n,len(nets[n]),len(idx[n]),len(vidx[n]),rd(sum(lens)),*map(rd,lens),rd(min(widths),4) if widths else '',rd(minsep[n],4) if minsep[n]<99 else '',turns[n],rd(max(dvia[n])) if dvia[n] else '',rd(missing[n,0]+missing[n,3]),rd(missing[n,1]+missing[n,2]),';'.join(a+'.'+b for a,b in nets[n])])
wr('nets','net pins segments vias total_mm F_mm In1_mm In2_mm B_mm min_width_mm nearest_foreign_trace_gap_mm bends_le90 nearest_GND_barrel_worst_mm outer_no_adj_GND_mm inner_no_near_face_GND_mm endpoints',res)
print('minimum track spacing',min(minsep.items(),key=lambda x:x[1]))
for k in ['USB_DP','USB_DM','CANH','CANL','CAN2_H','CAN2_L','SD_CLK','SD_CMD','SD_DAT0','CAN2_SCK','CAN2_MISO','CAN2_MOSI','I2C_SCL','I2C_SDA','EXC_FB','5V_UV_RELEASE','5V_SW','5V_FB','ADC_EXC_REFP','ADC_OIL_AIN0','GPS_EXT_ANT','GPS_ANT_RF_BIASED']:
 r=next(a for a in res if a[0]==k);print(k,r[4],r[11:15])
print('closest runs',sorted([a[:5] for a in parallel if a[3]<.3 and 'GND' not in a[:2]],key=lambda a:-a[4])[:14])

nlist=list(csv.DictReader(open('review/nets.csv')))
print('summaries',sum(float(i['total_mm']) for i in nlist),Counter(v['d'] for v in V),min(float(i['nearest_foreign_trace_gap_mm']) for i in nlist if i['nearest_foreign_trace_gap_mm']))
r=[]
for v in list(csv.DictReader(open('review/vertices.csv'))):
 if v['context']!='bend' or v['kind']=='obtuse':continue
 p=Point(float(v['x_mm']),float(v['y_mm']))
 l=L.index(v['layer']);n=v['net']
 hit=[i for i in trk_tree.query(p,'dwithin',.0008) if T[i]['n']==n and T[i]['l']==l]
 arms=sum(1+int(all(math.dist([p.x,p.y],T[i][k])>.0008 for k in 'ab')) for i in hit)
 near=[i for i in pad_tree.query(p,'dwithin',.002) if l in P[i]['l'] and P[i]['n']==n]
 via=[k for k in via_tree.query(p,'dwithin',.7) if V[k]['n']==n and Vpts[k].distance(p)<V[k]['w']/2]
 ok='overlap/tee' if arms!=2 or near or via else 'foldback' if float(v['included_deg'])==0 else 'short leg' if min(float(v['leg1_mm']),float(v['leg2_mm']))<max([T[i]['w'] for i in hit] or [0])/2 else 'inspect'
 r.append([*v.values(),arms,ok])
wr('bends','net layer x_mm y_mm angle context kind leg1_mm leg2_mm connector_near arms review',r)
print('bends',Counter((a[6],a[-1]) for a in r))
