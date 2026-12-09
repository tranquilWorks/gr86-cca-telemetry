"""Plot solder-mask openings and paste deposits from the exact supplier films."""
import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from gerbonara import GerberFile
from gerbonara.utils import MM
import pymupdf as pdf


def run(archive, datums, destination):
    layers = [(".gts", "Top", "Soldermask", "Negative"), (".gbs", "Bot", "Soldermask", "Negative"),
              (".gtp", "Top", "Paste", "Positive"), (".gbp", "Bot", "Paste", "Positive")]
    with datums.open(newline="") as stream:
        locations = {r["reference"]:r for r in csv.DictReader(stream)}
    with TemporaryDirectory() as tmp, ZipFile(archive) as files, pdf.open() as doc:
        def get(suffix):
            name, = (n for n in files.namelist() if n.endswith(suffix))
            target = Path(tmp)/Path(name).name
            target.write_bytes(files.read(name))
            return target
        edge = GerberFile.open(get(".gm1"))
        all_bounds = edge.bounding_box()
        films = {}
        toc = []

        def svg_view(page, film, area, bounds, full=False):
            svg = ET.fromstring(str(film.to_svg(force_bounds=bounds, margin=1 if full else 0, fg="#15475b")))
            if full:
                group=svg.find("{http://www.w3.org/2000/svg}g")
                for shape in edge.svg_objects(svg_unit=MM,fg="#be5429"):
                    group.append(ET.fromstring(str(shape)))
            ET.register_namespace("", "http://www.w3.org/2000/svg")
            with pdf.open(stream=ET.tostring(svg),filetype="svg") as vector:
                with pdf.open(stream=vector.convert_to_pdf(),filetype="pdf") as drawing:
                    page.show_pdf_page(area,drawing,0)

        for number,(ext,side,function,polarity) in enumerate(layers,1):
            file=get(ext)
            raw=file.read_text()
            if f"%TF.FileFunction,{function},{side}*%" not in raw or f"%TF.FilePolarity,{polarity}*%" not in raw:
                raise ValueError(f"{ext} Gerber side, function or polarity differs")
            films[ext]=GerberFile.open(file)
            name=("Front" if side=="Top" else "Back")+(" mask openings" if function=="Soldermask" else " stencil apertures")
            toc.append([1,name,number])
            page=doc.new_page(width=792,height=612)
            page.insert_text((36,40),name,fontsize=19,fontname="hebo")
            page.insert_text((36,61),"ASC-R2D   /   Viewed through the board from above   /   Factory X2 artwork",fontsize=10)
            svg_view(page,films[ext],pdf.Rect(36,75,756,563),all_bounds,True)
            desc="Dark shows exposed areas of the negative solder-mask film." if function=="Soldermask" else "Dark shows printed paste apertures in the positive stencil film."
            page.insert_text((36,589),desc+" Orange marks the board edge.",fontsize=10)
        page=doc.new_page(width=792,height=612)
        toc.append([1,"Critical aperture details",5])
        page.insert_text((30,40),"Critical aperture details",fontsize=19,fontname="hebo")
        page.insert_text((30,61),"Each pair uses identical board coordinates and scale. Upper/lower views show the mask opening and paste aperture.",fontsize=10)
        for j,(ref,half) in enumerate([("U201",9.5),("U1301",2.3),("J1201",6.3)]):
            d=locations[ref]
            xc,yc=float(d["center_x_mm"]),float(d["center_y_mm"])
            bounds=((xc-half,yc-half),(xc+half,yc+half))
            top=d["side"]=="Top"
            x=34+j*252
            page.insert_text((x,94),f"{ref}   {d['side']}",fontsize=13,fontname="hebo")
            for iy,ext in enumerate((".gts" if top else ".gbs",".gtp" if top else ".gbp")):
                y=107+iy*223
                page.draw_rect(pdf.Rect(x,y,x+215,y+202),color=(.77,.80,.82),width=.5)
                svg_view(page,films[ext],pdf.Rect(x+7,y+5,x+208,y+197),bounds)
            page.insert_text((x,550),f"Field width {2*half:g} mm",fontsize=9)
        page.insert_text((30,584),"Compare the WROOM center windows, IMU shared mask openings and USB shell paste with JLC's actual process preview.",fontsize=10)
        doc.set_toc(toc)
        doc.save(destination,garbage=4,deflate=True,no_new_id=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","datums","output"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    run(args.archive,args.datums,args.output)
