"""Draw side-correct placement landmarks plus individual critical pin-1 orientations."""
import argparse
import csv
from pathlib import Path
import sys
import pcbnew as pcb

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("board", type=Path)
parser.add_argument("datums", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--pdf-lib", type=Path)
args = parser.parse_args()
if args.pdf_lib:
    sys.path.insert(0,str(args.pdf_lib))
import pymupdf as pdf

board = pcb.LoadBoard(str(args.board))
with args.datums.open() as f:
    datums = {r["reference"]:r for r in csv.DictReader(f)}
outline = pcb.SHAPE_POLY_SET()
if not board.GetBoardPolygonOutlines(outline) or outline.OutlineCount() != 1:
    raise ValueError("Expected one outline")

def points(chain):
    return [(pcb.ToMM(p.x), pcb.ToMM(p.y)) for p in (chain.CPoint(i) for i in range(chain.PointCount()))]

def draw(page, pts, transform, color, fill=None, width=.5):
    seq = [transform(x,y) for x,y in pts]
    page.draw_polyline(seq+[seq[0]], color=color, fill=fill, width=width)

edge = points(outline.Outline(0))
xlo, xhi = min(x for x,y in edge), max(x for x,y in edge)
ylo = min(y for x,y in edge)
doc = pdf.open()
focus = ["U201","J801","J1201","U1101","Q1103","U1103","U1401","L1401","U601","U1001","U1301","U301","U1002","U151","L151","U121","L121","D121","F101","F1101","F1","J701","J705","J706","C162","C206"]
for side in ("Top","Bottom"):
    flip = -1 if side=="Bottom" else 1
    def transform(x,y):
        return (42 + (x-xlo if flip==1 else xhi-x)*4.25, 100+(y-ylo)*4.25)
    page = doc.new_page(width=612,height=792)
    page.insert_text((42,48),f"ASC-R2C   {side} assembly",fontsize=21)
    page.insert_text((42,69),"Looking at the fitted side. Blue outlines mark the components detailed below.",fontsize=9)
    draw(page,edge,transform,(.20,.24,.29),(.97,.97,.97))
    side_refs=[ref for ref,d in datums.items() if d["side"]==side]
    for ref in sorted(side_refs,key=lambda ref: ref in focus):
        fp=board.FindFootprintByReference(ref)
        court=fp.GetCourtyard(fp.GetLayer())
        if not court.OutlineCount():
            raise ValueError(ref)
        for i in range(court.OutlineCount()):
            draw(page,points(court.Outline(i)),transform,(.12,.30,.50) if ref in focus else (.63,.64,.66),width=.8 if ref in focus else .4)
        if ref in focus:
            d=datums[ref]
            page.draw_circle(transform(float(d["contact_x_mm"]),-float(d["contact_y_mm"])),2.1,
                             color=(.73,.19,.11),fill=(.73,.19,.11),width=.4)
    page.insert_text((42,576),f"{len(side_refs)} factory placements. Red dot marks the listed copper contact.",fontsize=10)
    detail=[r for r in focus if r in side_refs]
    for i,ref in enumerate(detail):
        d=datums[ref]
        page.insert_text((42,596+i*11),f"{ref:<8} {d['contact']:>2}  {d['contact_net']:<23} native {float(d['native_degrees']):>7.1f} deg",fontname="cour",fontsize=8)
    page.insert_text((42,760),"Placement CSV uses top-view coordinates on both sides. Confirm feeder rotation in the supplier preview.",fontsize=8)
if not set(focus) <= set(datums):
    raise ValueError(set(focus)-set(datums))
for start in range(0,len(focus),6):
    page=doc.new_page(width=612,height=792)
    page.insert_text((42,46),"Critical placement orientations",fontsize=19)
    page.insert_text((42,64),"Fitted-side view. Brown is copper. Red marks the named pad, relative to the native placement center (+).",fontsize=8)
    for i,ref in enumerate(focus[start:start+6]):
        col,row=i%2,i//2
        x,y=42+270*col,96+217*row
        d=datums[ref]; fp=board.FindFootprintByReference(ref)
        court=points(fp.GetCourtyard(fp.GetLayer()).Outline(0))
        xc,yc=float(d["center_x_mm"]),-float(d["center_y_mm"])
        radius_x=max(abs(a-xc) for a,b in court); radius_y=max(abs(b-yc) for a,b in court)
        scale=min(108/radius_x,65/radius_y)
        flip=-1 if d["side"]=="Bottom" else 1
        def local(a,b):
            return (x+117+flip*(a-xc)*scale,y+93+(b-yc)*scale)
        page.insert_text((x,y),f"{ref}   {d['side']}",fontsize=12)
        draw(page,court,local,(.2,.32,.44))
        for pad in fp.Pads():
            if not pad.IsOnLayer(fp.GetLayer()):
                continue
            shape=pcb.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(shape,fp.GetLayer(),0,pcb.FromMM(.015),pcb.ERROR_INSIDE)
            for j in range(shape.OutlineCount()):
                draw(page,points(shape.Outline(j)),local,(.5,.37,.22),(.89,.79,.66),width=.3)
        cx,cy=local(xc,yc)
        page.draw_line((cx-3,cy),(cx+3,cy),color=(.1,.1,.1))
        page.draw_line((cx,cy-3),(cx,cy+3),color=(.1,.1,.1))
        pos=local(float(d["contact_x_mm"]),-float(d["contact_y_mm"]))
        page.draw_circle(pos,2.2,color=(.75,.12,.08),fill=(.75,.12,.08),width=.3)
        page.insert_text((x,y+173),f"Pad {d['contact']}   {d['contact_net']}",fontsize=9)
        page.insert_text((x,y+189),f"Top-view native rotation  {float(d['native_degrees']):g} degrees",fontsize=8)
doc.save(args.output,deflate=True,no_new_id=True)
