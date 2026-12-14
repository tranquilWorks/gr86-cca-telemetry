import pcbnew as k
import sys
b=k.LoadBoard(sys.argv[1])
def pos(q):return k.VECTOR2I(*[round(i*1e6) for i in q])
moves={(51.4,31.525):(51.025,31.525),(50.45,24.56):None,(32,-4):(32.25,-4),(32,-7.5):(30.58,-7.43),(41.4,21):(42.45,19.95),(34.9,23.35):(35.55,23.35),(26.95,20.9):(26.55,20.9),(71,4.79):(71,4.55)}
def link(t,a,z):
 u=k.PCB_TRACK(b);u.SetLayer(t.GetLayer());u.SetNetCode(t.GetNetCode());u.SetWidth(t.GetWidth());u.SetStart(pos(a));u.SetEnd(pos(z));b.Add(u)
def xy(p):return p.x/1e6,p.y/1e6
found=set()
for t in list(b.GetTracks()):
 if isinstance(t,k.PCB_VIA):
  a=xy(t.GetPosition())
  if a in moves:
   found.add(a)
   if moves[a]:t.SetPosition(pos(moves[a]))
   else:b.Remove(t)
  continue
 a,z=xy(t.GetStart()),xy(t.GetEnd())
 if z in moves:a,z=z,a; t.SetStart(pos(a));t.SetEnd(pos(z))
 if {a,z}=={(41.6,21),(41.7,21.1)}:b.Remove(t);continue
 if {a,z}=={(41.7,21.1),(41.9,21.1)}:b.Remove(t);continue
 if a not in moves:continue
 m=moves[a]
 if not m:b.Remove(t)
 elif a==(41.4,21):
  if t.GetLayer()==k.B_Cu:t.SetStart(pos((42.45,21.2)));link(t,(42.45,21.2),m)
  else:b.Remove(t)
 elif a==(51.4,31.525) and t.GetLayer()==k.B_Cu:t.SetStart(pos(m));t.SetEnd(pos((51.025,32.525)));link(t,(51.025,32.525),z)
 elif a==(34.9,23.35):t.SetStart(pos(m));mid=(35.55,z[1]-abs(z[0]-35.55));t.SetEnd(pos(mid));link(t,mid,z)
 else:t.SetStart(pos(m))
assert found==moves.keys(),found
k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(sys.argv[2],b)

