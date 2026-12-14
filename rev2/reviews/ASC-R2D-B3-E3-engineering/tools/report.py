"""Generate the one-page numerical handoff from the logged runs."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from pathlib import Path
import hashlib,csv
def load(p):return list(csv.DictReader(open(p+'.csv')))
a=[q for q in load('results/fullFinal') if q['expected']=='True']
assert len(a)==13632
c=Canvas('Power-review.pdf',pagesize=(612,792),invariant=1)
navy='#122E40';green='#006D63';red='#AD4329';gray='#DDE7EA'
def text(x,y,s,size=10,color=navy,bold=False):
 c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold' if bold else 'Helvetica',size);c.drawString(x,y,s)
def box(x,y,w,h,col):
 c.setFillColor(HexColor(col));c.rect(x,y,w,h,fill=1,stroke=0)
box(0,700,612,92,navy)
text(34,759,'GR86     /     R2D     /     B3-E3                                      ENGINEERING HOLD',11,'#FFFFFF',True)
text(34,719,'Power verification',24,'#FFFFFF',True)
text(34,672,'01     Restart after a voltage dip',15,green,True)
text(34,652,'Falling from 13.5 V to 10.25 V at 0.99 A with 0.25 ohm loop resistance. Simulated converter enable.',10)
text(34,636,'The shaded interval must have no transitions. The source returns to 13.5 V at 215 ms.',10)
x=lambda t:104+(t-100)*2.42
box(x(185),513,x(215)-x(185),100,'#E1F1EA')
for t in (100,115,150,185,215,250,290):
 box(x(t),513,.6,100,gray);text(x(t)-7,498,str(t),8)
text(572,498,'ms',8)
for tag,col,y in [('10',red,570),('4.7',green,522)]:
 text(34,y+9,tag+' nF',11,col,True)
 r=load('results/start'+tag)
 c.setStrokeColor(HexColor(col));c.setLineWidth(1.7);p=c.beginPath();first=True;prior=None
 for v in r:
  t=float(v['s'])*1000
  if 100<=t<=290:
   state=float(v['enable'])>.5
   if first:p.moveTo(x(t),y+26*state);first=False
   if state!=prior and prior is not None:p.lineTo(x(t),y+26*prior);p.lineTo(x(t),y+26*state)
   prior=state
 p.lineTo(x(290),y+26*prior);c.drawPath(p)
text(34,476,'C102 at 4.7 nF moved shutdown from 201.3 ms to 156.2 ms. Both runs restarted once.',10,navy,True)
text(34,459,'Modeled startup peak rose from 0.60 A to 0.94 A across the tested pull-up and load combinations.',10)
text(34,421,'02     Regulated 5 V output',15,green,True)
text(34,401,'The original circuit missed 335 cases. The final circuit passed all 13,632 required cases and rejected',10)
text(34,387,'all 32 deliberate faults. The following values are the worst observations across the required cases.',10)
for i,cols in enumerate([('Quantity','Screen','Measured in model','Case / CSV line'),('Rail minimum','4.9005 V or higher','lower_mV',''),('Rail maximum','5.0995 V or lower','upper_mV',''),('FB ripple','13 mV or higher','ripple_mV',''),('Switch period','1 us + time guard','short_ns','')]):
 y=357-i*24
 box(34,y-6,544,23,navy if not i else '#EFF4F5' if i%2 else '#FFFFFF')
 if i:
  k=cols[2];row=min(a,key=lambda r:float(r[k]));v=float(row[k])
  cols=(*cols[:2],['',f'{4.9+v/1000:.6f} V',f'{5.1-v/1000:.6f} V',f'{v:.3f} mV',f'{v:.1f} ns'][i],row['suite']+' '+row['line']+' '+row['corner'])
 for x1,s in zip((42,172,313,452),cols):text(x1,y,s,9,navy if i else '#FFFFFF',not i)
text(34,226,'03     Before releasing a build',15,green,True)
for i,s in enumerate(['Verify the restart threshold, current and gate stress on the real loom. Check UV pin loading and leakage.',
 'Measure both capacitor branch currents. The single-branch fault test exposed 15 failures in 478 cases.',
 'Repeat the rail and ripple measurements with uncertainty included. Check hot operation and switching noise.',
 'Confirm the rear-can clearance, placement rotations, fabrication margins and written material allocation.',
 'All 35 physical checks remain open. This review includes no measured hardware waveforms.']):
 text(34,203-i*19,s,9.6)
box(34,83,544,1,gray)
text(34,62,'PCB SHA-256     '+hashlib.sha256(Path('cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest(),8)
text(34,42,'Baseline only. Extended study had a ripple miss. See Engineering.md before use. Order hold.',9,red,True)
c.showPage();c.save()
