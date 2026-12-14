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
for n,k in [('USB_HOST_VBUS','total_mm'),('5V_SW','total_mm'),('SD_CLK','outer_no_adj_GND_mm'),('5V_SHUNT_ANODE','total_mm'),('5V_SOURCE','total_mm'),('CAN1_STB','inner_no_near_face_GND_mm')]:
 items.append([n,'','',k,*[index(f,'nets','net')[n,][k] for f in ('start','review')],'',''])
with open('review/delta.csv','w') as h:
 w=csv.writer(h,lineterminator='\n')
 w.writerow('net from to statistic E5_mm E6_mm E5_transitions E6_transitions'.split())
 w.writerows(items)
c=Canvas('review/Changes.pdf',pagesize=(792,864),invariant=1)
c.setTitle('B3-E6 | Copper comparison')
ink='#153047';green='#007665';rust='#B54B1D'
def label(x,y,t,size=10,bold=False,color=ink):
 c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold' if bold else 'Helvetica',size);c.drawString(x,y,t)
label(34,826,'GR86    /    REV 2     +     BOARD REVIEW                                              B3-E6     /     ORDER HOLD',11,True,green)
label(34,788,'Regulator feedback and shunt bias',25,True)
label(34,763,'Top projection of both faces. Back tracks are dashed. Pads and barrels are marked at their centers. Plane fills are omitted.')
for j,f in enumerate(['start','evidence']):
 d=json.load(open(f+'/board.json'));x=34+370*j
 label(x,729,['E5    /    Ground return','E6    /    Output return'][j],15,True)
 c.saveState()
 clip=c.beginPath();clip.rect(x,432,344,275);c.clipPath(clip,stroke=0)
 c.setFillColor(HexColor('#EDF4F7'));c.rect(x,432,344,275,0,1)
 def point(p):return (x+(p[0]-46)*27,704-(p[1]-26)*27)
 codes={'5V_SOURCE':green,'5V_SHUNT_ANODE':rust,'5V_FB':'#4347AD'}
 for t in d['t']:
  if t['l'] not in [0,3]:continue
  c.setStrokeColor(HexColor(codes.get(t['n'],'#B6C6CC')));c.setLineWidth(3)
  c.setDash([4,3] if t['l']==3 else [])
  c.line(*point(t['a']),*point(t['b']))
 c.setDash([])
 for p in d['p']+d['v']:
  c.setFillColor(HexColor(codes.get(p['n'],'#BAC5CA')))
  c.circle(*point(p['xy']),5,0,1)
  if 'ref' not in p:c.setFillColor(HexColor('#FFFFFF'));c.circle(*point(p['xy']),2,0,1)
 for ref in ['R123','R122','U122','R137','C125']:
  if ref not in d['fp']:continue
  X,Y=point(d['fp'][ref]['xy'])
  c.setFillColor(HexColor('#FFFFFF'));c.rect(X-15,Y+8,32,12,0,1);label(X-13,Y+10,ref,9,True)
 c.restoreState()
 label(x,412,'5V_SOURCE',10,True,green);label(x+90,412,'5V_SHUNT_ANODE',10,True,rust);label(x+210,412,'5V_FB',10,True,'#4347AD')
label(34,369,'Unchanged routes checked against the previous layout',14,True)
for x,v in zip([36,182,365,452,550,655],['NET','CONTACTS','E5  /  mm','E6  /  mm','CHANGE','VIAS  E5 > E6']):label(x,337,v,9,True,green)
for idx,(n,a,b,k,old,new,v,w) in enumerate(items[:13]):
 y=316-18*idx
 if idx%2==0:c.setFillColor(HexColor('#EFF4F5'));c.rect(32,y-4,722,17,0,1)
 for i,(x,t) in enumerate(zip([36,182,365,452,550,655],[n,a+'  to  '+b,old,new,'%+.3f'%(float(new)-float(old)),v+'  >  '+w])):
  label(x,y,t,10,i==3,rust if i==4 and float(new)>float(old) else ink)
label(34,69,'Interpretation',11,True,green)
label(34,51,'Distances include pad travel and estimated vertical spans. The graph excludes plane conduction. Via counts are layer changes.')
label(34,35,'E6 adds R137 on the back. R123 pad 2 now joins the regulator output. See delta.csv and film-delta.csv for all comparisons.')
c.save()
