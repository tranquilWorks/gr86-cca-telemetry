"""Check Micro-Fit locating-peg datums and draw mated harness access at 1:1."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys
import pcbnew as pcb

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("board", type=Path)
parser.add_argument("out", type=Path)
parser.add_argument("--python-libs", type=Path, action="append", default=[])
args = parser.parse_args()
sys.path[:0] = [str(p) for p in args.python_libs]
import pymupdf as pdf
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

def xy(point):
    return (pcb.ToMM(point.x), pcb.ToMM(point.y))

def contour(poly):
    chain = poly.Outline(0)
    return Polygon([xy(chain.CPoint(i)) for i in range(chain.PointCount())])

board = pcb.LoadBoard(str(args.board))
outline = pcb.SHAPE_POLY_SET()
if not (board.GetBoardPolygonOutlines(outline,False) if int(pcb.Version().split(".")[0])>=10 else board.GetBoardPolygonOutlines(outline)) or outline.OutlineCount() != 1:
    raise ValueError("Expected one board outline")
edge = contour(outline)
ports = {"F1": ("MAIN", 12), "J701": ("A1", 4), "J702": ("A2", 4), "J703": ("A3", 4),
         "J704": ("A4", 4), "J705": ("DISPLAY", 6), "J706": ("FLEX", 8)}
rows, corridors, housings = {}, {}, {}
for ref, (name, count) in ports.items():
    fp = board.FindFootprintByReference(ref)
    contact = {p.GetNumber(): xy(p.GetPosition()) for p in fp.Pads() if p.GetNumber()}
    pegs = [xy(p.GetPosition()) for p in fp.Pads() if p.GetAttribute() == pcb.PAD_ATTRIB_NPTH]
    if len(contact) != count or len(pegs) != (1 if count < 8 else 2):
        raise ValueError(ref)
    center = tuple(sum(p[i] for p in pegs) / len(pegs) for i in range(2))
    first_row = tuple((contact["1"][i] + contact[str(count // 2)][i])/2 for i in range(2))
    direction = tuple(round((center[i]-first_row[i])/4.32) for i in range(2))
    if sum(abs(x) for x in direction) != 1:
        raise ValueError("Expected cardinal mounting orientation")
    tangent = (-direction[1], direction[0])
    def point(distance, side=0):
        return tuple(center[i] + direction[i]*distance + tangent[i]*side for i in range(2))
    def region(a, b, width):
        return Polygon([point(a, -width/2), point(b, -width/2), point(b, width/2), point(a, width/2)])
    # The header drawing references the retention peg for the edge and front-face datums.
    # Use the wider header courtyard as a lateral allowance for the housing and wires.
    court = contour(fp.GetCourtyard(fp.GetLayer()))
    projections = [sum(a*b for a,b in zip(pt,tangent)) for pt in court.exterior.coords]
    width = max(projections)-min(projections)
    note7 = []
    for peg in pegs:
        far = tuple(peg[i]+direction[i]*80 for i in range(2))
        hits = edge.boundary.intersection(LineString([peg,far]))
        points = [hits] if hits.geom_type == "Point" else list(hits.geoms)
        note7.append(min(Point(peg).distance(q) for q in points))
    # 4.60 peg-to-front; 9.91 header body depth; 17.56 mated length
    # to plastic rear. Reserve 0.75 mm for the three ±0.25 mm drawing dimensions.
    face = 4.60
    exit_nominal = face - 9.91 + 17.56
    exit_allowance = exit_nominal + .75
    free = 19.10 if count == 12 else 12.70
    housings[name] = region(face, exit_allowance, width)
    corridors[name] = region(exit_allowance, exit_allowance + free, width)
    # Search for downstream PCB re-entry beyond the permitted peg/edge zone.
    obstruction = region(10.16+.00001, exit_allowance+free, width).intersection(edge).area
    rows[name] = dict(reference=ref, peg_xy_mm=pegs, direction=direction,
                      shroud_allowance_width_mm=round(width,4), note7_distances_mm=note7,
                      peg_to_wire_exit_nominal_mm=exit_nominal, wire_free_mm=free,
                      qualified_edge_limit_mm=10.16, downstream_pcb_overlap_mm2=obstruction)
    if max(note7)>10.16 or obstruction>.0001:
        raise ValueError(f"{name} violates the connector edge envelope: {rows[name]}")

regions = {name:housings[name].union(corridors[name]) for name in housings}
gaps = {f"{a}/{b}":regions[a].distance(regions[b]) for a,b in itertools.combinations(regions,2)}
if min(gaps.values()) <= 0:
    raise ValueError("Overlapping mated harness access")
envelope = unary_union([edge,*regions.values()]).bounds
module = board.FindFootprintByReference("U201")
antenna_region, = list(module.Zones())
rf_clear = contour(antenna_region.Outline())
socket = board.FindFootprintByReference("J801")
fab = [gr for gr in socket.GraphicalItems() if isinstance(gr,pcb.PCB_SHAPE) and gr.GetLayer()==pcb.F_Fab]
card_tip = max(xy(gr.GetStart())[0] for gr in fab)
if abs(card_tip - 102.425) > .002:
    raise ValueError("Check socket rotation and ejection against the native card access test")
# The rightmost F.Fab line is the rounded ejected card front, bounded by two arcs.
lead = [g for g in fab if abs(xy(g.GetStart())[0]-card_tip)<.002 and abs(xy(g.GetEnd())[0]-card_tip)<.002
        and abs(xy(g.GetStart())[1]-xy(g.GetEnd())[1])>9]
front, = lead
center_y = (xy(front.GetStart())[1]+xy(front.GetEnd())[1])/2
edge_x = edge.intersection(LineString([(0,center_y),(200,center_y)])).bounds[2]
card = box(edge_x,center_y-5.5,card_tip,center_y+5.5)
combined = unary_union([edge,*regions.values(),rf_clear,card]).bounds
results = dict(rf_no_metal_xy_mm=rf_clear.bounds, ejected_card_projection_mm=card_tip-edge_x,
               board_harness_card_and_rf_xy_mm=combined, board_sha256=hashlib.sha256(args.board.read_bytes()).hexdigest(), ports=rows,
               minimum_interport_gap_mm=min(gaps.values()), gaps_mm=gaps, board_plus_straight_wires_xy_mm=envelope)
args.out.mkdir(parents=True, exist_ok=True)
(args.out/"mated-fit.json").write_text(json.dumps(results,indent=2)+"\n")

doc=pdf.open()
page=doc.new_page(width=612,height=792)
def pt(p):
    return (120+p[0]*72/25.4,146+p[1]*72/25.4)
def polygon(shape, color, fill=None, dashed=None):
    line=page.new_shape()
    line.draw_polyline([pt(p) for p in shape.exterior.coords])
    line.finish(color=color,fill=fill,width=.65,dashes=dashed)
    line.commit()
page.insert_text((42,52), "ASC-R2D  |  Harness and enclosure fit", fontsize=19)
page.insert_text((42,72), "US Letter. Print actual size. Dimensions in millimetres. Top view.", fontsize=10)
polygon(edge,(.2,.2,.2),(.96,.96,.95))
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if pad.GetAttribute()==pcb.PAD_ATTRIB_NPTH and abs(pcb.ToMM(pad.GetDrillSize().x)-4.4)<.001:
            page.draw_circle(pt(xy(pad.GetPosition())),2.2*72/25.4,color=(.2,.2,.2),width=.5)
for ref,(name,count) in ports.items():
    polygon(contour(board.FindFootprintByReference(ref).GetCourtyard(pcb.F_Cu)),(.35,.35,.35))
    polygon(housings[name],(.08,.32,.50),(.8,.89,.95))
    polygon(corridors[name],(.16,.40,.26),(.84,.94,.88),"[3 2]")
    center=housings[name].centroid
    page.insert_text(pt((center.x-2,center.y)),name,fontsize=6)
for ref,label in (("Q1103","Q1103 below"),("J801","SD"),("J1201","USB")):
    fp=board.FindFootprintByReference(ref); c=contour(fp.GetCourtyard(fp.GetLayer()))
    polygon(c,(.52,.32,.15),dashed="[2 2]")
    page.insert_text(pt((c.centroid.x-5,c.centroid.y)),label,fontsize=6)
polygon(rf_clear,(.44,.20,.51),dashed="[3 2]")
page.insert_text(pt((rf_clear.centroid.x-4,rf_clear.centroid.y)), "RF clear",fontsize=6)
polygon(card,(.60,.28,.12),dashed="[2 2]")
for y,line in enumerate((
    "Blue shows mated housing allowance. Green shows free wire before a tie, twist or forced bend.",
    "The connector drawing specifies 11.0 mm above the PCB for latch operation.",
    "Purple marks the radio antenna keepout. The card projects 4.425 mm past the edge when ejected.",
    "Allow additional room for fingers, USB plug, GNSS antenna lead, cable strain relief and case walls.",
    "The board outline includes the rear-mounted transistor extension. Check underside standoffs and clearance.",
    "This is a planar fit check. Match to the actual case and cable set before fixing the mount.",
)):
    page.insert_text((42,520+y*15),line,fontsize=8.5)
x,y=42,630
page.draw_line((x,y),(x+50*72/25.4,y),width=1)
for xx in (x,x+50*72/25.4):page.draw_line((xx,y-3),(xx,y+3))
page.insert_text((x,y+15),"50.0 mm scale bar",fontsize=9)
doc.save(args.out/"mated-fit.pdf",no_new_id=True)
