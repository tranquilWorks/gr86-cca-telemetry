"""Index each fitted location and show both views of the removable H2 headers."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
import csv,json,math,re
def load(f):return list(csv.DictReader(open(f+'.csv')))
Q=Path("qualification")
board=json.load(open('evidence/board.json'))
fp=load('review/footprints')
pins=load('review/connector-pins')
parts={i['reference']:i for i in fp}
c=Canvas(str(Q/'Service.pdf'),pagesize=(792,864),invariant=1)
c.setTitle('GR86 E5 / Interface views and component locator')
ink='#15334B';green='#006C61';red='#A83D24';faint='#D5E1E6'
def text(x,y,t,sz=10,b=False,co=ink):
 c.setFillColor(HexColor(co));c.setFont('Helvetica-Bold'if b else 'Helvetica',sz)
 assert x+c.stringWidth(t,'Helvetica-Bold'if b else 'Helvetica',sz)<785,t
 c.drawString(x,y,t)
def title(t,sub):
 text(36,825,'GR86    /    H2    /    B3-E6                                                                                         REVIEW ONLY',11,True,green)
 text(36,788,t,22,True)
 text(36,766,sub)
def rect(x,y,w,h,col):
 c.setFillColor(HexColor(col));c.rect(x,y,w,h,stroke=0,fill=1)
def footer(t):
 text(36,26,t,9,False,red);c.showPage()
title('Cable housing cavity maps','Look at the loose cable housing. Align the molded circuit 1 mark at lower left on the mating face. Keep the same edge up when turning it over.')
text(36,730,'HOUSING',10,True);text(211,730,'MATING FACE',10,True);text(404,730,'WIRE ENTRY',10,True);text(585,730,'CIRCUITS',10,True)
views=[]
for k,(ref,count,desc,n) in enumerate([
 ('F1',12,'MAIN', ['GND','GND','RAW_12V','VEH_IGN_SENSE','CANL','CANH']),
 ('J701',4,'Oil', ['OIL_5V','GND','OIL_SIG']),
 ('J702',4,'Aux 1',['OIL_5V','GND','AUX1_SIGNAL_RAW']),
 ('J703',4,'Aux 2',['OIL_5V','GND','AUX2_SIGNAL_RAW']),
 ('J704',4,'Aux 3',['OIL_5V','GND','AUX3_SIGNAL_RAW']),
 ('J705',6,'Display / DNP',['DISPLAY_VIN_PROTECTED','GND','RS485_A','RS485_B']),
 ('J706',8,'Flex',['','GND','RAW_ETHANOL_FREQUENCY_INPUT','','CAN2_H','CAN2_L'])]):
 y=676-88*k;half=count//2
 data={int(p['pin']):p['net']for p in pins if p['ref']==ref}
 assert len(data)==count
 m='043025%02d00'%count
 text(36,y+4,ref+'   /   '+desc,11,True,red if ref=='J705'else ink);text(36,y-13,m)
 for i,net in sorted(data.items()):
  expected=n[i-1]if i<=len(n)else ''
  assert net==expected if expected else net.startswith('unconnected-')
  j=(i-1)%half
  views.append([ref,m,i,net,'lower'if i<=half else 'upper',j+1,half-j,parts[ref]['role']])
  for origin,col in [(211,j),(404,half-1-j)]:
   x=origin+col*27;v=y+1 if i>half else y-25
   filled=bool(expected) and ref!='J705'
   rect(x,v,25,24,green if i==1 else (ink if filled else faint))
   text(x+6,v+8,str(i),10,True,'#FFFFFF' if filled or i==1 else ink)
 for j,line in enumerate([['1/2 returns   3 fused supply','4 ignition   5 CAN L   6 CAN H','7 to 12 empty'],*([['1 excitation   2 return','3 signal   4 empty']]*4),['Leave display unpopulated.','1 supply   2 return   3 A   4 B'],['2 return   3 raw frequency','5 CAN2 H   6 CAN2 L','1, 4, 7 and 8 empty']][k]):
  text(585,y+10-13*j,line,9)
text(36,75,'Green identifies cavity 1 even when empty. Circuit numbers control. The diagrams omit the latch shape, key profile and wire colors.',10,True)
footer('Verify the molded number, housing and loose-loom continuity at both ends before any use. Keep Hachi raw input separate from GJP CAN.')
with open(Q/'cavities.csv','w')as f:
 w=csv.writer(f,lineterminator='\n');w.writerow('board housing pin net row mating_column wire_column population'.split());w.writerows(views)
outline=json.load(open('tools/outline.json'))
positions=[]
for face in ['F.Cu','B.Cu']:
 title('Component locator   /   '+('Front' if face=='F.Cu' else 'Rear, viewed from below'),'Use the grid and the alphabetical index on the following pages. Blue marks factory positions. Orange marks DNP or owner installation.')
 def uv(x,y):return ((100-x if face=='B.Cu'else x+20),10+y)
 def point(x,y):
  u,v=uv(x,y);return 64+u*5.5,685-v*5.5
 for i in range(13):
  x=64+55*i;c.setStrokeColor(HexColor(faint));c.line(x,135,x,685)
  if i<12:text(x+22,700,chr(65+i),11,True)
 for i in range(11):
  y=685-55*i;c.setStrokeColor(HexColor(faint));c.line(64,y,724,y)
  if i<10:text(39,y-31,str(i+1),11,True)
 c.setLineWidth(1);c.setStrokeColor(HexColor(ink))
 for a,b in zip(outline,outline[1:]+outline[:1]):c.line(*point(*a),*point(*b))
 for q in fp:
  if q['role'] not in ('factory','DNP','owner')or q['face']!=face:continue
  x=float(q['x_mm']);y=float(q['y_mm']);u,v=uv(x,y)
  cell=chr(65+int(u//10))+str(int(v//10)+1)
  positions.append([q['reference'],q['role'],face,cell,x,y,q['ref_visible']])
  c.setFillColor(HexColor(ink if q['role']=='factory'else red));c.circle(*point(x,y),2.1,0,1)
 text(36,85,'Each square is 10 mm. The index always lists front-view X right and Y down. The rear diagram mirrors X only.',11,True)
 footer('Use the plotted assembly sheets for individual placements and rotation. Do not measure distances on this reference sheet.')
positions.sort(key=lambda p:(p[0].rstrip('0123456789'),int(re.search('[0-9]+$',p[0])[0])))
assert len(positions)==369
with open(Q/'location-index.csv','w')as f:
 w=csv.writer(f,lineterminator='\n');w.writerow('reference population side grid x_mm y_down_mm visible'.split());w.writerows(positions)
for i in range(0,len(positions),90):
 title('Location index    /    '+positions[i][0]+'   to   '+positions[min(i+89,len(positions)-1)][0],'Coordinates in mm. F and B select the front and rear grids. An asterisk marks a hidden reference. DNP and owner parts are flagged.')
 for j,(r,role,face,cell,x,y,show) in enumerate(positions[i:i+90]):
  a=35+365*(j//45);b=709-14.6*(j%45)
  if j%45==0:text(a,733,'REF                     SIDE    GRID         X                Y            FIT',10,True,green)
  if j%2==0:rect(a-3,b-3,345,14.5,'#EFF5F5')
  for w,t in zip([0,79,117,168,222,274],[r+('*' if show=='False'else ''),face[0],cell,str(x),str(y),role]):text(a+w,b,t,9,w==0,red if role!='factory'else ink)
 footer('Check fitted parts against the master CPL and actual machine preview.')
c.save()
