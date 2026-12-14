"""Cut E7 or E8 IPC-labelled etched ground at every uninterrupted projection gap."""
import os,csv,json,math,sys
from pathlib import Path
base=Path(__file__).resolve().parents[1]/'reviews/ASC-R2D-B3-E6-engineering'
run=Path(sys.argv[1]).resolve()
(run/'results').mkdir(exist_ok=True)
os.chdir(run)
sys.path.insert(0,str(base/'tools'))
from copper6 import compare
import shapely as sh
import numpy as np
F=['F.Cu','In1','In2','In3','In4','B.Cu']
def visit(l,islands,names):
 assert all(len(n)==1 for n in names)
 g=sh.union_all([p for p,n in zip(islands,names) if n=={'GND'}])
 sh.prepare(g)
 ground.append(g)
ground=[]
b=json.load(open(run/'geometry.json'))
r=compare(run/'films',run/'test.d356',visit)
print(r["layers"],r["records"],r["nets"],r["plated_barrels"])
assert len(ground)==6 and r["nets"]==278 and r["plated_barrels"]==len(b["v"])+50 and not any(r[k]for k in ('opens','shorts','unmatched','unprobed_conductive_groups'))
def read(name):
 with open(base/(name+'.csv')) as f:return list(csv.DictReader(f))
codes={q['net']:q['function'] for q in read('qualification/classes')}
def points(p):
 return (p[0],-p[1])
def selected(t):
 return codes[t['n']] in ('SPI','CAN','CAN logic','clock','GNSS logic','serial','interrupt','USB','RF','card control','SD','switch','RS485','feedback','display control') or t['n'] in old
old={r['net'] for r in read('review/cam-returns')}
all_tracks=[];segments=[]
def pieces(g):
 if g.geom_type=='LineString' and g.length>1e-6:yield g
 elif hasattr(g,'geoms'):
  for x in g.geoms:yield from pieces(x)
for i,t in enumerate(b['t']):
 n=t['n'];l=t['l'];s=sh.LineString([points(t['a']),points(t['b'])])
 if not selected(t):continue
 near=1 if l<3 else 4;far=5-near
 g=ground[near]
 cut=list(pieces(s.difference(g)))
 gaps=sum(x.length for x in cut)
 both=sum(x.difference(ground[far]).length for x in cut)
 all_tracks.append([i,n,codes[n],F[l],*t['a'],*t['b'],t['w'],F[near],F[far],s.length,gaps,both,len(cut)])
 for p in cut:
  (x,y),(u,v)=p.coords[0],p.coords[-1]
  # Point of greatest lateral separation from the nearest ground polygon.
  pts=sh.line_interpolate_point(p,np.linspace(.05,.95,max(3,1+math.ceil(p.length/.05))),normalized=True)
  dist=sh.distance(pts,g)
  worst=pts[dist.argmax()]
  x0,y0=worst.x,worst.y
  family='open on both' if not ground[far].covers(worst) else 'deeper reference'
  segments.append([i,n,F[l],x,-y,u,-v,p.length,x0,-y0,float(max(dist)),family,t['w'],(v-y)/p.length,(x-u)/p.length])
def write(name,heading,rows):
 with open('results/'+name+'.csv','w')as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(heading.split())
  w.writerows([[round(x,7) if isinstance(x,float) else x for x in row]for row in rows])
write('runs','id net class layer x0 y0 x1 y1 width_mm adjacent deeper mm gap_mm both_gap_mm cuts',all_tracks)
segments.sort(key=lambda a:-a[7])
write('gaps','id net layer x0 y0 x1 y1 length_mm section_x section_y lateral_distance_mm reference width_mm dx dy',segments)
# Intersection with the post-drill ground islands along the transverse axis.
with open('results/profiles.txt','w')as f:
 for k,a in enumerate(segments):
  i,n,l,x,y,u,v,m,x0,y0,d,why,w,dx,dy=a
  sample=sh.LineString([(x0-3.4*dx,-y0-3.4*dy),(x0+3.4*dx,-y0+3.4*dy)])
  def project(p):return round(sample.project(sh.Point(p))-3.4,7)
  print(k,F.index(l),w,file=f)
  for g in ground:
   z=[sorted([project(p.coords[0]),project(p.coords[-1])])for p in pieces(sample.intersection(g))]
   print(len(z),*[v for pair in z for v in pair],file=f)
print(len(all_tracks),'segments',len(segments),'gaps',sum(t[13] for t in all_tracks),'mm crossing both voids')


# Check both new reference foils around every new stitching barrel.
prior=json.load(open(base/'evidence/board.json'))
from collections import Counter
def copper(items, layer_map):
 return Counter((t['n'],layer_map[t['l']],tuple(t['a']),tuple(t['b']),t['w']) for t in items)
e6=copper(prior['t'],[0,2,3,5])
e7=copper(b['t'],list(range(6)))
if (run/'widths.json').exists():
 before=json.load(open(run/'original.json'))
 assert sorted(b['v'],key=str)==sorted(before['v'],key=str)
 baseline=copper(before['t'],list(range(6)))
 expected=baseline.copy()
 for n,l,a,d,old,new in json.load(open(run/'widths.json')):
  key=(n,l,tuple(a),tuple(d),old)
  assert expected[key]==1
  expected[key]-=1
  expected[(*key[:-1],new)]+=1
 assert expected==e7
 e7=baseline
assert Counter(k[0] for k in (e6-e7).elements())=={'CAN2_INT_MCU':7,'CAN2_SCK':3}
assert Counter(k[0] for k in (e7-e6).elements())=={'CAN2_INT_MCU':6,'CAN2_SCK':2}
old_vias={(v['n'],*v['xy']) for v in prior['v']}
new_vias=[v for v in b['v'] if (v['n'],*v['xy']) not in old_vias]
assert old_vias-{(v['n'],*v['xy']) for v in b['v']}=={('CAN2_INT_MCU',66.8863,24.1309)}
assert len(new_vias)==18 and all(v['n']=='GND' for v in new_vias)
for v in new_vias:
 annulus=sh.Point(points(v['xy'])).buffer(.23).exterior
 assert all(ground[l].covers(annulus) for l in (1,4)), v

# Bound each complete projection gap by its own via or pin clearance.
# Allow 5 um for CAM polygonisation. Count the display switch return
# separately. Its intentionally floating return island cannot be tied
# into board ground to improve a projection statistic.
from collections import defaultdict
openings=defaultdict(list)
for via in b['v']:
 n=via['n']
 clearance=.25 if n in ('5V_SW','5V_BST') else .20
 openings[n].append(sh.Point(via['xy']).buffer(via['w']/2+clearance+.005,quad_segs=64))
for pad in prior['p']:
 if max(pad['drill'])>0:
  openings[pad['n']].extend(sh.Polygon(p).buffer(.205) for p in pad['poly'] if len(p)>=3)
local={n:sh.union_all(holes) for n,holes in openings.items()}
by_route=defaultdict(list)
defects=[]
for idx,n,l,x,y,u,v,*rest in segments:
 line=sh.LineString([(x,y),(u,v)])
 by_route[n,l].append(line)
 if n!='DISPLAY_EFUSE_RTN' and (n not in local or not local[n].covers(line)):
  defects.append((idx,n,line.wkt))
assert not defects,defects[:10]
# Merge adjoining pieces so splitting a track cannot hide a long slot.
merged=[(p.length,n,l) for (n,l),vv in by_route.items() for p in pieces(sh.line_merge(sh.union_all(vv)))]
assert len({t[1] for t in all_tracks})==95
assert max(merged)[0]<5.
assert max(length for length,n,l in merged if n=='CAN2_SCK')<.5
print('Longest contiguous gap',max(merged),'clock',max(t for t in merged if t[1]=='CAN2_SCK'))
print('Local signal and power antipads',sum(n!='DISPLAY_EFUSE_RTN' for _,n,*_ in segments))

# Added vias need intact mask on both sides. Use the fresh artwork,
# since a pad outline misses mask expansion and standalone openings.
from gerbonara import GerberFile
from cam_geometry import flatten
for ext in ('gts','gbs'):
 mask=GerberFile.open(next((run/'films').glob('*.'+ext)))
 clearances=[]
 for via in new_vias:
  x,y=points(via['xy'])
  opening=flatten(mask,sh.box(x-3,y-3,x+3,y+3))
  if not opening.is_empty:
   clearances.append(opening.distance(sh.Point(x,y))-via['w']/2)
 assert min(clearances)>=.09
 print(ext,'minimum added via land to mask opening (mm)',min(clearances))

# Sample actual adjacent pour clearances on both sides of the USB pair.
# Return the observed extremes separately from the canonical cross section.
usb=[]
for i,t in enumerate(b['t']):
 if t['n'] not in ('USB_DP','USB_DM'):continue
 s=sh.LineString([points(t['a']),points(t['b'])])
 if s.length<2:continue
 l=t['l']; g=ground[l]
 for f in (.25,.50,.75):
  pt=s.interpolate(f,normalized=True)
  dist=pt.distance(g)-t['w']/2
  usb.append([i,t['n'],F[l],t['w'],s.length,f,dist])
write('usb-pour','id net layer width_mm length_mm fraction nearest_ground_edge_mm',usb)
