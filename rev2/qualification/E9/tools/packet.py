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
c.setTitle('GR86 B3-E9 | Engineering review')
def text(x,y,s,size=12,font='Helvetica',color='#163341'):
 c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,y,s)
def page(title,caption):
 text(34,687,'GR86     /     TELEMETRY                                      B3-E9     /     PROFILE 7     /     ENGINEERING HOLD',11,'Helvetica-Bold','#00706b')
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
c.save()
