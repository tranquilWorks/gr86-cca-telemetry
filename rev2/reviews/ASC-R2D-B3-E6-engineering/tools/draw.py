"""Assembly-side locator sheets, dimensions in mm on 1:1 pages."""
import json,csv,math,hashlib
from pathlib import Path
from collections import Counter
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
b=json.load(open('evidence/board.json'));fp=b['fp'];outline=json.load(open('tools/outline.json'))
pos={r['reference']:r for r in csv.DictReader(open('evidence/placement-datums.csv'))}
assert len(pos)==321
dnp={r for r in fp if fp[r]['dnp']}
assert len(dnp)==47
manual=set('F1 J701 J702 J703 J704 J706 J202 J203'.split())
navy='#153348';teal='#04675C';red='#AF3729';purple='#66429C';pale='#DAE7EB';orange='#BA5606'
identity=hashlib.sha256(Path('cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()[:12]
rows=[]
for side,l in [('top',0),('bottom',3)]:
 refs=sorted(r for r in set(pos)|dnp|{'U401'} if fp[r]['l']==l)
 c=Canvas('cam/drawings/assembly-'+side+'.pdf',invariant=1)
 c.setTitle('Rev 2  /  '+side+'  /  Engineering review')
 for scale in [5,1]:
  W,H=(841*mm,594*mm) if scale==5 else (297*mm,210*mm)
  c.setPageSize((W,H))
  def pt(q):
   x,y=q
   a=W/2+(x-43)*scale*mm*(1 if l==0 else -1);b=H/2-(y-39.5)*scale*mm
   assert 9*mm<a<W-9*mm and 27*mm<b<H-27*mm,(side,q,a,b)
   return a,b
  def line(a,b,color,w):
   c.setStrokeColor(HexColor(color));c.setLineWidth(w);c.line(*a,*b)
  def poly(vertices,stroke,fill=None,width=.45):
   path=c.beginPath()
   for i,v in enumerate(vertices):(path.lineTo if i else path.moveTo)(*pt(v))
   path.close()
   c.setStrokeColor(HexColor(stroke));c.setLineWidth(width)
   if fill:c.setFillColor(HexColor(fill))
   c.drawPath(path,stroke=1,fill=int(bool(fill)))
  def text(x,y,s,size,col=navy,font='Helvetica-Bold'):
   assert (x>5 and x+stringWidth(s,font,size)<W-5 and size*.3<y<H-size)
   c.setFillColor(HexColor(col));c.setFont(font,size);c.drawString(x,y,s)
  title=24 if scale==5 else 14
  text(10*mm,H-13*mm,'GR86    /    REV 2     +     '+side.upper()+' ASSEMBLY     /     '+str(scale)+':1',title)
  text(10*mm,H-20*mm,('Looking at top     +X right' if l==0 else 'Looking at bottom     +X left     /     rear reflected once')+'     +Y up     /     Cross marks CPL origin     /     '+str(len(refs))+' sites',title*.6,teal)
  text(W-(159 if scale==5 else 76)*mm,H-13*mm,'HOLD    /    ENGINEERING REVIEW',title*.82,red)
  text(W-(159 if scale==5 else 76)*mm,H-20*mm,'Board SHA-256    '+identity,title*.6)
  line((10*mm,H-23*mm),(W-10*mm,H-23*mm),navy,.8)
  poly(outline,navy,'#F5F9FA',1.4)
  for p in b['p']:
   r=p['ref']
   if l not in p['l']:continue
   for v in p['poly']:
    if len(v)>2:poly(v,'#819AA6',pale if r in refs else '#FFFFFF',.3)
  for r in refs:
   for v in fp[r]['court']:
    if len(v)>2:poly(v,red if r in dnp else teal if r in manual else purple if r=='U401' else '#7893A4',width=.65 if scale==5 else .35)
  for q1,q2 in [((-1,0),(1,0)),((0,-1),(0,1))]:line(pt(q1),pt(q2),navy,1)
  blockers=[];marks={}
  for r in refs:
   x,y=pt(fp[r]['xy'])
   blockers.append((x-2,y-2,x+2,y+2))
   if r in dnp:
    a=scale*1.4
    for i in [1,-1]:line((x-a,y-i*a),(x+a,y+i*a),red,1.2)
   else:
    if r=='U401':q=next(p['xy'] for p in b['p'] if p['ref']==r and p['num']=='1')
    else:
     t=pos[r];assert t['side'].lower()==side
     q=(float(t['contact_x_mm']),-float(t['contact_y_mm']))
    x,y=pt(q);marks[r]=(x,y)
    blockers.append((x-4,y-4,x+4,y+4))
  if scale==5:
   def free(a,b,c,d):
    return a>10*mm and c<W-10*mm and b>25*mm and d<H-25*mm and all(x>=c or u<=a or y>=d or v<=b for x,y,u,v in blockers)
   labels=[]
   for r in refs:
    x,y=pt(fp[r]['xy']);size=9.5;w=stringWidth(r,'Helvetica-Bold',size)/2+2;h=6
    def candidates():
     for k in range(1,32):
      for i in range(16):
       j=(i//2+1)*(-1 if i%2 else 1)
       a=math.pi*j/8
       yield x+(w+4*k)*math.cos(a),y+(h+4*k)*math.sin(a)
    u,v=next((u,v) for u,v in candidates() if free(u-w-1,v-h-1,u+w+1,v+h+1))
    blockers.append((u-w-1,v-h-1,u+w+1,v+h+1))
    col=red if r in dnp else teal if r in manual else purple if r=='U401' else orange if r=='J1201' else navy
    line((x,y),(u,v),col,.65)
    c.setFillColor(HexColor(col));c.circle(x,y,1.25,fill=1,stroke=0)
    labels.append((u,v,w,r,col))
    rows.append([side,r,'DNP' if r in dnp else 'OWNER' if r=='U401' else 'TH' if r in manual else 'MIXED' if r=='J1201' else 'SMT',pos.get(r,{}).get('contact','1' if r=='U401' else ''),round(x,2),round(y,2),round(u-w,2),round(v-h,2),round(u+w,2),round(v+h,2)])
   for u,v,w,r,col in labels:
    c.setFillColor(HexColor('#FFFFFF'));c.rect(u-w,v-h,w*2,h*2,stroke=0,fill=1)
    text(u-w+2,v-3.1,r,size,col)
  for x,y in marks.values():
   c.setFillColor(HexColor(orange));c.circle(x,y,2.65 if scale==5 else .82,stroke=0,fill=1)
  line((10*mm,23*mm),(W-10*mm,23*mm),navy,.8)
  text(10*mm,16*mm,'Orange dot = contact datum in placement table   /   U401 pin 1     +     Red X = omit     +     Green = hand fit     +     Violet = owner     +     J1201 mixed',title*.6)
  text(10*mm,10*mm,'Courtyards and lands only. Verify keys, tab, antenna and polarity against package drawings.   '+('See page 2 for true size.' if scale==5 else 'Print 100% and check bar.'),title*.56)
  line((W-37*mm,13*mm),(W-17*mm,13*mm),navy,1.8)
  text(W-35*mm,15*mm,'20 mm',10)
  c.showPage()
 c.save()
assert len(rows)==369==len(set(r[1] for r in rows))
with open('evidence/labels.csv','w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow('side reference process datum anchor_x_pt anchor_y_pt left_pt bottom_pt right_pt top_pt'.split());w.writerows(rows)
print(Counter(r[2] for r in rows))

