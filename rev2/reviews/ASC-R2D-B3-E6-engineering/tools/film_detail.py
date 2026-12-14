"""Review plotted corners and switching-node clearance by IPC island."""
from geom import *
import shapely as sh
from shapely.ops import nearest_points
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
def detail(plots):
 aliases=defaultdict(list)
 for n in nets:aliases[n.upper()[-14:]].append(n)
 for g,labels,tree in plots.values():
  for idx,short in enumerate(labels):
   if len(aliases[short])==1:labels[idx]=aliases[short][0]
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
     gap=g[i].distance(geo[j])
     why='inspect switch loop and pad clearances' if l==other else 'review broadside coupling and shielding'
     rows.append([n,L[l],m,L[other],rd(gap,5),rd(a.x),rd(-a.y),rd(b.x),rd(-b.y),why])
 wr('switch-clearance','source layer adjacent adjacent_layer projected_gap_mm x y_down x2 y2_down disposition',sorted(rows))
 c=Canvas('review/Corners.pdf',pagesize=(612,792),invariant=1)
 c.setTitle('B3-E6 / Plotted corner review')
 bends=list(csv.DictReader(open('review/bends.csv')))
 for idx,r in enumerate(bends):
  if idx%9==0:
   if idx:c.showPage()
   c.setFont('Helvetica-Bold',17);c.drawString(30,751,'B3-E6     /     Copper at flagged vertices')
   c.setFont('Helvetica',10);c.drawString(30,730,'Each view spans 3 mm. Teal shows the named net. Orange ticks mark the center. Top projection.')
   c.drawString(30,31,f'Engineering hold     /     Nominal artwork before fabrication tolerances                                  {idx//9+1} of {math.ceil(len(bends)/9)}')
  x=float(r['x_mm']);y=-float(r['y_mm']);l=L.index(r['layer'])
  g,names,tree=plots[l];clip=box(x-1.5,y-1.5,x+1.5,y+1.5)
  X=111+194*(idx%3);Y=632-215*((idx%9)//3)
  c.setFillColor(HexColor('#ECF0F1'));c.rect(X-81,Y-81,162,162,0,1)
  for i in sorted(tree.query(clip)):
   for q in sh.get_parts(g[i].intersection(clip)):
    if q.geom_type!='Polygon' or not q.area:continue
    p=c.beginPath()
    for ring in [q.exterior,*q.interiors]:
     for k,(u,v)in enumerate(ring.coords):(p.moveTo if k==0 else p.lineTo)(X+(u-x)*54,Y+(v-y)*54)
     p.close()
    c.setFillColor(HexColor('#007F77' if names[i]==r['net'] else '#9CA9B2'));c.drawPath(p,stroke=0,fill=1,fillMode=0)
  c.setStrokeColor(HexColor('#E75B1E'))
  for k in [-1,1]:
   c.line(X+k*4,Y,X+k*10,Y);c.line(X,Y+k*4,X,Y+k*10)
  c.setFillColor(HexColor('#153047'));c.setFont('Helvetica-Bold',9)
  c.drawString(X-81,Y-95,f"{idx+1}    {r['layer']}    {r['net']}")
  c.setFont('Helvetica',8);c.drawString(X-81,Y-108,f"{x}, {-y} mm     {r['review']}")
 c.save()
