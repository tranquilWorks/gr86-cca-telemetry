"""Review views from the released candidate, no order authorization."""
import sys,csv,hashlib,re,json
from pathlib import Path
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
w=Path(sys.argv[1])
pcb=Path('cad/GR86_Rev1.kicad_pcb')
sha=hashlib.sha256(pcb.read_bytes()).hexdigest()
board=pcb.read_text()
model={}
for s in board.split('\n\t(footprint ')[1:]:
 ref=re.search(r'\(property "Reference" "(.*?)"',s)[1]
 m=re.findall(r'\(model "([^"]+)"',s)
 kind='missing' if not m else 'envelope' if 'ENVELOPE_' in m[0] else 'external' if 'KIPRJMOD' not in m[0] else 'local'
 model[ref]=[kind,*m]
with open('assembly/models.csv','w') as f:
 c=csv.writer(f);c.writerow(['reference','class','file']);c.writerows([[r,k,' '.join(paths)] for r,(k,*paths) in sorted(model.items())])
c=Canvas('E9-visual-review.pdf',pagesize=(960,720),invariant=1)
c.setTitle('GR86 B3-E9.8 | Engineering review')
def text(x,y,s,size=12,font='Helvetica',color='#163341'):
 c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,y,s)
def page(title,caption):
 text(34,687,'GR86     /     TELEMETRY                                      B3-E9.8   /     PROFILE 7     /     ENGINEERING HOLD',11,'Helvetica-Bold','#00706b')
 text(34,646,title,26,'Helvetica-Bold');text(34,620,caption)
 text(34,21,'ASC-R2D    /    CAD    '+sha[:20]+'    /    NOT FOR FABRICATION',10,'Courier')
 text(874,21,'%02d'%c.getPageNumber(),11,'Helvetica-Bold')
def picture(name):
 c.drawImage(str(w/(name+'.png')),35,49,890,553,preserveAspectRatio=True,mask='auto')
 c.showPage()
for side in ['top','bottom']:
 page('Assembly from the '+side,'KiCad render. Grey solids are envelopes. See models.csv for unavailable bodies. C407 is a rear manual installation, up to 12 mm high.')
 picture(side)
for side in ('Top','Bottom'):
 page(side+' placement map','Viewed from the component side. Dots mark pin landmarks. Green rings mark manual factory parts. U401 is owner fitted.')
 rows=list(csv.DictReader(open('assembly/contact-landmarks.csv')))
 manual={r['Designator'] for r in csv.DictReader(open('assembly/manual.csv'))}
 def xy(x,y):return (280+float(x)*5.5 if side=='Top' else 680-float(x)*5.5,533+float(y)*5.3)
 c.setLineWidth(.5)
 for r in rows:
  if r['side']!=side:continue
  ref=r['reference'];x,y=xy(r['center_x_mm'],r['center_y_mm']);a,b=xy(r['contact_x_mm'],r['contact_y_mm'])
  c.setStrokeColor(HexColor('#037069' if ref in manual else '#a7bbc2'));c.circle(x,y,6 if ref in manual else 2.4)
  c.line(x,y,a,b);c.setFillColor(HexColor('#bb460c'));c.circle(a,b,1.1,stroke=0,fill=1)
  text(x-6,y+2,ref,5,'Helvetica-Bold')
 if side=='Top':text(*xy(54.5,-9),'U401    OWNER',7,'Helvetica-Bold')
 text(40,63,'Check the native footprint, pin landmarks and polarity before approving any library rotation.',10)
 c.showPage()
page('C123 ground return','Front copper and plated drill detail. The via stays at (43.5671, 23.8107) mm. Dashed lines show the previous endpoints.')
d=json.load(open('delta.json'))
def xy(a):return 415+185*(a[0]-43.5671),350-185*(a[1]-23.8107)
for key,a,b,z,t in d['centered']:
 c.setStrokeColor(HexColor('#04837d'));c.setLineCap(1);c.setLineWidth(111);c.line(*xy(z),*xy(t))
for key,a,b,z,t in d['centered']:
 c.setStrokeColor(HexColor('#e08b4c'));c.setDash(5,3);c.setLineWidth(2);c.line(*xy(a),*xy(b));c.setDash()
c.setFillColor(HexColor('#ffffff'));c.circle(415,350,27.75,stroke=0,fill=1)
c.setStrokeColor(HexColor('#1b3543'));c.setLineWidth(1);c.line(400,350,430,350);c.line(415,335,415,365)
text(650,432,'0.600 mm copper width',14);text(650,403,'0.300 mm drill',14);text(650,374,'0.0429 mm initial offset',14);text(650,345,'0.0000 mm final offset',14,'Helvetica-Bold')
c.showPage()
for l in 'F.Cu In1.Cu In2.Cu In3.Cu In4.Cu B.Cu F.Mask B.Mask F.Silkscreen B.Silkscreen'.split():
 page(l+'   /   '+('Copper' if l.endswith('Cu') else 'Mask openings' if l.endswith('Mask') else 'Legend'),'Top projection including the board outline. Back layers are seen through the board. Use the assembly maps for the component-side view.')
 picture(l)
page('U153   /   unused PG return','Bottom copper through the board. The exposed pad remains grounded. Local dimensions in mm.')
a,b,layer,width,net=d['pg153']
assert layer=='B.Cu' and net=='GND' and a==[80.05,-4] and b==[79.1,-4]
def point(x,y):return 255+180*(x-b[0]),418-180*(y-b[1])
for x,y,dx,dy,col in [(79.1,-3.5,.84,2.4,'#085e61'),(80.05,-4,.50,.25,'#085e61')]:
 c.setFillColor(HexColor(col));c.roundRect(*point(x-dx/2,y+dy/2),180*dx,180*dy,7,fill=1,stroke=0)
c.setStrokeColor(HexColor('#13a590'));c.setLineWidth(180*width);c.line(*point(*a),*point(*b))
text(215,310,'11   GND',15,'Helvetica-Bold','#ffffff')
text(417,412,'7   PG',13,'Helvetica-Bold','#ffffff')
for i,line in enumerate(['0.160 mm wide   /   0.950 mm long','Pad 7 at (80.05, -4.00)','End inside pad 11 at (79.10, -4.00)','U152 pad 7 still drives 3V3_ENABLE','One reviewed ERC exception on GND','TPS22953-Q1   /   section 9.3.3']):
 text(533,475-i*39,line,14,'Helvetica-Bold' if i==0 else 'Helvetica')
text(40,63,'Detail diagram. See B.Cu, mask and paste for surrounding geometry. No paste or drill change.')
c.showPage()
from gerbonara import GerberFile
import shapely as sh
sys.path.insert(0,str(Path('../../reviews/ASC-R2D-B3-E6-engineering/tools').resolve()))
from cam_geometry import object_shape
for l,ext in [('F.Paste','gtp'),('B.Paste','gbp')]:
 page(l+'   /   factory apertures','Top projection from the factory stencil copy. Owner U401 is excluded. Verify stencil compensation with the assembler.')
 c.setFillColor(HexColor('#00706b'))
 film=GerberFile.open(next((w/'films').glob('*.'+ext)))
 for obj in film.objects:
  assert obj.polarity_dark
  for poly in sh.get_parts(object_shape(obj)):
   path=c.beginPath()
   for ring in [poly.exterior,*poly.interiors]:
    for i,(x,y) in enumerate(ring.coords):
     (path.lineTo if i else path.moveTo)(230+5.2*x,516+5.2*y)
    path.close()
   c.drawPath(path,fill=1,stroke=0)
 c.showPage()
page('Drill map   /   top projection','Copper plated in teal. Non-plated in orange. Locations from the same absolute Excellon files used in electrical comparison.')
for suffix,color in [('PTH','#00706b'),('NPTH','#ba561b')]:
 rows=(w/'films'/('GR86_Rev1-'+suffix+'.drl')).read_text().splitlines()
 diam={}
 total=0
 for line in rows:
  if re.fullmatch(r'T\d+C[.\d]+',line):
   tool,size=line.split('C')
   diam[tool]=float(size)
  elif line in diam:dia=diam[line]
  elif line.startswith('X'):
   points=[(230+5.2*float(x),516+5.2*float(y)) for x,y in re.findall(r'X([.\d-]+)Y([.\d-]+)',line)]
   if "G85" in line:
    assert len(points)==2
    c.setLineWidth(dia*5.2);c.setLineCap(1);c.setStrokeColor(HexColor(color));c.line(*points[0],*points[1])
   else:assert len(points)==1,line
   c.setFillColor(HexColor(color));c.circle(*points[0],dia*2.6,fill=1,stroke=0)
   total+=1
 if suffix=='PTH':assert total==860
 text(40,100 if suffix=='PTH' else 80,suffix+'   '+str(total),12,'Helvetica-Bold',color)
c.showPage()
page('Calibration contacts   /   top side','Enlarged plan views in native board coordinates. Dimensions in mm. The red circle includes registration and tilt.')
targets=list(csv.DictReader(open('checks/07b/targets.csv')))
for i,(r,length,height,old,gap) in enumerate([('R1401',1.55,.95,.8,.85),('R1403',1.60,1.20,.9,1.0)]):
 x,y,k=250+i*455,424,101
 text(x-190,570,r,18,'Helvetica-Bold')
 text(x-190,545,'Outward extension   +%.2f per side'%(1.2-old))
 for sign in (-1,1):
  start=x+sign*gap*k/2
  for span,color in ((1.20,'#00706b'),(old,'#abbeca')):
   c.setFillColor(HexColor(color))
   c.roundRect(start-(span*k if sign<0 else 0),y-height*k/2,span*k,height*k,.20*k if i==0 else 0,stroke=0,fill=1)
 c.setFillColor(HexColor('#203949'))
 c.rect(x-length*k/2,y-.40*k,length*k,.80*k,fill=1,stroke=0)
 text(x-18,y-4,r,12,'Helvetica-Bold','#ffffff')
 for j,a in enumerate(sorted((a for a in targets if a['ref']==r),key=lambda a:float(a['x_mm']))):
  at=x+(float(a['x_mm'])-[38.95,42.70][i])*k
  c.setStrokeColor(HexColor('#b42e25'));c.setLineWidth(1.5)
  c.circle(at,y,k*.06746,stroke=1,fill=0)
  old_at=x+(-1 if j==0 else 1)*k*[1.325,1.375][i]
  c.setStrokeColor(HexColor('#916214'));c.setDash(3,2)
  c.circle(old_at,y,k*.224445,stroke=1,fill=0)
  c.setDash()
  c.setFillColor(HexColor('#b42e25'));c.circle(at,y,k*.03,stroke=0,fill=1)
  text(at-8,y+77,'P'+a['pad'],12,'Helvetica-Bold')
  text(x-191,316-j*22,'P'+a['pad']+'  '+a['net'].ljust(14)+'   X %7.3f   Y %7.3f'%(float(a['x_mm']),float(a['y_mm'])),12,'Courier')
 text(x-191,253,'Tip reserve    %.5f    /    after mask allowance    %.5f'%(float(a['tip_margin_mm']),float(a['mask_etch_margin_mm'])),12,'Helvetica-Bold')
 text(x-191,229,'Paste clearance    %.5f    /    min shank    %.5f'%(float(a['paste_margin_mm']),min(float(t['shank_margin_mm']) for t in targets if t['ref']==r)),12,'Helvetica')
for i,(label,color) in enumerate([('Copper extension','#00706b'),('Original stencil','#abbeca'),('Body','#203949'),('Probe tip','#b42e25')]):
 c.setFillColor(HexColor(color));c.rect(60+210*i,183,14,14,stroke=0,fill=1)
 text(82+210*i,185,label)
text(60,137,'F98 fixture trial    /    dashed circles show the original large probes',14,'Helvetica-Bold')
text(60,112,'Probe from above with the cover removed. Check the actual R1403 body, support and solder fillet after reflow.')
text(60,90,'Tip R0.030, total radial error 0.020, stroke 0.50 max, tilt 2° max, shank R0.20 max. Verify force and repeat contact.')
text(60,68,'Use the shunts only on an isolated, guarded bench. Do not parallel-drive the excitation rail.')
c.showPage()
c.save()
