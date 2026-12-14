"""Compare measurements made by the same path and segment analyzers."""
import csv,json
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
def index(folder,file,keys):
 with open(folder+'/'+file+'.csv') as f:
  return {tuple(r[k] for k in keys.split()):r for r in csv.DictReader(f)}
items=[]
for a,b in [('J1201.A4','R1205.1'),('R1207.2','U201.38'),('R1206.1','U1201.3'),('C1203.1','U1201.6'),('C1409.1','U1401.8'),('U121.2','U123.5'),('R125.1','U123.1'),('C133.1','U123.5'),('R132.2','U123.1'),('L121.1','U121.8'),('C905.1','U903.8'),('C1406.1','U1401.8'),('D1001.1','J706.5'),('D1001.2','J706.6'),('J706.5','U1002.7'),('J706.6','U1002.6'),('C1006.1','U1002.3'),('C1006.1','U1002.5')]:
 r,s=[index(f,'paths','start end')[a,b] for f in ('start','review')]
 items.append([r['net'],a,b,'graph_mm',r['graph_mm'],s['graph_mm'],r['via_changes'],s['via_changes']])
for n,k in [('USB_HOST_VBUS','total_mm'),('5V_SW','total_mm'),('SD_CLK','outer_no_adj_GND_mm'),('LED_BLE_K','total_mm'),('LED_OIL_K','total_mm'),('CAN1_STB','inner_no_near_face_GND_mm')]:
 items.append([n,'','',k,*[index(f,'nets','net')[n,][k] for f in ('start','review')],'',''])
with open('review/delta.csv','w') as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('net from to statistic E4_mm E5_mm E4_transitions E5_transitions'.split())
 w.writerows(items)
c=Canvas('review/Changes.pdf',pagesize=(792,864),invariant=1)
c.setTitle('B3-E5 | Copper comparison')
ink='#153047';green='#007665';rust='#B54B1D'
def label(x,y,t,size=10,bold=False,color=ink):
 c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold' if bold else 'Helvetica',size);c.drawString(x,y,t)
label(34,826,'GR86    /    REV 2     +     BOARD REVIEW                                              B3-E5     /     ORDER HOLD',11,True,green)
label(34,788,'USB voltage sensing moved to the connector',25,True)
label(34,763,'Top projection of all layers at the same scale. Lines show the full nets, including branches. Dots mark pads and rings mark vias.')
for j,f in enumerate(['start','evidence']):
 d=json.load(open(f+'/board.json'));x=34+370*j
 label(x,729,['E4    /    Prior layout','E5    /    Revised layout'][j],15,True)
 box=json.load(open('tools/outline.json'))
 xmin,ymin=map(min,zip(*box));xmax,ymax=map(max,zip(*box))
 scale=min(336/(xmax-xmin),286/(ymax-ymin))
 def point(p):return (x+5+(p[0]-xmin)*scale,710-(p[1]-ymin)*scale)
 c.setStrokeColor(HexColor('#587282'));c.setLineWidth(.8)
 for a,b in zip(box,box[1:]+box[:1]):c.line(*point(a),*point(b))
 for p in d['p']:
  c.setFillColor(HexColor('#DCE4E5'));c.circle(*point(p['xy']),.93,0,1)
 for n,co in [('USB_HOST_VBUS',green),('USB_VBUS_VALID',rust)]:
  c.setStrokeColor(HexColor(co));c.setFillColor(HexColor(co));c.setLineWidth(1.45);c.setLineCap(1)
  for t in d['t']:
   if t['n']==n:c.line(*point(t['a']),*point(t['b']))
  for p in d['p']:
   if p['n']==n:c.circle(*point(p['xy']),2,0,1)
  c.setFillColor(HexColor('#FFFFFF'));c.setLineWidth(.8)
  for v in d['v']:
   if v['n']==n:c.circle(*point(v['xy']),1.7,1,1)
 for ref in ('U1201',):
  a,b=point(next(p['xy'] for p in d['p'] if p['ref']==ref and p['num']=='1'))
  label(a+8,b-15,ref,10,True)
 label(x,397,'VBUS     '+items[0][4+j]+' mm',12,True,green)
 label(x+143,397,'Valid     '+items[1][4+j]+' mm',12,True,rust)
label(34,360,'Selected pad-to-pad routes',16,True)
for x,v in zip([36,182,365,452,550,655],['NET','CONTACTS','E4  /  mm','E5  /  mm','CHANGE','VIAS  E4 > E5']):label(x,337,v,9,True,green)
for idx,(n,a,b,k,old,new,v,w) in enumerate(items[:13]):
 y=316-18*idx
 if idx%2==0:c.setFillColor(HexColor('#EFF4F5'));c.rect(32,y-4,722,17,0,1)
 for i,(x,t) in enumerate(zip([36,182,365,452,550,655],[n,a+'  to  '+b,old,new,'%+.3f'%(float(new)-float(old)),v+'  >  '+w])):
  label(x,y,t,10,i==3,rust if i==4 and float(new)>float(old) else ink)
label(34,69,'Interpretation',11,True,green)
label(34,51,'Distances include pad travel and estimated vertical spans. The graph excludes plane conduction. Via counts are layer changes.')
label(34,35,'The buffered valid line is now longer. Check both supply orders, plug bounce and reset with simultaneous card traffic.')
c.save()
