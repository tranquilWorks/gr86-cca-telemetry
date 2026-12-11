"""Place spaced return vias where two ground networks overlap and every native layer clears the drill and land."""
import argparse,json,math
from pathlib import Path
import numpy as np
import shapely as sh
from shapely import Point,LineString,box
from shapely.ops import nearest_points
from grid_route import area
def plan(a):
 d=json.loads(a.geometry.read_text());parts=json.loads(a.faces.read_text());meta=json.loads(a.pads.read_text());out=a.out;out.mkdir(exist_ok=True,parents=True)
 def face(p):return sh.union_all([sh.from_wkb(bytes.fromhex(w)) for _,w in p['faces']])
 main=face(parts[0]);vr=a.land/2;hr=a.hole/2;other=[]
 for n,l,k,r,co,u in d['metal']:
  g=area(co) if k=='pad' else Point(co[0]).buffer(r) if k=='via' else LineString(co).buffer(r)
  if n!='GND':other.append(g.buffer(vr+max(.15,d['net_clearance_mm'].get(n,0),r if k=='pad' else 0)+.008))
  elif k=='pad':other.append(g.buffer(vr+.06))
  elif k=='via':other.append(g.buffer(vr+.03))
 for n,pt,r,pth in d['holes']:other.append(Point(pt).buffer(r+hr+(.30 if pth else .25)+.008))
 other.extend(area(polys).buffer(vr+.02) for _,nt,nv,polys in d['rules'] if nt or nv)
 safe=area(d['outline']).buffer(-.5-vr).difference(sh.union_all(other));ref=Point(meta['R131']['xy']);total=[];summary=[]
 for i,part in enumerate(parts[1:],1):
  if not part['pads']:continue
  # The via centre sits in both original copper faces. Via refill is checked separately in KiCad.
  region=face(part).buffer(-.035).intersection(main.buffer(-.035)).intersection(safe)
  if region.is_empty:summary.append(dict(island=i,candidates=0));continue
  x,y,X,Y=region.bounds;xx,yy=np.meshgrid(np.arange(x,X+a.pitch,a.pitch),np.arange(y,Y+a.pitch,a.pitch));mask=sh.intersects_xy(region,xx,yy);xy=np.column_stack([xx[mask],yy[mask]])
  pts=[np.array([q.x,q.y]) for q in sh.get_parts(sh.point_on_surface(sh.get_parts(region))) if q.geom_type=='Point' and not q.is_empty];xy=np.vstack([xy,*pts]) if pts else xy
  if not len(xy):continue
  chosen=[];index=np.argmin(np.hypot(xy[:,0]-ref.x,xy[:,1]-ref.y));dist=np.full(len(xy),np.inf)
  while len(chosen)<a.count:
   q=xy[index];chosen.append(q);dist=np.minimum(dist,np.hypot(xy[:,0]-q[0],xy[:,1]-q[1]));index=np.argmax(dist)
   if dist[index]<a.separation:break
  steps=[[-1,[round(float(v),6) for v in q],[round(float(v),6) for v in q],a.land] for q in chosen];total.extend(steps)
  summary.append(dict(island=i,candidates=len(xy),separated_sites=len(chosen),common_copper_area_mm2=region.area,positions=[s[1] for s in steps]))
  for limit in (1,2,4,8,12): (out/f'island-{i}-{limit}.json').write_text(json.dumps(dict(routed=[['GND',steps[:limit]]])))
 (out/'all.json').write_text(json.dumps(dict(routed=[['GND',total]])));(out/'sites.json').write_text(json.dumps(summary,indent=2)+'\n');print([(q['island'],q['candidates'],q.get('separated_sites')) for q in summary])
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['geometry','faces','pads','out']:p.add_argument(k,type=Path)
 p.add_argument('--land',type=float,default=.6);p.add_argument('--hole',type=float,default=.3);p.add_argument('--pitch',type=float,default=.10);p.add_argument('--separation',type=float,default=1.8);p.add_argument('--count',type=int,default=12);plan(p.parse_args())
