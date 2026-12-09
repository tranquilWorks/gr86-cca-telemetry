"""Plot the issued legend films from the component side and enumerate service pads from native copper."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pcbnew as pcb
for variable in ("CAM_LIB","PDF_LIB"):
    if os.getenv(variable):
        sys.path.insert(0,os.environ[variable])
sys.path.insert(0,str(Path(__file__).parent))
import pymupdf as pdf
from gerbonara import GerberFile
from gerbonara.utils import MM
from shapely.geometry import box
from cam_geometry import flatten

ROOT=Path(__file__).resolve().parents[1]


def normalize(data):
    return re.sub(rb'\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[+-]\d\d:?\d\d|Z)?',b'TIMESTAMP',data)


def plot(page, film, edge, bounds, flip):
    svg=ET.fromstring(str(film.to_svg(force_bounds=bounds,fg="black",bg="white")))
    outline=ET.fromstring(str(edge.to_svg(force_bounds=bounds,fg="#828282",bg=None)))
    for group in outline:
        for path in group.iter():
            if "stroke-width" in path.attrib:
                path.set("stroke-width","0.16")
        svg.append(group)
    with pdf.open(stream=ET.tostring(svg),filetype="svg") as picture:
        with pdf.open(stream=picture.convert_to_pdf(),filetype="pdf") as vector:
            rect=pdf.Rect(35,91,562,572)
            # SVG from Gerbonara is top-view. Reflect the mapped page as a unit for bottom viewing.
            page.show_pdf_page(rect,vector,0)
            if flip:
                xref=page.get_contents()[-1]
                stream=page.parent.xref_stream(xref)
                page.parent.update_stream(xref,b"q -1 0 0 1 597 0 cm "+stream+b" Q")


def run(parent):
    board=pcb.LoadBoard(str(ROOT/"cad/GR86_Rev1.kicad_pcb"))
    legend={t.GetText():t for t in board.GetDrawings() if isinstance(t,pcb.PCB_TEXT)}
    rows=[]
    for part in sorted(board.GetFootprints(),key=lambda f:f.GetReference()):
        ref=part.GetReference()
        if not ref.startswith("TP"):
            continue
        pad,=part.Pads()
        side="Top" if pad.IsOnLayer(pcb.F_Mask) else "Bottom"
        silk=pcb.F_SilkS if side=="Top" else pcb.B_SilkS
        label=legend.get("502 MID" if ref=="TP502" else ref[2:])
        printed=[]
        field=part.Reference()
        if field.IsVisible() and field.GetLayer()==silk:
            printed.append(ref)
        if label and label.GetLayer()==silk:
            printed.append(label.GetText())
        if not printed:
            raise ValueError(f"Missing same-side service label at {ref}")
        xy=pad.GetPosition()
        rows.append([ref,pad.GetNetname(),side,round(xy.x/1e6,4),round(xy.y/1e6,4)," / ".join(printed)])
    with (ROOT/"assembly/test-points.csv").open("w") as out:
        writer=csv.writer(out,lineterminator="\n")
        writer.writerow(["reference","net","probe_side","native_x_mm","native_y_mm","same_side_native_label"])
        writer.writerows(rows)
    info={}
    names=("Grind2Grid LLC","Kian Bianco","MAIN","GPS ANT","PROG","502 MID")
    with TemporaryDirectory() as tmp,ZipFile(parent) as before,ZipFile(ROOT/"manufacturing/Factory-Gerbers-and-drills.zip") as current,pdf.open() as doc:
        temp=Path(tmp)
        for archive,sub in ((before,"old"),(current,"new")):
            archive.extractall(temp/sub)
        if set(before.namelist())!=set(current.namelist()):
            raise ValueError("Different CAM file set")
        unchanged=[]
        for file in current.namelist():
            if not file.endswith((".gbo",".gto")):
                if normalize(before.read(file))!=normalize(current.read(file)):
                    raise ValueError(f"Non-legend fabrication input changed: {file}")
                unchanged.append(file)
        def film(folder,suffix):
            p,=(temp/folder).glob("*."+suffix)
            return GerberFile.open(p)
        edge=film("new","gm1")
        bounds=edge.bounding_box(MM)
        for side,layer,suf,mask in (("Top",pcb.F_SilkS,"gto","gts"),("Bottom",pcb.B_SilkS,"gbo","gbs")):
            old,actual,openings=film("old",suf),film("new",suf),film("new",mask)
            for name in names:
                t=legend[name]
                if t.GetLayer()!=layer:
                    continue
                q=t.GetBoundingBox()
                win=box(q.GetLeft()/1e6-.1,-q.GetBottom()/1e6-.1,q.GetRight()/1e6+.1,-q.GetTop()/1e6+.1)
                new_strokes=flatten(actual,win).difference(flatten(old,win))
                removed=flatten(old,win).difference(flatten(actual,win)).area
                overlap=new_strokes.intersection(flatten(openings,win)).area
                if new_strokes.area<1 or removed>.00001 or overlap>.00001:
                    raise ValueError((name,new_strokes.area,removed,overlap))
                info[name]=dict(side=side,added_ink_mm2=round(new_strokes.area,4),
                                removed_ink_mm2=round(removed,6),added_ink_on_openings_mm2=round(overlap,6))
            page=doc.new_page(width=597,height=700)
            page.insert_text((35,39),f"ASC-R2B   |   {side} service legend",fontsize=22)
            page.insert_text((35,63),"View toward the fitted face. Black is factory legend. Grey is the routed board outline.",fontsize=9)
            plot(page,actual,edge,bounds,side=="Bottom")
            page.insert_text((35,604),"D601  PWR    +3V3 present                     D605  SYS    GPIO47, active high",fontsize=11)
            page.insert_text((35,627),"J201   programming fixture      J401   external GNSS antenna      F1   MAIN / H2 harness",fontsize=10)
        for start in range(0,len(rows),36):
            page=doc.new_page(width=597,height=700)
            page.insert_text((35,42),"Service probes",fontsize=22)
            page.insert_text((35,64),"Native X right, Y down, top-view millimetres on both faces. Probe the side specified.",fontsize=10)
            page.insert_text((35,93),"Ref     Net                          Face       X mm     Y mm    Board text",fontname="cour",fontsize=9)
            for i,(ref,net,side,x,y,label) in enumerate(rows[start:start+36]):
                page.insert_text((35,114+15*i),f"{ref:<7} {net:<29}{side:<8}{x:8.3f} {y:8.3f}    {label}",fontname="cour",fontsize=9)
        doc.save(ROOT/"drawings/service-legend.pdf",garbage=4,deflate=True,no_new_id=True)
    return dict(parent_factory_archive_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),native_test_points=len(rows),
                films_with_matching_commands_except_dates=unchanged,verified_new_legend=info)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("previous_factory_zip",type=Path)
    print(json.dumps(run(cli.parse_args().previous_factory_zip),indent=2))
