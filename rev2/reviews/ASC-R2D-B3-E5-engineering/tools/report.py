"""Make the one-page failure report from checked data."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
import csv,json
s=json.load(open('evidence/power.json'))
rows=list(csv.DictReader(open('review/solver-summary.csv')))
assert s['failed']==int(rows[0]['misses'])==4734 and int(rows[1]['misses'])==2242
c=Canvas('Power-review.pdf',pagesize=(612,792),invariant=1)
c.setTitle('GR86 R2D B3-E5 / 5 V design hold')
ink='#143248';red='#AB391F';gray='#526A7B';teal='#006B68'
def label(x,y,t,size=10,b=False,color=ink):
 c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold'if b else 'Helvetica',size)
 assert c.stringWidth(t,'Helvetica-Bold'if b else 'Helvetica',size)+x<599,t
 c.drawString(x,y,t)
def box(x,y,w,h,color):
 c.setFillColor(HexColor(color));c.rect(x,y,w,h,0,1)
label(36,750,'GR86     /     REV 2     /     B3-E5                                          P02 REOPENED     /     HOLD',11,True,red)
label(36,706,'The 5 V design fails its simulation limits',24,True)
label(36,680,'The earlier model created current after the inductor reached zero. Two fixes reproduce the failure.')
label(36,663,'No physical board measurements are available. Do not release the BOM or fabrication files.')
label(36,617,'Required cases',16,True)
for i,r in enumerate(rows[:2]):
 y=580-49*i
 label(36,y,['Fitted network','Rejected trial'][i],11,True)
 box(168,y-2,280,12,'#DFE7EA');box(168,y-2,280*int(r['misses'])/int(r['cases']),12,red)
 label(460,y,f"{int(r['misses']):,} / 13,632 failed",10,True,red)
label(36,496,'Both networks rejected 32 deliberately bad controls. Those cases are excluded from the bars.',10,False,gray)
label(36,457,'Where the fitted network failed',16,True)
for i,(name,count) in enumerate(s['breakdown'].items()):
 x=36+290*(i//3);y=428-23*(i%3)
 label(x,y,f'{count:,}',11,True,red)
 label(x+49,y,name[0].upper()+name[1:],10)
label(36,339,'Worst observed values in the model',16,True)
for j,(title,low,high,rip,period) in enumerate([['NETWORK','LOW','HIGH','FB RIPPLE','PERIOD'],['Target','>= 4.900 V','<= 5.100 V','>= 13 mV','>= 1 us + guard']]+[[name,*[f"{float(r[k]):.5f} V"for k in ['guarded_low_V','guarded_high_V']],f"{float(r['ripple_min_mV']):.3f} mV",f"{float(r['shortest_ns']):.1f} ns"]for name,r in zip(['Fitted','Trial'],rows)]):
 y=308-25*j
 if j%2:box(31,y-7,545,22,'#EFF4F5')
 for x,t in zip([36,142,247,353,463],[title,low,high,rip,period]):label(x,y,t,10,j==0,teal if not j else ink)
label(36,203,'Rail values include a 0.5 mV allowance per edge. Ripple includes a 1 mV guard in the target.',10,False,gray)
label(36,164,'Decision',16,True)
label(36,138,'Keep the original BOM on hold. The alternate R124, C125 and C126 values also fail.')
label(36,119,'Requalify the regulator and feedback design before releasing a prototype. Correlate FB, SW, TP122')
label(36,103,'and both reservoir branch currents on an instrumented fixture. Check light load and load release.')
label(36,52,'Sources     /     evidence/power.json     +     review/solver-summary.csv     +     review/dem.csv',10,True,teal)
c.save()
