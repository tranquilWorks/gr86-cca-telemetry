"""R07 floorplan feasibility and divider sensitivity. No edits made to CAD."""
from geom import *
group=set("U1201 C1201 C1202 C1203 R1205 R1206 R1207".split())
assert all(fp[r]['l']==3 and not C[r].is_empty for r in group)
anchor=tuple(fp["U1201"]["xy"])
island=union_all([C[r] for r in sorted(group)])
entry=(19.5,-2.645)
grid=[(x/2,y/2) for x in range(9,70) for y in range(-35,26) if math.dist((x/2,y/2),entry)<=15]
fits=[]
rows=[]
for layer in (3,0):
 obstacles={r:g for r,g in C.items() if r not in group and fp[r]['l']==layer and not g.is_empty}
 tree=STRtree(list(obstacles.values()))
 block=[(t['n'],S[i].buffer(t['w']/2)) for i,t in enumerate(T) if t['l']==layer and t['n'] not in ('USB_REF','USB_VALID_OUT','USB_VBUS_DIV','USB_HOST_VBUS','USB_VBUS_VALID')]
 block+=[(v['n'],Vpts[i].buffer(v['w']/2)) for i,v in enumerate(V)]
 block+=[(p['ref'],A[i]) for i,p in enumerate(P) if p['ref'] not in group and (layer in p['l'] or p['drill'][0])]
 copper=STRtree([v for k,v in block])
 for a in (0,90,180,270):
  g=affinity.rotate(affinity.scale(island,1 if layer==3 else -1,1,origin=anchor),a,origin=anchor)
  for x,y in grid:
   h=affinity.translate(g,x-anchor[0],y-anchor[1])
   if not board.covers(h):continue
   ids=tree.query(h,predicate="intersects")
   hits=sorted(list(obstacles)[i] for i in ids)
   if not hits:
    conflicts=[]
    for i,p in enumerate(P):
     if p['ref'] not in group:continue
     land=affinity.translate(affinity.rotate(affinity.scale(A[i],1 if layer==3 else -1,1,origin=anchor),a,origin=anchor),x-anchor[0],y-anchor[1])
     for k in copper.query(land.buffer(.15),predicate='intersects'):
      conflicts.append(p['ref']+'.'+p['num']+'/'+block[k][0])
    fits.append([L[layer],a,x,y,len(conflicts),' '.join(sorted(conflicts))])
   rows.append([L[layer],a,x,y,len(hits),' '.join(hits)])
wr('usb-copper','side rotate_ccw_xy_deg anchor_x_mm anchor_y_down_mm conflicts land_obstacle',sorted(fits,key=lambda r:r[4]))
print('tried',8*len(grid),'inside',len(rows),'clear',sum(r[4]==0 for r in rows))
wr('usb-layout','side rotate_ccw_xy_deg anchor_x_mm anchor_y_down_mm conflicts refs',sorted(rows,key=lambda r:r[4]))
# Divider-only envelope. Positive leakage is current drawn from the divider.
for n,value in [('R1205','267k'),('R1206','100k'),('C1201','1n')]:assert fp[n]['value'].startswith(value)
rows=[]
for a,b,err,nA in itertools.product((.999,1.001),(.999,1.001),(-.017,0,.017),(-100,0,100)):
 top=267000*a
 bottom=100000*b
 threshold=(1.242+err)*(1+top/bottom)+top*nA*1e-9
 tau=top*bottom/(top+bottom)*.001
 rows.append([a,b,err,nA,round(threshold,6),round(tau,4)])
wr('usb-divider','top_factor bottom_factor trial_shift_V trial_sink_nA crossing_V nominal_C_tau_us',rows)
print('trial extrema',min(r[-2] for r in rows),max(r[-2] for r in rows))
# Split the bypass from the group at the best rear fit. Preserve all other copper.
import shapely as sh
def moved(shape):
 return affinity.translate(affinity.rotate(shape,270,origin=anchor),34-anchor[0],-anchor[1])
fixed={r:moved(C[r]) for r in group if r!='C1203'}
fixed.update({r:C[r] for r in sorted(fp) if r not in group and fp[r]['l']==3})
obs=union_all([g for g in fixed.values() if not g.is_empty])
reserve=union_all([B for n,B in block])
supply=moved(Point(pad('U1201.6')['xy']))
orig=tuple(fp['C1203']['xy'])
options=[]
for angle in range(0,360,90):
 def spin(shape):return affinity.rotate(shape,angle,origin=orig)
 body=spin(C['C1203'])
 lands=[spin(A[i]) for i,p in enumerate(P) if p['ref']=='C1203']
 for i,j in itertools.product(range(-20,21),repeat=2):
  x,y=33+i*.25,1+j*.25
  def shift(shape):return affinity.translate(shape,x-orig[0],y-orig[1])
  h=shift(body)
  if not board.covers(h) or h.distance(obs)<.1:continue
  a,b=map(shift,lands)
  dist=min(a.distance(reserve),b.distance(reserve))
  if dist<.15:continue
  options.append([x,y,angle,round(supply.distance(a.centroid),4),round(dist,4),round(h.distance(obs),4)])
wr('usb-bypass','x_mm y_down_mm rotation_delta_deg air_to_supply_mm pad_gap_mm court_gap_mm',sorted(options,key=lambda v:v[3]))
print('bypass options',len(options))
# Test direct paths with a .20 mm trace and .15 mm foreign clearance.
# Use the candidate with extra gap to existing copper, measured in drawing coordinates.
def point_of(ref):
 r,num=ref.split('.')
 p=Point(pad(ref)['xy'])
 if r=='C1203':return affinity.translate(affinity.rotate(p,90,origin=orig),29.75-orig[0],1.75-orig[1])
 return moved(p) if r in group else p
routes=[]
for src,dst in [('C1203.1','U1201.6'),('R303.1','C1203.1'),('J1201.A9','R1205.1'),('R1206.1','U1201.3'),('C1202.1','U1201.4'),('C1201.1','U1201.3'),('R1205.2','U1201.3'),('R1207.1','U1201.1'),('R1207.2','U201.38')]:
 a,b=point_of(src),point_of(dst)
 n=pad(src)['n']
 assert pad(dst)['n']==n,(src,dst)
 line=LineString([a,b])
 hits=set()
 for k in copper.query(line.buffer(.25),predicate='intersects'):
  obstacle=block[k][0]
  if obstacle not in (n,src.split('.')[0],dst.split('.')[0]):hits.add(obstacle)
 routes.append([src,dst,round(a.x,4),round(a.y,4),round(b.x,4),round(b.y,4),round(line.length,3),' '.join(sorted(hits))])
wr('usb-trial','start end x1 y1_down x2 y2_down air_mm existing_obstacles_B',routes)
