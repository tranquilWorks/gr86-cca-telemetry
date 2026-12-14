"""B3-E4 layout changes from the E3 review PCB. Run with pcbnew 9."""
import pcbnew as k,math,shutil
from pathlib import Path
b=k.LoadBoard('control/E3.kicad_pcb')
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
V='5V_VIN';R='5V_UV_RELEASE';S='5V_UV_SENSE';A='5V_ANALOG';E='SENSOR_REG'
for t in tracks:
 n=t.GetNetname();a=xy(t.GetStart());c=xy(t.GetEnd());l=t.GetLayer();x,y=a
 if isinstance(t,k.PCB_VIA):
  if (n==V and (x>62 or y>32)) or (n==R and a not in [(45.2068,35.1818),(57.2108,29.0625),(57.4,31.)]) or (n==A and a==(62.4215,59.785)):b.Remove(t)
  continue
 if n==S or (n==V and (l==I or max(x,c[0])>62)) or (n==R and (l==I or max(x,c[0])>58)):b.Remove(t)
 elif n=='GND' and l==F and (min(x,c[0])>74 and min(y,c[1])>77 or (a in [(78.2331,76.0919),(79.0252,76.0919)] and c[0]<79)):b.Remove(t)
 elif n==E and l==F and max(y,c[1])>74 and min(y,c[1])>73:b.Remove(t)
 elif n==E and l==F and (42.5634,73.6888) in (a,c):b.Remove(t)
 elif n==A and (a==(62.4215,59.785) or c==(62.4215,59.785) or a in ((61.225,58.5),(65.1803,57.0262))):b.Remove(t)
 elif n=='GND' and a==(62.75,58.475):b.Remove(t)
 elif n=='PORT_FAULT_N' and l==B and a in [(57.9,38.7),(62.7,38.7)]:b.Remove(t)
for label in ('C1002','C1301'):b.FindFootprintByReference(label).Reference().SetVisible(False)
# Rear-side monitor
for r,x,y,a in [('U123',60.15,36.33,180),('R132',59.1,31.2,180),('C133',56.44,40.51,180),('R135',63.04,36.36,-90),('C135',64.7,36.36,-90),('R133',58.06,43.66,90),('R134',59.83,39.96,0),('C134',62.89,40.035,180)]:move(r,x,y,B,a)
line(V,B,.27,(58.29,38.42),(57.78,37.91),(57.78,36.83),(58.28,36.33),'U123.5')
line(V,B,.25,'R132.1',(59.925,30.325))
line(V,B,.22,'C133.1',(56.99,40.735),(56.99,43.78),(57.695,44.485),'R133.1')
line(V,I,.32,(61.8,31.6),(61.8,33.6),(58.29,37.11),via(V,(58.29,38.42)))
line(V,B,.24,(58.29,38.42),(58.31,38.44),(58.31,39.35),'C133.1')
line(R,B,.22,(59.71,34.61),(60.73,34.61),'U123.1',(62.9,35.38),'R135.1','C135.1')
line(R,B,.25,'R132.2',(57.6,31.2),(57.4,31.0))
line(R,I,.2,(57.4,31.),(57.4,32.3),via(R,(59.71,34.61)))
line(S,B,.22,'U123.3',(62.945,37.28),'R135.2','C135.2')
line(S,B,.2,'U123.3',(61.5,38.915),(62.1,38.915),(62.5,39.315),(62.88,39.315),'C134.1')
line(S,B,.2,'R133.2',(58.815,42.08),'R134.1',(59.005,39.1),(59.19,38.915),(61.5,38.915))
line('GND',B,.25,'U123.4',(59.755,37.28),(60.475,38.))
line('GND',B,.25,'U123.2',(60.825,36.33),(60.475,36.68),(60.475,38.))
gnd((56.275,42.31),'C133.2')
line('GND',B,.2,'R134.2','C134.2')
line('PORT_FAULT_N',I,.2,(57.6,39.0),(57.95,39.35),(62.05,39.35),(62.7,38.7))

# Bring output reservoir behind C1407 and U903 bypass opposite its supply.
move('C1406',45.4,72.1,B,180)
via(E,(47.93,72.36))
line(E,F,.7,'C1407.1',(47.93,71.68),(47.93,72.36))
line(E,B,.7,'C1406.1',(47.67,72.1),(47.93,72.36))
gnd((44.88,72.1),'C1406.2')
move('C905',62.45,66.55,F,180)
via(A,(63.6,65.55))
line(A,F,.5,'C905.1',(63.6,65.55))
line(A,B,.45,'U903.8',(63.475,65.37),(63.6,65.55))
line('GND',F,.35,'C905.2',(61.2617,66.1367),(61.2617,65.8108))
# Connector pair with local protection, separate short DNP branches
for t in tracks:
 n=t.GetNetname();a=xy(t.GetStart());c=xy(t.GetEnd());l=t.GetLayer()
 if isinstance(t,k.PCB_VIA):
  if n=='CAN2_H' and a==(16,64.75) or n=='GND' and a==(18.275,57.8):b.Remove(t)
  continue
 if n=='CAN2_H' and not (l==B and a==(18.8,62.625)):b.Remove(t)
 if n=='CAN2_L' and (l==I and a[1]<62 or l==J and min(a[1],c[1])<62 or l==B and max(a[0],c[0])<18):b.Remove(t)
 if n=='GND' and l==B and (a[0]==15.3625 or a==(18.275,58.75)):b.Remove(t)
 if n=='+3V3' and l==B and a in [(16.725,58.75),(15.2973,60.1777)]:b.Remove(t)
 if n=='5V_SW' and l==F and a not in [(50.63,24.56),(51.6,24.325)]:b.Remove(t)
move('D1001',15.43,58.5,B,0)
b.FindFootprintByReference('D1001').Reference().SetVisible(False)
move('C1006',18.28,58.28,B,90)
line('CAN2_H',B,.25,'J706.5',(14.1,61.7),(14.1,59.8425),'D1001.1')
line('CAN2_L',B,.25,'J706.6',(13.44,59.36),(13.44,58.6025),'D1001.2')
gnd((17.12,56.56),'D1001.3')
gnd((18.28,56.56),'C1006.2')
line('+3V3',B,.43,'C1006.1',(17.68,59.655),(15.82,59.655),(15.08,60.395))
line('CAN2_H',F,.2,'J706.5',(13.95,61.85),(18.875,61.85),(19.65,62.625))
line('CAN2_L',F,.2,'J706.6',(13.95,61.35),(19.475,61.35),(20.35,62.225))
line('CAN2_H',J,.2,(19.65,62.625),(19.65,63.58),via('CAN2_H',(18.45,64.78)))
line('CAN2_H',B,.2,(18.45,64.78),(18.67,65.),'R1006.1')
# One continuous SW trace, with local bootstrap and injection branches
line('5V_SW',F,.7,'U121.8',(51.6,24.595),(52.2,24.595),(53.38,25.775),(54.79,27.185),'L121.1')
line('5V_SW',F,.3,(53.38,25.775),(53.38,27.145),(52.65,27.875),'R124.1')

# Route the status signals clear of the SD clock reference.
for t in tracks:
 n=t.GetNetname();a=xy(t.GetStart());c=xy(t.GetEnd());l=t.GetLayer()
 if isinstance(t,k.PCB_VIA):
  if n=='LED_BLE_K' and a==(88.4018,56.3309):pass
  continue
 if n in ('LED_OIL_K','LED_BLE_K') and l==I:b.Remove(t)
 if n=='CAN1_STB' and a in [(71.06,14.62),(62.002,14.62),(54.442,22.18)]:b.Remove(t)
 if n=='CORE_RAILS_GOOD' and a==(6.4945,31.102):b.Remove(t)
line('LED_BLE_K',B,.15,(66.0205,72.5332),(67.82,74.3327),(82.87,74.3327),(86.82,70.3827),(86.82,58.88),(88.4018,57.2982),(88.4018,56.3309))
line('LED_OIL_K',I,.15,(66.4505,66.8077),(67.8127,68.1699),(78.3505,68.1699),(79.4005,67.1199),(83.0518,67.1199),(88.4018,61.7699),(88.4018,58.3699))
line('CAN1_STB',J,.2,(71.06,14.62),(66.06,19.62),(60.484,19.62),(57.924,22.18),(49.834,22.18))
line('CORE_RAILS_GOOD',B,.15,(6.4945,31.102),(6.24,30.8475),(6.24,17.4568),(6.4945,17.2023))
line(E,F,.526401,(42.5634,72.325),(42.5634,73.1488),(43.1034,73.6888))
line(E,F,1.1,(43.1034,73.6888),(44.52955,73.6888))
u=via('+3V3',(19.34,59.49));v=via('+3V3',(20.35,60.79))
line('+3V3',B,.3,'C1006.1',(18.715,59.49),u)
line('+3V3',F,.32,u,(19.34,59.78),v)
line('+3V3',B,.32,v,(20.35,61.325))

# Finalize
for s in b.GetDrawings():
 if isinstance(s,k.PCB_TEXT) and s.GetText() in ("Bxxx: PROBE BOTTOM","NUMBERS = TP"):s.SetPosition(pos((80 if s.GetText().startswith("Bxxx") else 77,81.9 if s.GetText().startswith("Bxxx") else 84)))
 if isinstance(s,k.PCB_TEXT) and s.GetText()=='GR86 R2D B3-E3':s.SetText('GR86 R2D B3-E4')
k.ZONE_FILLER(b).Fill(b.Zones())
p=Path('cad/GR86_Rev1.kicad_pcb')
k.SaveBoard(str(p),b);p.write_text(p.read_text().replace('B3-E3 / HOLD','B3-E4 / HOLD'))
shutil.copyfile('control/E3.kicad_pro','cad/GR86_Rev1.kicad_pro')
