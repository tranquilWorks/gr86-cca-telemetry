"""Compare both plotted paste films against every loaded pad group and native placement datum."""
import csv,json,math
from pathlib import Path
from shapely import STRtree,affinity
from shapely.geometry import Polygon,GeometryCollection
from check_copper_connectivity import film_islands
b=json.load(open('evidence/board.json'))
old={r['reference']:r for r in csv.DictReader(open('reference/control-geometry.csv'))}
out=[];hits=[]
for side,layer,ext in [('Top',0,'gtp'),('Bottom',3,'gbp')]:
 film=[affinity.scale(i,1,-1,origin=(0,0)) for i in film_islands(next(Path("cam/factory").glob("*."+ext)),GeometryCollection())]
 tree=STRtree(film);lookup={}
 for r in csv.DictReader(open('evidence/placement-datums.csv')):
  ref=r['reference'];f=b['fp'][ref];x,y=f['xy']
  if r['side']!=side:continue
  assert layer==f['l'] and math.dist((x,-y),(float(r['center_x_mm']),float(r['center_y_mm'])))<2e-6
  pp=[p for p in b['p'] if p['ref']==ref and p['num']]
  assert any(p['num']==r['contact'] and p['n']==r['contact_net'] and math.dist(p['xy'],(float(r['contact_x_mm']),-float(r['contact_y_mm'])))<2e-6 for p in pp)
  ids=set()
  for p in pp:
   for points in p['poly']:
    a=Polygon(points)
    for j in tree.query(a):
     area=film[j].intersection(a).area
     if area<.00001:continue
     assert lookup.setdefault(j,ref)==ref
     ids.add(j);hits.append([ref,side,p['num'],j,round(area,6)])
  th=any(p['drill'][0] for p in pp)
  center=[(min(z)+max(z))/2 for z in zip(*(p['xy'] for p in pp))]
  out.append([ref,side,x,-y,f['angle'],r['contact'],r['contact_net'],r['contact_x_mm'],r['contact_y_mm'],round(math.dist(center,(x,y)),6),th,len(ids)])
  if ref=='D501':
   assert (x,y,f['angle'],r['contact_net'],float(r['contact_x_mm']),float(r['contact_y_mm']))==(71.05,77.75,180,'OIL_SIG',71.9875,-76.8)
  elif ref in old and ref not in {'R102','R103','R105','R931','R1215'}:
   g=old[ref]
   assert all(abs(float(g[k])-v)<2e-6 for k,v in zip(['CPL_x_mm','CPL_y_mm','native_deg','contact_x_mm','contact_y_mm'],[x,-y,f['angle'],float(r['contact_x_mm']),float(r['contact_y_mm'])])),ref
  assert bool(ids)==(not th or ref=='J1201'),ref
 print(side,len(lookup),'linked apertures of',len(film))
 assert len(lookup)==len(film)
assert len(out)==320
for name,head,rows in [('geometry',list(next(iter(old.values()))),out),('paste-links','reference side pad aperture overlap_mm2'.split(),hits)]:
 with open('evidence/'+name+'.csv','w') as stream:
  w=csv.writer(stream,lineterminator='\n');w.writerow(head);w.writerows(sorted(rows))
