"""Verify the IPC-labelled nominal etch at each residual bend and every switch region."""
from geom import *
from check_copper_connectivity import compare
from shapely.ops import nearest_points
from shapely import set_precision
Q=Path('qualification')
def read(file):return list(csv.DictReader(open('review/'+file+'.csv')))
def emit(file,head,items):
 with (Q/(file+'.csv')).open('w')as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(head.split());w.writerows(items)
plots={}
aliases=defaultdict(list)
for p in P:
 if p['n']:aliases[p['n'].upper()[-14:]].append(p['n'])
def visitor(layer,islands,labels):
 names=[]
 for label in labels:
  assert len(label)==1
  short=next(iter(label));opts=set(aliases[short])
  names.append(next(iter(opts)) if len(opts)==1 else short)
 plots[layer-1]=islands,names,STRtree(islands)
ipc=compare(Path('cam/factory'),Path('cam/electrical-test.d356'),visitor)
assert ipc['nets']==278 and not any(ipc[k]for k in ('opens','shorts','unmatched','unprobed_conductive_groups'))
rows=[]
for l,(g,names,tree) in plots.items():
 for i,n in enumerate(names):
  if n not in {'5V_SW','3V3_SW','EXC_L1','EXC_L2','5V_BST','3V3_BOOT'}:continue
  for other,(geo,nn,ix) in plots.items():
   if abs(other-l)>1:continue
   for j in ix.query(g[i],'dwithin',.61):
    m=nn[j]
    if m==n or m=='GND':continue
    a,b=nearest_points(g[i],geo[j])
    rows.append([n,L[l],m,L[other],rd(g[i].distance(geo[j]),5),rd(a.x),rd(-a.y),rd(b.x),rd(-b.y)])
emit('switch-geometry','source layer adjacent adjacent_layer projected_gap_mm x y_down x2 y2_down',sorted(rows))
rows=[]
for index,q in enumerate(read('bends'),1):
 l=L.index(q['layer']);g,names,tree=plots[l]
 x=float(q['x_mm']);y=-float(q['y_mm']);n=q['net']
 ctr=Point(x,y);frame=box(x-.5,y-.5,x+.5,y+.5)
 near=[i for i in tree.query(frame.buffer(.8)) if g[i].intersects(frame.buffer(.8))]
 own=union_all([g[i].intersection(frame)for i in near if names[i]==n])
 assert own.area>0,(index,n)
 foreign=[(own.distance(g[i]),names[i])for i in near if names[i]!=n and own.distance(g[i])<=.8]
 distance,name=min(foreign)if foreign else (.8,'none within 0.8 mm')
 snapped=set_precision(own,.001)
 assert not snapped.is_empty
 # Open the union by 25 um radius, then restore. Exclude crop edges.
 inner=box(x-.35,y-.35,x+.35,y+.35)
 removed=snapped.difference(snapped.buffer(-.025).buffer(.025)).intersection(inner).area
 rows.append([index,n,L[l],x,-y,q['arms'],q['review'],rd(min(float(q['leg1_mm']),float(q['leg2_mm'])),4),name,rd(distance,5),rd(own.area,6),rd(snapped.area,6),round(removed*1e6,1)])
emit('nominal-corners','plot_index net layer x y_down arms classification short_leg_mm closest_foreign gap_capped_mm nominal_mm2 grid_1um_mm2 opening_loss_um2',rows)
print('Checked',len(rows),'corners on plotted copper')
