"""A4 bench insert from the E6 board, with independent XML pad checks."""
import sys,csv,json,math
from pathlib import Path
import xml.etree.ElementTree as ET
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
base=Path(sys.argv[1])
def read(name):
 with open(base/(name+'.csv')) as f:return list(csv.DictReader(f))
board=json.loads((base/'evidence/board.json').read_text())
pad={(p['ref'],p['num']):p for p in board['p']if p['num']}
xml={(p.get('ref'),p.get('pin')):n.get('name') for n in ET.parse(base/'evidence/native.xml').findall('nets/net') for p in n.findall('node')}
index={q['reference']:q for q in read('qualification/location-index')}
def check(k,i):
 p=pad[k,str(i)]
 assert p['n']==xml[k,str(i)]
 return p
c=Canvas('results/Service-insert.pdf',pagesize=(595,842),invariant=1)
c.setTitle('GR86  /  E6  /  Inspection and measurement')
ink='#162E44';teal='#00695B';red='#A43E1E';muted='#415364'
def t(x,y,s,sz=10,b=False,color=ink):
 font='Helvetica-Bold'if b else 'Helvetica'
 assert x+c.stringWidth(s,font,sz)<575,(s,x)
 c.setFont(font,sz);c.setFillColor(HexColor(color));c.drawString(x,y,s)
def line(x,y,u,v,col=teal,w=1):
 c.setLineWidth(w);c.setStrokeColor(HexColor(col));c.line(x,y,u,v)
def title(num,name,sub):
 t(32,803,'GR86    /    B3-E6     +     H2',11,True,teal);t(448,803,'REVIEW    /    '+num,10,True,red)
 t(32,764,name,23,True);t(32,741,sub,10,False,muted)
def end():
 line(32,47,32+50*72/25.4,47,ink,1)
 for x in (32,32+50*72/25.4):line(x,44,x,50,ink)
 t(185,43,'50 mm at 100% A4',9);t(377,43,'Check identity before connection',9,True,red);c.showPage()
def stripe(y,i):
 if i%2==0:c.setFillColor(HexColor('#EEF4F5'));c.rect(30,y-6,533,22,0,1)
title('01','Polarity and fuse map','Look through the front of the PCB. Coordinates in mm, +X right and +Y down. K means cathode.')
parts=['F101','C162','C206','C131','C136','C507','D401','D601','D605','D606','D607','D608','D609','D610']
for x,tit in zip([36,90,149,231,325,443],['Part','Cell','Pad 1','X / Y','Pad 2','X / Y']):t(x,706,tit,10,True,teal)
for j,k in enumerate(parts):
 p,q=check(k,1),check(k,2);y=677-26*j;stripe(y,j)
 if k[0]=='D':
  assert p['n']=='GND' or p['n'].endswith('_K')
  assert q['n'].endswith('_A')
  roles=('K','Anode')
 elif k[0]=='C':
  assert p['n']in ['5V_SOURCE','OIL_5V','3V3_VIN','3V3_BULK_DAMPED']
  roles=('Positive','Negative')
 else:
  assert (p['n'],q['n'])==('RAW_12V','FUSED_12V')
  roles=('Supply','Fused out')
 def xy(p):return ' / '.join('%g'%round(n,4) for n in p['xy'])
 for x,v in zip([36,90,149,231,325,443],[k,index[k]['side'][0]+' '+index[k]['grid'],roles[0],xy(p),roles[1],xy(q)]):t(x,y,v,9.5,x==36)
t(32,295,'F1 is the main header. F101 is the fuse.',13,True)
for j,s in enumerate(['F1 pin 3 feeds F101 pad 1. F1 pins 1 and 2 are returns. Verify with power isolated.',
 'The five polymer capacitors use pad 1 positive. Rear cells use the mirrored service grid.',
 'C131 and C136 negative pads have separate damping paths. Never bridge them to ground.',
 'All eight indicators use green APT1608SGC LEDs. Verify the actual cathode mark against pad 1.',
 'D401  Search      D601  Power      D605  System      D606  GPS      D607  Fix',
 'D608  CAN          D609  BLE          D610  Oil',
 'Check resistor R137 on the back and the new R123 output return before initial power.']):
 t(32,261-j*24,s,10,j==2,red if j==2 else ink)
end()
title('02','Connector inspection','Loose receptacle, mating face toward you. Circuit 1 is lower left. Keep the same top edge when turning.')
cav=read('qualification/cavities')
for j,(k,name) in enumerate(zip(['F1','J701','J702','J703','J704','J705','J706'],['Main','Oil','Aux 1','Aux 2','Aux 3','Display DNP','Flex'])):
 data=[q for q in cav if q['board']==k];N=len(data)//2
 y=685-80*j
 t(32,y,k+'   '+name,11,True,teal if k!='J705'else red);t(32,y-17,data[0]['housing'],10)
 for a,field,heading in [(165,'mating_column','Mating'),(374,'wire_column','Wire entry')]:
  t(a,y+10,heading,9,True)
  for r in data:
   i=int(r['pin']);p=check(k,i);assert p['n']==r['net']
   assert int(r['mating_column'])+int(r['wire_column'])==N+1
   assert int(r['mating_column'])==(i-1)%N+1 and (r['row']=='lower')==(i<=N)
   X=a+26*(int(r[field])-1);Y=y-39+22*(i>N)
   fill=teal if i==1 else '#E1E9ED' if 'unconnected-'in r['net'] or k=='J705' else ink
   c.setFillColor(HexColor(fill));c.rect(X,Y,24,20,0,1)
   t(X+6,Y+6,str(i),10,True,ink if fill=='#E1E9ED'else '#FFFFFF')
for j,s in enumerate(['F1     1/2 return, 3 supply, 4 ignition, 5 CAN L, 6 CAN H. Leave 7 through 12 empty.',
 'J701 to J704     1 excitation, 2 return, 3 signal, 4 unused. Leave the J705 position empty.',
 'J706     2 return, 3 raw input, 5 CAN2 H, 6 CAN2 L. Leave 1, 4, 7 and 8 empty.',
 'Use molded numbers and the matching key. These diagrams omit the latch and cavity shapes.',
 'Reject an unverified harness. Check continuity end to end before connecting the vehicle.']):
 t(32,146-17*j,s,9.5,j==4,red if j==4 else ink)
end()
title('03','Voltage and restart timing','FA24 and FA30    /    Engineering test example only. No observed hardware performance is shown.')
for j,(a,b) in enumerate([('Battery +','Battery return'),('F1.3','F1.1 / F1.2'),('U121.2','U121.1'),('TP122','Local ground'),('TP121','Local ground')]):
 x=32+107*j;c.setFillColor(HexColor('#E9F2F2'));c.rect(x,658,96,53,0,1)
 t(x+5,690,a,10,True,teal);t(x+5,669,b,9)
 if j<4:line(x+97,685,x+106,685)
t(32,633,'Top row is the positive node. Second row is its measurement return. R128 separates TP122 and TP121.',9)
for j,(head,detail) in enumerate([
 ('Normal logging','Require PG, valid local rails, processor operation and advancing, readable data.'),
 ('Brief crank','Allow one interruption. Reject repeated enable, PG, supervisor or ESP EN transitions.'),
 ('Sustained dip','Require a stable held state. Do not infer a battery limit from local VIN or EN.'),
 ('Key off','Record rail decay and all input currents with USB, bus and sensors independently powered.'),
 ('Return','Separate the last battery recovery, power good, reset release and processor startup.'),
 ('Failed recovery','Preserve the prior card image. Reject stalled data, changed closed files or missing markers.')]):
 y=588-50*j;t(32,y,head,12,True,teal);t(32,y-17,detail)
t(32,275,'Example profile from the E6 station',13,True)
for j,s in enumerate(['0.99 A fixture, 0.25 ohm loop. Battery posts go from 12 to 6.5 V and back with 10 ms edges.',
 'Fall starts at 0.100 s. Return starts at 0.400 s. Check the held level from 0.140 through 0.380 s.',
 'Electrical readiness at 1.200 s leaves 0.790 s from the end of the programmed rising edge.',
 'Observe through 1.600 s. Require at least 150 ms of advancing records after the return marker.',
 'The 90 ms record interval applies to resumed samples. It does not limit the total outage.',
 'Timebase allowances are 1 us maximum sample gap, 1 us edge error and 2 ms clock alignment.',
 'Use an explicit application boot marker. Confirm durable storage by independent file readback.',
 'The associated limit register defines the voltage bands, uncertainties and analysis windows.']):
 t(32,248-j*21,s,10)
end()
c.save()
