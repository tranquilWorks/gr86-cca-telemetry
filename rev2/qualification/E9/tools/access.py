"""Conservative planar screen only. Dimensions in KiCad mm. No 3D signoff."""
import csv, json, math
from pathlib import Path
import pcbnew as k

root=Path(__file__).resolve().parents[1]
board=k.LoadBoard(str(root/'cad/GR86_Rev1.kicad_pcb'))
with (root/'assembly/CPL.csv').open() as f:
    fitted={row['Designator'] for row in csv.DictReader(f)}|{'U401'}
def bounds(box):
    return tuple(round(x/1e6,6) for x in (box.GetX(),box.GetY(),
                                        box.GetX()+box.GetWidth(),box.GetY()+box.GetHeight()))
def space(a,b):
    return round(math.hypot(max(0,a[0]-b[2],b[0]-a[2]),max(0,a[1]-b[3],b[1]-a[3])),6)
courts={}
missing=[]
for part in board.GetFootprints():
    ref=part.GetReference()
    if ref not in fitted:continue
    part.BuildCourtyardCaches()
    c=part.GetCourtyard(part.GetLayer())
    if c.OutlineCount():courts[ref]=(part.GetLayer(),bounds(c.BBox()))
    else:missing.append(ref)
assert len(courts)+len(missing)==367
def nearest(ref,box):
    return min((space(box,other),name) for name,(layer,other) in courts.items()
               if name!=ref and layer==courts[ref][0])

cap=board.FindFootprintByReference('C407')
a,b=sorted(tuple(p.GetPosition()) for p in cap.Pads())
assert b[0]-a[0]==5000000 and a[1]==b[1]
x,y=(a[0]+b[0])/2e6,a[1]/1e6
body=[round(v,6) for v in (x-5.5,y-3.5,x+5.5,y+3.5)]
left,top,right,bottom=courts['C407'][1]
assert left<body[0]<body[2]<right and top<body[1]<body[3]<bottom
edges=[]
for edge in board.GetDrawings():
    if edge.GetLayer()!=k.Edge_Cuts:continue
    box=bounds(edge.GetBoundingBox())
    edges.append(space(body,box))
    if edge.GetStart().y==edge.GetEnd().y and box[0]<body[0] and box[2]>body[2] and box[3]<body[1]:
        north=edge.GetStart().y/1e6
assert min(edges)>0
checks={'unmodeled_courtyards':sorted(missing),'C407':dict(assumed_body_xy_mm=body,
        rear_height_mm=12,nearest_rear_courtyard=nearest('C407',body),
        edge_drawing_bbox_clearance_mm=min(edges),north_edge_clearance_mm=round(body[1]-north,6))}
for ref in ('R1401','R1403','J705'):
    f=board.FindFootprintByReference(ref)
    row=dict(courtyard=courts[ref][1],nearest_same_side_courtyard=nearest(ref,courts[ref][1]))
    if ref.startswith('R'):
        row['nominal_pad_windows']={pad.GetNumber():bounds(pad.GetBoundingBox()) for pad in f.Pads() if pad.GetNumber()}
    checks[ref]=row
print(json.dumps(checks,indent=2))
