"""Reapply the saved copper changes to the immutable E2 geometry with KiCad 9."""
import pcbnew as k,json
from pathlib import Path
b=k.LoadBoard('prior/GR86_Rev1.kicad_pcb')
data=json.load(open('review/plan.json'))
layers=[k.F_Cu,k.In1_Cu,k.In2_Cu,k.B_Cu]
def pos(p):return k.VECTOR2I(*[round(x*1e6) for x in p])
def xy(p):return (p.x/1e6,p.y/1e6)
tracks=list(b.GetTracks())
def key(t):return (t.GetNetname(),layers.index(t.GetLayer()),xy(t.GetStart()),xy(t.GetEnd()),t.GetWidth()/1e6)
lookup={key(t):t for t in tracks if not isinstance(t,k.PCB_VIA)}
def apply(t,r):
 t.SetWidth(round(r['w']*1e6));t.SetStart(pos(r['a']));t.SetEnd(pos(r['b']))
for old,r in data['edits']:
 t=lookup[old['n'],old['l'],tuple(old['a']),tuple(old['b']),old['w']]
 if r is None:b.Remove(t)
 else:apply(t,r)
for t in tracks:
 if isinstance(t,k.PCB_VIA) and xy(t.GetPosition())==(21.4471,35.6123):
  assert t.GetNetname()=="OIL_DVDT";b.Remove(t)
for q in data['add']:
 t=k.PCB_TRACK(b);apply(t,q);t.SetLayer(layers[q['l']]);t.SetNetCode(b.FindNet(q['n']).GetNetCode());b.Add(t)
for q in data['vias']:
 t=k.PCB_VIA(b);t.SetPosition(pos(q['p']));t.SetWidth(600000);t.SetDrill(300000);t.SetNetCode(b.FindNet(q['n']).GetNetCode());b.Add(t)
for name,p in data.get('move',{}).items():b.FindFootprintByReference(name).SetPosition(pos(p))
for s in b.GetDrawings():
 if isinstance(s,k.PCB_TEXT) and s.GetText()=='GR86 R2D B3-E2':s.SetText('GR86 R2D B3-E3')
k.ZONE_FILLER(b).Fill(b.Zones())
p=Path('cad/GR86_Rev1.kicad_pcb')
k.SaveBoard(str(p),b);p.write_text(p.read_text().replace('B3-E2 / HOLD','B3-E3 / HOLD'))

import shutil;shutil.copy(next(Path("prior").glob("*.kicad_pro")),"cad/")
