"""Physical ground projection and nominal etch differences from plotted Gerber + Excellon."""
from geom import *
from check_copper_connectivity import compare
import shapely as sh,re
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
voltage=[set(re.findall(r"== '([^']+)'",line))for line in Path('cad/GR86_Rev1.kicad_dru').read_text().splitlines()if 'A.NetName' in line]
def family(n):
 if n.endswith('_SW') or n in ('5V_BST','3V3_BOOT','EXC_L1','EXC_L2'):return 'switch'
 if n in ('USB_VBUS_DIV','USB_REF','USB_HOST_VBUS','USB_VALID_OUT','USB_VBUS_VALID'):return 'sense'
 if n=='GND':return 'ground'
 if n in voltage[1]:return 'raw'
 if n in voltage[0]:return 'protected'
 if n in ('CANH','CANL','CAN2_H','CAN2_L','CAN_TERM_LINK'):return 'CAN'
 if n.startswith(('SD_CLK','SD_CMD','SD_DAT')):return 'SD'
 if n.startswith(('CAN2_SCK','CAN2_MISO','CAN2_MOSI','CAN2_CS')):return 'SPI'
 if n.startswith(('USB_DP','USB_DM')):return 'USB'
 if n in ('GPS_EXT_ANT','GPS_ANT_RF_BIASED'):return 'RF'
 if n in ('5V_FB','5V_RIPPLE','EXC_FB','EXC_DIV_BOT','EXC_DIV_TOP','5V_SHUNT_ANODE'):return 'feedback'
 if n.endswith('_SW') or n in ('5V_BST','3V3_BOOT','EXC_L1','EXC_L2'):return 'switch'
 if n.startswith(('ADC_','5V_UV_','OIL_','ETH_IN','INPUT_')):return 'sense'
 if n.startswith(('CAN2_OSC','CAN2_CLKO','I2C_')):return 'clock'
 if n.startswith('unconnected-'):return 'NC'
 if n.startswith(('+','5V','3V3')):return 'power-control'
 return 'other'
actual=sorted({p['n']for p in P+T+V if p['n']})
wr('net-rules','net class trace_count min_DRC_mm',([n,family(n),sum(t['n']==n for t in T),.60 if n in voltage[1] else .25 if n in voltage[0] else .15]for n in actual))
pairs=[{'USB_DP','USB_DM'},{'USB_DP_MCU','USB_DM_MCU'},{'CANH','CANL'},{'CAN2_H','CAN2_L'}]
groups={'USB','CAN','SD','SPI','RF','clock','feedback','switch'}
def reason(n,m):
 a,b=family(n),family(m)
 if {n,m}in pairs:return 'intentional pair / verify impedance and skew'
 if 'ground' in (a,b):return 'ground / check shared path'
 if 'switch' in (a,b):return 'inspect switch coupling on FB and supply'
 if 'sense'in(a,b) or 'feedback'in(a,b):return 'measure analog error during traffic'
 if {a,b}&groups:return 'measure coincident edges and receiver margin'
 return 'load step and noise review'
coupling=list(csv.DictReader(open('review/coupling.csv')))
wr('exceptions','a b layer gap_mm parallel_mm disposition',([q['net1'],q['net2'],q['layer'],q['gap_mm'],q['overlap_mm'],reason(q['net1'],q['net2'])]for q in coupling))
plots={}
def collect(folder,test):
 data={}
 def visit(layer,islands,labels):
  assert all(len(names)==1 for names in labels)
  if folder=="cam/factory":plots[layer-1]=(islands,[next(iter(x)) for x in labels],STRtree(islands))
  data[layer-1]=[sh.MultiPolygon(islands),sh.MultiPolygon([g for g,v in zip(islands,labels) if v=={'GND'}])]
 result=compare(Path(folder),Path(test),visit)
 assert not any(result[k]for k in ('opens','shorts','unmatched','unprobed_conductive_groups'))
 return data
before=collect('start/copper','start/electrical-test.d356')
after=collect('cam/factory','cam/electrical-test.d356')
def stats():
 for i,l in enumerate(L):
  a,b=before[i][0],after[i][0]
  same=a.intersection(b).area
  yield [l,*[round(x,5)for x in (a.area,b.area,a.area-same,b.area-same,before[i][1].area,after[i][1].area)]]
wr('film-delta','layer old_mm2 new_mm2 removed_mm2 added_mm2 old_gnd_mm2 new_gnd_mm2',stats())
rows=[];draw=[]
for i,t in enumerate(T):
 if family(t['n']) not in groups and t['n'] not in ('USB_VBUS_VALID','5V_UV_RELEASE','3V3_ENABLE'):continue
 layer=t['l'];ref=[1,0,3,2][layer]
 g=after[ref][1]
 s=LineString([(x,-y)for x,y in [t['a'],t['b']]])
 d=s.difference(g)
 rows.append([t['n'],family(t['n']),L[layer],L[ref],*t['a'],*t['b'],round(s.length,6),round(d.length,6)])
 draw.append((t['n'],layer,s,d))
wr('cam-returns','net class layer checked x1 y1_down x2 y2_down length_mm gap_mm',sorted(rows))
out=[]
for n,l in sorted({(r[0],r[2])for r in rows}):
 sel=[r for r in rows if r[0]==n and r[2]==l]
 out.append([n,l,sel[0][3],round(sum(r[-2] for r in sel),4),round(sum(r[-1]for r in sel),4),max(r[-1] for r in sel)])
wr('cam-totals','net layer checked length_mm gap_mm largest_segment_gap_mm',out)
c=Canvas('review/Returns.pdf',pagesize=(812,720),invariant=1)
c.setTitle('GR86 B3-E6 | Reference projections')
def line(g,color,width):
 c.setStrokeColor(HexColor(color));c.setLineWidth(width)
 for s in sh.get_parts(g):
  if s.is_empty:continue
  p=c.beginPath();x,y=s.coords[0];p.moveTo(175+5.7*x,567+5.7*y)
  for x,y in list(s.coords)[1:]:p.lineTo(175+5.7*x,567+5.7*y)
  c.drawPath(p)
for layer in range(4):
 c.setFillColor(HexColor('#12344B'));c.setFont('Helvetica-Bold',18)
 ref=[1,0,3,2][layer]
 c.drawString(36,676,'B3-E6   /   '+L[layer]+' traces over '+L[ref]+' ground')
 c.setFont('Helvetica',11)
 c.drawString(36,650,'Orange shows centerline outside plotted GND. Blue shows coverage. Top projection including plated holes and antipads.')
 line(affinity.scale(board.exterior,1,-1,origin=(0,0)),'#465D69',.75)
 for n,l,s,d in draw:
  if l==layer:line(s,'#116F96',1.2)
 for n,l,s,d in draw:
  if l==layer:line(d,'#E25219',2.4)
 c.drawString(36,42,'See cam-returns.csv for coordinates and exceptions.csv for parallel segments. Inner traces are compared to the nearest face.')
 c.drawString(36,25,'Projection alone does not establish return current or impedance. Artwork comparison only. Order hold.')
 c.showPage()
c.save()

from film_detail import detail
detail(plots)
