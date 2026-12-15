"""Prepare review coordinates from the actual KiCad board. No design rule waivers."""
import pcbnew as p, csv,collections
from pathlib import Path
home=Path(__file__).resolve().parents[1]
b=p.LoadBoard(str(home/'cad/GR86_Rev1.kicad_pcb'))
def read(name):
    with (home/'assembly'/name).open() as f:return list(csv.DictReader(f))
counts=collections.Counter()
with (home/'checks/outer-review.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('layer net width_mm start_x start_y end_x end_y'.split())
    for t in b.GetTracks():
        if isinstance(t,p.PCB_VIA) or t.GetLayer() not in (p.F_Cu,p.B_Cu) or t.GetWidth()>=160000:continue
        key=b.GetLayerName(t.GetLayer()),t.GetWidth()
        counts[key]+=1
        w.writerow([key[0],t.GetNetname(),key[1]/1e6,*[x/1e6 for x in (*t.GetStart(),*t.GetEnd())]])
print(counts)
assert sum(counts.values())==708
fitted={a['Designator'] for a in read('CPL.csv')}|{'U401'}
missing={a['reference'] for a in read('models.csv') if a['class']=='missing'}&fitted
assert len(missing)==31 and {'C407','J705'}<=missing
with (home/'checks/fit-review.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('ref side native_x native_y degrees footprint review'.split())
    for ref in sorted(missing|{'U401','R1401','R1403'}):
        a=b.FindFootprintByReference(ref)
        w.writerow([ref,a.GetLayerName(),p.ToMM(a.GetPosition().x),p.ToMM(a.GetPosition().y),
                    a.GetOrientationDegrees(),a.GetFPIDAsString(),'missing body' if ref in missing else 'access'])
