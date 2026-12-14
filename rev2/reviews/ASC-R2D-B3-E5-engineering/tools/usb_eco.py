"""B3-E5 layout changes from the E4 review PCB. Run with pcbnew 9."""
import pcbnew as k,math,shutil
from pathlib import Path
b=k.LoadBoard('start/E4.kicad_pcb')
F,I,J,B=k.F_Cu,k.In1_Cu,k.In2_Cu,k.B_Cu
tracks=list(b.GetTracks())
codes={t.GetNetname():t.GetNetCode() for t in tracks}
def pos(p):return k.VECTOR2I(*[round(x*1e6) for x in p])
def xy(p):return p.x/1e6,p.y/1e6
def move(r,x,y,l,theta):
 d=b.FindFootprintByReference(r)
 if d.GetLayer()!=l:d.Flip(d.GetPosition(),k.FLIP_DIRECTION_LEFT_RIGHT)
 d.SetOrientationDegrees(theta);d.SetPosition(pos((x,y)))
def pt(v):
 if not isinstance(v,str):return v
 r,n=v.split('.')
 return xy(next(p for p in b.FindFootprintByReference(r).Pads() if p.GetNumber()==n).GetPosition())
def line(n,l,w,*pts):
 pts=list(map(pt,pts))
 for a,c in zip(pts,pts[1:]):
  if math.dist(a,c)<.00001:continue
  t=k.PCB_TRACK(b);t.SetLayer(l);t.SetStart(pos(a));t.SetEnd(pos(c));t.SetWidth(round(w*1e6));t.SetNetCode(codes[n]);b.Add(t)
def via(n,p):
 t=k.PCB_VIA(b);t.SetPosition(pos(p));t.SetDrill(300000);t.SetWidth(600000);t.SetNetCode(codes[n]);b.Add(t);return p
def gnd(p,*a):
 line('GND',B,.3,*a,via('GND',p))
U='USB_HOST_VBUS';H='USB_VBUS_VALID';Y='USB_VALID_OUT';D='USB_VBUS_DIV';R='USB_REF'
for t in tracks:
 n=t.GetNetname();a=xy(t.GetStart());z=xy(t.GetEnd());l=t.GetLayer();x,y=a
 if n=='SENSOR_REG' and not isinstance(t,k.PCB_VIA) and l==F and a in [(36.7885,70.1781),(37.7469,70.1781),(38.125,69.8),(39.0182,70.6932)]:b.Remove(t);continue
 if not isinstance(t,k.PCB_VIA):
  if n=='5V_SOURCE' and l==F and a==(51.025,31.525):b.Remove(t);continue
  if n=='+3V3' and l==B and 41.75<=x<=43.18 and 20.48<=y<=21.21:b.Remove(t);continue
 if n in (D,R,H,Y) or (n==U and max(y,z[1])>-1.44):
  b.Remove(t);continue
 if isinstance(t,k.PCB_VIA):
  if a in [(19.2125,2.2),(22.2125,3.8),(23.98,5.279),(25.2125,3.8),(22.8594,.5345)]:b.Remove(t)
  continue
 if l==B and n=='GND' and (a==(22.8594,.5345) or 84<=x<=92.45 and 51.7<y<57):
  b.Remove(t)
 if l==B and n=='+3V3' and a in [(89.575,54.8248),(88.1596,54.),(89.75,52.4096)]:b.Remove(t)
line('+3V3',B,.32,(88.1596,54),(88.7502,54),(89.575,54.8248))
# Tie trace centers directly to both via centers and the isolation pad.
line('+3V3',B,.60,'R153.2',(42.45,21.),(42.7559,21.),(43.1396,20.6163))
line('+3V3',B,.60,(42.45,21.),(42.45,19.95))
line('5V_SOURCE',F,.25,(51.025,31.525),'C125.2')
move('U1201',22.25,2.0,F,0)
move('R1205',16.82,.83,F,0)
move('R1206',19.7,4.98,F,180)
move('C1201',19.34,2.54,F,-90)
move('C1202',23.91,4.94,F,0)
move('C1203',25.2,2.03,F,-90)
move('R1207',22.21,-1.06,F,0)
line(U,F,.22,(17.1,-1.445),(17.1,-.645),(15.995,.46),'R1205.1')
line(D,F,.2,'R1205.2',(18.405,.83),(19.34,1.765),'C1201.1',(19.34,2.15),(20.14,2.95),'U1201.3',(21.1125,3.33),(20.525,3.9175),'R1206.1')
line(R,F,.22,'U1201.5','U1201.4',(23.3875,4.6875),'C1202.1')
line(Y,F,.2,'U1201.1',(21.1125,-.7875),'R1207.1')
line('+3V3',F,.28,'U1201.6',(24.995,1.05),'C1203.1')
def ground(p,*args):line('GND',F,.25,*args,via('GND',p))
ground((22.18,2.0),'U1201.2')
# ground pour
line('GND',F,.25,'R1206.2',(18.875,3.83),'C1201.2')
ground((23.96,3.79),'C1202.2',(24.685,4.515),(23.96,3.79))
line('GND',F,.25,'C1203.2',(25.2,2.805),(23.96,3.79))
gnd((24.48,-.805),'R1202.2')
v=via('+3V3',(27.37,4.14))
line('+3V3',B,.28,'R303.1',(27.37,5.255),v)
line('+3V3',F,.28,'C1203.1',(26.07,2.125),(26.07,2.84),v)
line(H,F,.15,(23.035, -1.06),(23.035, 0.24))
via(H,(23.035, 0.24))
line(H,B,.15,(23.035, 0.24),(23.035, 7.12))
via(H,(23.035, 7.12))
line(H,J,.15,(23.035, 7.12),(23.035, 9.36),(26.16, 12.48),(26.16, 17.36),(31.52, 22.72),(31.68, 22.72),(35.36, 26.4),(35.36, 27.04),(37.12, 28.8),(44.96, 28.8),(45.84, 27.92),(48.16, 27.92),(48.8, 28.56),(56.72, 28.56),(58.48, 26.8),(58.48, 23.6))
via(H,(58.48, 23.6))
line(H,B,.15,(58.48, 23.6),(58.48, 19.6),(60.0, 18.08))
via(H,(60.0, 18.08))
line(H,J,.15,(60.0, 18.08),(62.4, 18.08),(63.44, 17.04),(63.44, 8.32),(64.16, 7.6))
via(H,(64.16, 7.6))
line(H,B,.15,(64.16, 7.6),(64.16, 7.12),(68.48, 2.8),(84.08, 2.8),(86.88, 5.6),(86.88, 22.16))
via(H,(86.88, 22.16))
line(H,F,.15,(86.88, 22.16),(85.84, 23.2),(85.84, 28.64),(84.224766, 30.255234),(84.224766, 31.75))
# Keep load current out of the divider pickup. Sense from the local C1406 pad.
line('SENSOR_REG',F,.43,(36.7885,70.1781),(37.3704,70.76),(40.59,70.76),(40.6568,70.6932))
line('SENSOR_REG',B,.18,'C1409.1',(43.075,70.35),(45.125,70.35),'C1406.1')
for v in [(24.3248, 7.0131), (58.9687, 18.048), (85.8788, 21.4222), (21.98, 0.1292), (15.8979, -1.1267), (19.238, 15.259), (41.6766, -0.0775), (10.2459, 35.8482), (45.5229, 62.8225), (33.8473, 16.5199), (50.7125, 42.7305)]:via('GND',v)
for ref in ['U1201','D1201','R162','C1201','C1202','C1203','R1205','R1206','R1207']:b.FindFootprintByReference(ref).Reference().SetVisible(False)
for item in b.GetDrawings():
 if isinstance(item,k.PCB_TEXT) and item.GetText()=='PWR' and xy(item.GetPosition())==(17.,1.4):item.SetPosition(pos((13.63,3)))
 if isinstance(item,k.PCB_TEXT) and item.GetText()=='GR86 R2D B3-E4':item.SetText('GR86 R2D B3-E5')
k.ZONE_FILLER(b).Fill(b.Zones())
p=Path('cad/GR86_Rev1.kicad_pcb')
k.SaveBoard(str(p),b);p.write_text(p.read_text().replace('B3-E4 / HOLD','B3-E5 / HOLD'))
