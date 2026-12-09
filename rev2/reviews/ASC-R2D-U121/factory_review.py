"""Export E3 engineering review drawings from the editable trial. Electrical release remains on hold."""
import csv
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
E2=HERE.parent / "ASC-R2D-power-eco"
TOOLS=HERE.parents[1] / "ASC-R2D/tools"
sys.path.insert(0,str(TOOLS))
from factory_stencil import build_factory_films
from export_electrical_test import export
from replay import bind, read_csv

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    cli=os.getenv("KICAD_CLI","kicad-cli")
    pcb_python=os.environ["KICAD_PYTHON"]
    def call(*cmd,**kw):
        subprocess.run(cmd,check=True,**kw)
    with TemporaryDirectory() as temp:
        temp=Path(temp)
        with ZipFile(HERE/"editable-PWR-E3.zip") as z:
            z.extractall(temp)
        board=temp/"cad/GR86_Rev1.kicad_pcb"
        sch=board.with_suffix(".kicad_sch")
        xml=temp/"native.xml"
        call(cli,"sch","export","netlist","--format","kicadxml","-o",xml,sch)
        bind(xml,HERE/"RFQ/BOM.csv")
        shutil.copyfile(HERE/"RFQ/BOM.csv",out/"BOM.csv")
        call(cli,"sch","export","pdf","-o",out/"schematic.pdf",sch)
        call(cli,"sch","export","pdf","--pages","3,4","-o",out/"input-and-5V.pdf",sch)
        pos=temp/"native-pos.csv"
        call(cli,"pcb","export","pos","--exclude-dnp","--format","csv","--units","mm","--side","both","-o",pos,board)
        footprint_rows=read_csv(out/"BOM.csv")
        fitted={ref:r for r in footprint_rows for ref in r["Designator"].split(",")}
        placements=[]
        for p in read_csv(pos):
            if p["Ref"] not in fitted:
                continue
            b=fitted[p["Ref"]]
            if b["Comment"]!=p["Val"] or b["Footprint"].split(":")[-1]!=p["Package"]:
                raise ValueError("Schematic/board population mismatch at "+p["Ref"])
            placements.append({"Designator":p["Ref"],"Mid X":p["PosX"]+"mm","Mid Y":p["PosY"]+"mm",
                               "Layer":p["Side"].capitalize(),"Rotation":p["Rot"]})
        if {r["Designator"] for r in placements}!=set(fitted):
            raise ValueError("Missing placements")
        with (out/"CPL.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,placements[0].keys(),lineterminator="\n")
            w.writeheader()
            w.writerows(sorted(placements,key=lambda x:x["Designator"]))
        call(pcb_python,TOOLS/"datums.py",board,out/"CPL.csv",out/"placement-datums.csv")
        film=temp/"films"
        film.mkdir()
        call(cli,"pcb","export","gerbers","--layers","F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
             "--subtract-soldermask","-o",str(film)+os.sep,board)
        call(cli,"pcb","export","drill","--format","excellon","--drill-origin","absolute",
             "--excellon-separate-th","--excellon-units","mm","-o",str(film)+os.sep,board)
        if len(list(film.iterdir()))!=14:
            raise ValueError("Incomplete film/drill export")
        with ZipFile(out/"native-films.zip","w",ZIP_DEFLATED) as z:
            for p in sorted(film.iterdir()):
                z.write(p,p.name)
        build_factory_films(out/"native-films.zip",out/"DFM-only-factory-films.zip")
        export(board,out/"electrical-test.d356",cli)
        for name in ("assembly_views.py","fit_sheet.py"):
            shutil.copyfile(TOOLS/name,temp/name)
        call("patch","-s","-p4","-i",E2/"assembly-drawings.patch",cwd=temp)
        for name in ("assembly_views.py","fit_sheet.py"):
            p=temp/name
            text=p.read_text().replace("PWR-E2","PWR-E3").replace('focus = ["C132"','focus = ["R110","R121","C132"')
            if name=="assembly_views.py" and os.getenv("ASSEMBLY_KICAD_MAJOR","9")=="10":
                text=text.replace("GetBoardPolygonOutlines(outline)","GetBoardPolygonOutlines(outline, False)")
            p.write_text(text)
        call(os.getenv("ASSEMBLY_PYTHON",pcb_python),temp/"assembly_views.py",board,out/"placement-datums.csv",
             out/"assembly-orientation.pdf","--pdf-lib",os.environ["PDF_LIB"])
        call(pcb_python,temp/"fit_sheet.py",board,out/"enclosure-fit.pdf")
    (out/"SHA256SUMS").write_text("".join(
        hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n" for p in sorted(out.iterdir())
        if p.is_file() and p.name!="SHA256SUMS"))
if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
