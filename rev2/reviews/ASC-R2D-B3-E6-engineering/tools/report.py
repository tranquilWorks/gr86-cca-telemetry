"""Generate the power evidence overview from the case tables."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from pathlib import Path
import csv,json
def read(p):return list(csv.DictReader(open(p+'.csv')))
s=json.load(open('evidence/power.json'))
rows=read('review/case-comparison')
c=Canvas('Power-review.pdf',pagesize=(612,792),invariant=1)
c.setTitle('GR86 | E6 regulator qualification')
ink='#142F40';teal='#006A66';orange='#AF3916'
def line(x,y,t,sz=10,b=False,col=ink):
 face='Helvetica-Bold'if b else 'Helvetica'
 assert x+c.stringWidth(t,face,sz)<594,t
 c.setFont(face,sz);c.setFillColor(HexColor(col));c.drawString(x,y,t)
def box(x,y,w,h,col):
 c.setFillColor(HexColor(col));c.rect(x,y,w,h,stroke=0,fill=1)
line(40,748,'GR86     /     H2     /     REV 2      +      B3-E6',11,True,teal)
line(465,748,'ORDER HOLD',11,True,orange)
line(40,699,'5 V regulator verification',27,True)
line(40,671,'Every required case passes with the revised feedback circuit.',13,True)
line(40,648,'The narrowest modeled upper margin is 4.6 mV. Hardware correlation remains open.')
line(40,600,'Required cases outside specification',14,True)
for j,(k,name) in enumerate([('E5','E5 baseline'),('first_trial','Trial 1'),('second_trial','Trial 2'),('E6','E6 native')]):
 n=sum(i[k]=='False'for i in rows);y=565-j*27
 line(40,y,name,10,True)
 box(130,y-1,305,10,'#E6EDEF')
 if n:box(130,y-1,305*n/4734,10,orange)
 line(451,y,f'{n:,}  /  {len(rows):,}',11,True,teal if not n else ink)
line(40,447,'All 32 deliberate hard-connection faults were rejected. The issued thresholds are unchanged.')
line(40,401,'Guarded voltage envelope',14,True)
x=lambda v:134+(v-4.9)*2080
for v in [4.90,4.95,5,5.05,5.1]:
 box(x(v),280,.7,87,'#ABBDC3');line(x(v)-12,373,f'{v:.2f}',9)
for j,(name,lo,hi) in enumerate([('Issued',s['guarded_low_V'],s['guarded_high_V']),('Timing',s['all_phase_guarded_min_V'],s['all_phase_guarded_max_V']),('Split bank',min(float(i['low_V'])for i in read('results/asymmetric')),max(float(i['high_V'])for i in read('results/asymmetric')))]):
 y=345-30*j;line(40,y,name,10,True)
 box(x(lo),y-3,x(hi)-x(lo),15,teal)
 line(x(lo)+6,y,f'{lo:.5f} V',9,True,'#FFFFFF');line(x(hi)-53,y,f'{hi:.5f} V',9,True,'#FFFFFF')
line(40,247,'2,132 timing and solver checks. 448 separate branch checks. Rail allowance of 0.5 mV per side.')
line(40,205,'What the voltage test leaves open',14,True)
for j,t in enumerate(['Current limiting occurred in 4,152 cases. Measure pulse behavior and winding temperature.',
'The 105 C ambient sensitivity exceeds the device ceiling in nine trials. Verify enclosure losses.',
'Capture FB, SW, coil current and both output branches with calibrated probes at FA26.',
'Verify restart, sensor validity and durable card writes using the intended loom and firmware.']):
 line(40,177-18*j,t)
line(40,59,'EVIDENCE     /     Power.md      +      review/case-comparison.csv      +      review/solver-summary.csv',9,True,teal)
c.save()
