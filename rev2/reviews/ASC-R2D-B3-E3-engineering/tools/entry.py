"""Remove the remote oil clamp branch and place the same dual TVS beside J701."""
import pcbnew as k
from pathlib import Path
f='cad/GR86_Rev1.kicad_pcb'
b=k.LoadBoard(f)
def point(x,y):return k.VECTOR2I(round(x*1e6),round(y*1e6))
def xy(t):return t.x/1e6,t.y/1e6
def run(n,w,*pts):
 for a,c in zip(pts,pts[1:]):
  t=k.PCB_TRACK(b);t.SetLayer(k.B_Cu);t.SetStart(point(*a));t.SetEnd(point(*c));t.SetWidth(round(w*1e6));t.SetNetCode(codes[n]);b.Add(t)
codes={t.GetNetname():t.GetNetCode() for t in b.GetTracks()}
d=b.FindFootprintByReference('D501')
assert xy(d.GetPosition())==(14.2,20.5)
d.SetPosition(point(71.05,77.75));d.SetOrientationDegrees(180)
tracks=list(b.GetTracks())
for t in tracks:
 n=t.GetNetname()
 if isinstance(t,k.PCB_VIA):
  if n=='OIL_SIG' and xy(t.GetPosition())[0]<70:b.Remove(t)
  continue
 a,c=map(xy,[t.GetStart(),t.GetEnd()])
 if n=='OIL_SIG' and min(a[0],c[0])<69:b.Remove(t)
 elif n=='OIL_SIG' and t.GetLayer()==k.B_Cu and min(a[0],c[0])<74.6:b.Remove(t)
 elif n=='GND' and (15.1375,20.5) in (a,c):b.Remove(t)
 elif n=='5V_VIN' and t.GetLayer()==k.B_Cu and (72.6,77.2) in (a,c):b.Remove(t)
 elif n=='OIL_5V' and t.GetLayer()==k.B_Cu and min(a[0],c[0])<14.53 and 17.9<min(a[1],c[1])<20:b.Remove(t)
run('OIL_5V',.5,(14.5375,18.3125),(14.5375,19.4625),(13.7,20.3))
run('5V_VIN',.85,(68.6,73.2),(70.6,75.2),(74.6,75.2),(76.6,77.2))
run('OIL_SIG',.35,(69,76.25),(70.5,76.25),(71.05,76.8),(71.9875,76.8))
run('OIL_5V',.5,(69,79.25),(70.5,79.25),(71.05,78.7),(71.9875,78.7))
run('GND',.6,(70.1125,77.75),(69.955,77.75),(69.87,77.835),(69.09,77.835))
t=k.PCB_VIA(b);t.SetPosition(point(69.09,77.835));t.SetDrill(300000);t.SetWidth(600000);t.SetNetCode(codes["GND"]);b.Add(t)
print("filling",flush=True)
k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(f,b)
