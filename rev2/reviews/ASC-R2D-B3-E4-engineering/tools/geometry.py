"""Compare both plotted paste films against every loaded pad group and native placement datum."""
import csv,json,math
from pathlib import Path
from shapely import STRtree,affinity
from shapely.geometry import Polygon,GeometryCollection
from check_copper_connectivity import film_islands
b=json.load(open('evidence/board.json'))
old={r['reference']:r for r in csv.DictReader(open('control/geometry.csv'))}
out=[];hits=[]
# Approved E4 changes. Compare every remaining placement against the previous drawing.
moves={'D1001':(15.43,58.5,3,0),'C1006':(18.28,58.28,3,90),'C905':(62.45,66.55,0,180),'C1406':(45.4,72.1,3,180)}
for r,x,y,a in [('U123',60.15,36.33,180),('R132',59.1,31.2,180),('C133',56.44,40.51,180),('R135',63.04,36.36,-90),('C135',64.7,36.36,-90),('R133',58.06,43.66,90),('R134',59.83,39.96,0),('C134',62.89,40.035,180)]:moves[r]=(x,y,3,a)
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
  if ref in moves:
   assert (x,y,layer,f['angle'])==moves[ref],ref
  else:
   g=old[ref]
   assert all(abs(float(g[k])-v)<2e-6 for k,v in zip(['CPL_x_mm','CPL_y_mm','native_deg','contact_x_mm','contact_y_mm'],[x,-y,f['angle'],float(r['contact_x_mm']),float(r['contact_y_mm'])])),ref
  assert bool(ids)==(not th or ref=='J1201'),ref
 print(side,len(lookup),'linked apertures of',len(film))
 assert len(lookup)==len(film)
assert len(out)==320
for name,head,rows in [('geometry',list(next(iter(old.values()))),out),('paste-links','reference side pad aperture overlap_mm2'.split(),hits)]:
 with open('evidence/'+name+'.csv','w') as stream:
  w=csv.writer(stream,lineterminator='\n');w.writerow(head);w.writerows(sorted(rows))
