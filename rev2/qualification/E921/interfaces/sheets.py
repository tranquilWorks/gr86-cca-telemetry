"""Bench-side profile 7 / H2 reference. Draw only projections observable in the native files."""
from pathlib import Path
import csv,io,json,sys,hashlib
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from contacts import E,P,PLUG
sys.path.insert(0,str(E/'design'))
from views import outline
if not __debug__:raise SystemExit('assertions required')
w,h=842,595
ink,blue,teal,rust,grey,line,pale,white='#142E44','#31618A','#076858','#A13F24','#4D6476','#CCDBDD','#F0F5F5','#FFFFFF'
out=io.BytesIO()
c=Canvas(out,pagesize=(w,h),invariant=1,pageCompression=1)
c.setTitle('GR86 Rev 2 E9.21 | H2 harness and service | HOLD')
c.setAuthor('GR86 Telemetry')
color=HexColor
def box(x,y,width,height,bg):
    c.setFillColor(color(bg));c.rect(x,h-y-height,width,height,stroke=0,fill=1)
def segment(x1,y1,x2,y2,col=line,wt=.6):
    c.setLineWidth(wt);c.setStrokeColor(color(col));c.line(x1,h-y1,x2,h-y2)
def dot(x,y,r,bg,edge=None):
    c.setFillColor(color(bg));c.setLineWidth(.6);c.setStrokeColor(color(edge or bg))
    c.circle(x,h-y,r,stroke=1,fill=1)
def txt(x,y,label,size=10,col=ink,bold=False,align='start',limit=None):
    label=str(label)
    font='Helvetica-Bold' if bold else 'Helvetica'
    width=stringWidth(label,font,size)
    assert not limit or width<limit,(label,width,limit)
    x-={'start':0,'end':width,'center':width/2}[align]
    assert x>=10 and x+width<=832,(x,width,label)
    c.setFillColor(color(col));c.setFont(font,size);c.drawString(x,h-y,label)
p=json.loads((E/'parts.json').read_bytes())
data=list(csv.DictReader((P/'contacts-HOLD.csv').open()))
board=(E/'cad/GR86_Rev1.kicad_pcb').read_bytes()
short=hashlib.sha256(board).hexdigest()[:16]
assert len(data)==89 and all(x['result']=='BLOCKED' for x in data)
pick=lambda ref:[r for r in data if r['header']==ref]
def head(n,title,note):
    c.bookmarkPage(f'S{n}');c.addOutlineEntry(title,f'S{n}')
    box(0,0,w,6,teal)
    txt(31,28,'GR86   /   TELEMETRY CCA      +      REV 2    E9.21      /      H2',9,teal,True)
    txt(811,28,f'ENGINEERING HOLD       {n} / 3',9,rust,True,'end')
    txt(31,58,title,23,ink,True)
    txt(31,78,note,10,grey)
    segment(31,551,811,551)
    txt(31,570,f'GR86     /     R2D      /      H2-{n:02}        PCB     {short}',8,grey,True)
    txt(811,570,'REVIEW ONLY    /    No power, fabrication or vehicle connection authorized',8,rust,True,'end')
def sub(x,y,s):txt(x,y,s,11,teal,True)
def lines(x,y,items,limit,size=10,dy=15):
    for i,s in enumerate(items):txt(x,y+i*dy,s,size,ink,False,limit=limit)
def grid(r,x,y,spacing=24):
    pads=pick(r)
    left=min(float(v['x_mm']) for v in pads)
    top=min(float(v['y_down_mm']) for v in pads)
    for v in pads:
        i=v['contact']
        a=x+spacing*(float(v['x_mm'])-left)/3
        b=y+spacing*(float(v['y_down_mm'])-top)/3
        fill=rust if i=='1' else pale if v['net']=='NC' else teal
        if i=='1':box(a-8,b-8,16,16,fill)
        else:dot(a,b,8,fill,grey if v['net']=='NC' else None)
        txt(a,b+3,i,8,ink if v['net']=='NC' else white,True,'center')
def square(x,y):
    c.setStrokeColor(color(grey));c.setLineWidth(.5);c.rect(x,h-y-8,8,8,stroke=1,fill=0)
def table(x,y,width,rows,cols,dy=19):
    for i,fields in enumerate(rows):
        top=y+i*dy
        if i==0 or i%2==0:box(x,top,width,dy,ink if not i else pale)
        for j,(s,k) in enumerate(zip(fields,cols,strict=True)):
            if s=='[]':square(x+k+1,top+(dy-8)/2);continue
            gap=(cols+[width])[j+1]-k
            txt(x+k,top+dy*.5+3.15,s,8.6 if i else 8,white if not i else ink if j else teal,i==0 or j==0,limit=gap-2)

head(1,'Board orientation and harness index',
    'Top projection of the assembled board. The underside shares this datum. Positive X runs right and positive Y runs down.')
def xy(x,y):return 119+3.24*x,136+3.24*y
path=c.beginPath()
for i,(x,y) in enumerate(outline(board.decode())):
    a,b=xy(x,y)
    (path.moveTo if i==0 else path.lineTo)(a,h-b)
path.close()
c.setFillColor(color(pale));c.setLineWidth(1);c.setStrokeColor(color(teal));c.drawPath(path,fill=1,stroke=1)
labels={'F1':(49,15),'J201':(69,0),'J202':(-6,33),'J203':(21,33),'J401':(54,8),'J1201':(19,5),
        'J801':(68,64),'J706':(-1,58),**{f'J70{i}':(67.5-12.7*(i-1),71) for i in range(1,6)}}
labels['F1']=(19,16)
for ref,at in labels.items():
    pts=pick(ref)
    for r in pts:
        a,b=xy(float(r['x_mm']),float(r['y_down_mm']))
        chosen=r['contact'] in ('1','A1')
        fill=rust if chosen else blue if r['face']=='B' else teal
        if chosen:box(a-2,b-2,4,4,fill)
        else:dot(a,b,1.2 if ref not in PLUG else 2.15,fill)
    x,y=xy(*at)
    txt(x,y,ref,8,blue if pts[0]['face']=='B' else ink,True,'center')
for i,(label,col) in enumerate([('Top side',teal),('Underside',blue),('Pin 1 or A1',rust)]):
    a=45+117*i;box(a,449,8,8,col);txt(a+14,457,label,9,grey)
txt(45,477,'Connector lands only    /    Illustration is not a drill template',9,grey)
sub(457,109,'H2   /   Header and housing candidates')
uses={'F1':'Vehicle input','J701':'Oil pressure','J702':'AUX 1','J703':'AUX 2','J704':'AUX 3','J705':'Powered BOX','J706':'CAN2 and flex'}
table(457,120,354,[('ID','Use','Board header','Receptacle')]+[(r,task,p[r]['MPN'],PLUG[r]) for r,task in uses.items()],
      [9,54,151,256],22)
sub(457,323,'Review the de-energized harness')
lines(457,347,[
    'Use the molded cavity marks and current vendor drawings.',
    'A mating face mirrors its counterpart. Confirm the rib or',
    'engraved 1, latch and insertion direction before crimping.',
    'Keep the vehicle and peripherals disconnected for continuity.',
    'Check each wire end to end and for unintended cross-pairs.',
    'F1 needs two independent returns and upstream protection.',
    'Label both ends of all four identical sensor plugs. Verify',
    'port identity at the destination. A signal swap can look valid.'],354,10,16)
box(31,494,780,42,pale)
txt(43,511,'Review record',10,teal,True)
txt(43,526,'Assembly ID _______________________    Harness ID _______________________    Drawing revision __________    Reviewer ______________________',9)
c.showPage()

head(2,'Vehicle and accessory contacts',
    'Pad numbers seen from above the PCB. Use molded numbers on the mating parts. Empty cavities stay unwired. Mark a box only on a controlled working copy.')
sub(31,109,'F1   /   Passenger ASC adapter')
grid('F1',48,144)
table(105,123,286,[('Pin','Harness circuit','Check')]+[(x['contact'],x['check'],'[]') for x in pick('F1')[:6]]+
      [('7-12','All six empty','[]')],[8,53,241],20)
lines(31,294,['Confirm vehicle, adapter and frame map. Keep CAN1 L on 5 and H on 6.',
               'No added termination. Leave SJ301 open and R306 absent.'],369,9.5)
sub(31,342,'J706   /   Independent expansion')
grid('J706',48,378)
table(105,354,286,[('Pin','Circuit','Check'),('2','Return','[]'),('3','Externally driven flex pulse','[]'),('5','CAN2 H','[]'),
      ('6','CAN2 L','[]'),('1, 4, 7, 8','Empty','[]')],[8,57,241],19)
lines(31,493,['No power output or CAN1 bridge. R1006 and R1217 stay absent.',
             'Leave CAN2 in standby unless listening is requested.'],369,9.5)
segment(413,98,413,531)
sub(435,109,'J701 to J704   /   Three-wire sensors')
grid('J701',448,149)
table(506,123,305,[('Pin','Circuit','Check all four ports'),('1','Shared excitation','[]'),('2','Return','[]'),
      ('3','Oil, AUX1, AUX2, AUX3','[]'),('4','Empty','[]')],[8,38,207],18)
lines(435,233,['J701 oil reference uses 15 ft each way, 20 AWG copper. Verify',
               'transducer polarity separately. Limit all four outputs to 75 mA total.',
               'A branch short can remove excitation on every sensor.'],375,9.5)
sub(435,306,'J705   /   Waveshare 28141 BOX')
grid('J705',449,349,21)
table(513,319,298,[('Pin','Wire','BOX terminal','Check'),('1','Red 20 AWG','DC + (13)','[]'),
      ('2','Black 20 AWG','DC return (13)','[]'),('3','White 22 AWG','RS-485 A (16)','[]'),
      ('4','Blue 22 AWG','RS-485 B (16)','[]'),('5, 6','Empty','None','[]')],[7,40,135,258],18)
lines(435,450,[
    '13 and 16 refer to diagram groups. Check actual case and polarity.',
    '2.00 m +/- 50 mm including 100 mm breakout. Use a 120 ohm pair,',
    '15 mm maximum untwist. Hot power loop including contacts <=0.20 ohm.',
    'Confirm R1111 and the remote termination. Document the complete',
    'loop resistance, contact crimp, insulation OD, pull and strain relief.'],375,9.35,15)
c.showPage()

head(3,'Service, storage and recovery',
    'Use with the ITP and ATP, the image-specific programming sequence and contacts-HOLD.csv. Coordinates in the CSV use the same top datum for both sides.')
sub(31,109,'J201   /   Target reference and 3.3 V UART0')
table(31,121,365,[('Pin','Net','Probe function')]+[(x['contact'],x['net'],x['check']) for x in pick('J201')],[9,45,139],20)
lines(31,286,['Use 115200 baud. Keep the probe high impedance when VTREF',
               'is lost. Do not drive target power. Confirm isolation before I05.',
               'J202 temporarily straps EN to ground. J203 temporarily straps',
               'GPIO0 to ground. Remove both for normal boot.'],365,9.5,15)
sub(31,376,'J1201   /   Self-powered USB-C device')
table(31,389,365,[('Pins','Function'),('A1, A12, B1, B12, S1','Ground including all four shell joints'),
                  ('A4, A9, B4, B9','Host VBUS sense only'),('A5 / B5','Separate CC1 / CC2 pull-downs'),
                  ('A6, B6 / A7, B7','D+ / D- in both orientations'),('A8, B8','Unused SBU contacts')],[9,159],20)
segment(413,98,413,531)
sub(435,109,'J801   /   One-bit SDMMC')
table(435,121,376,[('Pin','Card-side net','Role')]+[(a['contact'],a['net'],b) for a,b in
      zip([x for x in pick('J801') if x['occurrence']=='1'],
          ['Unused data line','Unused data line','Isolated CMD','Switched socket rail','Clock at card',
           'Return','Isolated DAT0','Unused data line','Card detection','Ground','Four shell bonds'],strict=True)],[8,44,205],18)
lines(435,364,['Use the approved medium. Verify 320 kHz initialization, 20 MHz',
              'operation and 10 MHz retry. Retain raw files before recovery.',
              'A power warning cannot guarantee completion of a pending write.'],373,9.5)
sub(435,442,'J401   /   GNSS external antenna')
lines(435,465,['Leave the fitted socket open for the integrated antenna baseline.',
               'Pin 1 is GPS_EXT_ANT. Both pin 2 lands are ground. Qualify external',
               'antenna, cable, bias and associated RF exposure separately.',
               'U401 PA1616D is the only planned owner installation.'],374,9.5)
c.showPage()
c.save()
target=P/'H2-HOLD.pdf'
if '--write' in sys.argv:target.write_bytes(out.getvalue())
assert out.getvalue()==target.read_bytes()
print('PASS three deterministic H2 reference sheets. 89 lands. HOLD')
