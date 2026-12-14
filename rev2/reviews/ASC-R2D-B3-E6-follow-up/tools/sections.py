"""Cut E6 IPC-labelled etched ground at every uninterrupted projection gap."""
import os,csv,json,math,sys
from pathlib import Path
base=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(base/'tools'))
from check_copper_connectivity import compare
import shapely as sh
import numpy as np
F=['F.Cu','In1','In2','B.Cu']
def visit(l,islands,names):
 assert all(len(n)==1 for n in names)
 g=sh.union_all([p for p,n in zip(islands,names) if n=={'GND'}])
 sh.prepare(g)
 ground.append(g)
ground=[]
r=compare(base/'cam/factory',base/'cam/electrical-test.d356',visit)
assert len(ground)==4 and not any(r[k]for k in ('opens','shorts','unmatched','unprobed_conductive_groups'))
def read(name):
 with open(base/(name+'.csv')) as f:return list(csv.DictReader(f))
b=json.load(open(base/'evidence/board.json'))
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
 near=[1,0,3,2][l];far=[2,2,1,1][l]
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

