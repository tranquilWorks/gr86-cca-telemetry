"""Reconcile two native projects, with both sides read by the same KiCad build.

No external renderer needed. Compare the plotted HOLD packages in their stated
coordinate frames. Display simplification is confined to the change atlas.
"""
from collections import Counter, defaultdict
import difflib
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as XML
from zipfile import ZipFile
import numpy as np
import shapely as sh
from gerbonara import GerberFile
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from results import HOME,BASE,require,read,table,output,sha

sys.path.insert(0,str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape, components
from drill_artwork import read_excellon

root=Path(sys.argv[1]).resolve()
stage=root/"review"
before=stage/"control"
dest=HOME/"checks/review"
dest.mkdir(exist_ok=True,parents=True)
stem="GR86_Rev1"
sheets=json.loads((HOME/"checks/drawings.json").read_text())["sheets"]
old,new=BASE,HOME
v0,v1="E911","E912"
ink,sea,rust,quiet,blue,light="#142D40","#007971","#BC452A","#485F6E","#2563A8","#D8E4E9"
bold="Helvetica-Bold"
mono="Courier"
paper="#F4F8F9"


def pdf(*a):
    driver=([os.environ["POP"]] if os.getenv("POP") else [])
    subprocess.run([*driver,*a],check=True)


def load(path):
    return json.loads(path.read_text())


def native(folder,work):
    data=load(work/"evidence/board.json")
    parts=load(folder/"parts.json")
    net={}
    model=XML.parse(folder/"checks/native.xml")
    pages={}
    for part in model.findall("components/comp"):
        ref=part.attrib["ref"]
        require(ref not in net,ref)
        net[ref]={}
        pages[ref]=part.find("sheetpath").attrib["names"].strip("/")
    for signal in model.findall("nets/net"):
        for el in signal.findall("node"):
            pins=net[el.attrib["ref"]]
            require(el.attrib["pin"] not in pins,"XML pin duplicated")
            pins[el.attrib["pin"]]=signal.attrib["name"]
    require(parts.keys()==net.keys() and len(parts)==414,"schematic count")
    require(len(data["fp"])==420 and all(r.startswith("MH") for r in data["fp"].keys()-parts.keys()),"board count")
    allpads=defaultdict(list)
    for p in data["p"]:
        ref=p["ref"]
        if p["num"]:
            require(p["n"]==net[ref][p["num"]],("CAD pad",ref,p["num"]))
        allpads[ref].append(p)
    info={}
    for ref,p in data["fp"].items():
        pads=allpads[ref]
        ports=net.get(ref,{})
        require(ports=={t["num"]:t["n"] for t in pads if t["num"]},ref)
        doc=parts.get(ref,{})
        if doc:
            require(p["part"]==doc["Footprint"],("footprint",ref))
        info[ref]=dict(sheet=pages.get(ref,""),mpn=doc.get("MPN",""),code=doc.get("LCSC",""),
            value=p["value"],footprint=p["part"],owner=doc.get("Assembly","mechanical"),
            DNP=p["dnp"],no_BOM=p["exc"],no_pos=p["nopos"],face=("Top" if p["l"]==0 else "Bottom"),
            X_mm=p["xy"][0],Y_mm=p["xy"][1],angle_deg=p["angle"],
            pins=" / ".join(k+"="+ports[k] for k in sorted(ports)),
            pads=hashlib.sha256("\n".join(sorted(json.dumps(q,sort_keys=True) for q in pads)).encode()).hexdigest())
    return data,net,info


def compare():
    # Repeat the extraction on the sealed control using the same Python bindings.
    (before/"cad").mkdir(parents=True,exist_ok=True)
    (before/"evidence").mkdir(exist_ok=True)
    for ext in (".kicad_pro",".kicad_pcb",".kicad_dru"):
        shutil.copyfile(old/"cad"/(stem+ext),before/"cad"/(stem+ext))
    subprocess.run([os.environ["PY"],root/"extract.py"],cwd=before,check=True)
    a,pins0,A=native(old,before)
    b,pins1,B=native(new,root)
    pose=("X_mm","Y_mm","angle_deg","face")
    edits=[]
    delta=[]
    for ref in sorted(A.keys()|B.keys()):
        prior,now=A.get(ref,{}),B.get(ref,{})
        effects=[k for k in prior if prior[k]!=now.get(k)]
        if not prior:effects=["added"]
        if not now:effects=["removed"]
        if effects:
            edits.append(dict(ref=ref,sheet=now.get("sheet",prior.get("sheet")),fields=" ".join(effects),
                  **{v+"_"+k:t.get(k,"") for k in list(now or prior) for v,t in ((v0,prior),(v1,now)) if k!="sheet"}))
        f,g=pins0.get(ref,{}),pins1.get(ref,{})
        for pad in sorted(f.keys()|g.keys()):
            if f.get(pad)!=g.get(pad):
                delta.append(dict(ref=ref,pin=pad,E911=f.get(pad,""),E912=g.get(pad,"")))
    require({t["ref"] for t in delta}==set("C1401 C165 C168 R156 R159 R180 U152 U154 U403".split()),"netlist change")
    require(A.keys()-B.keys()=={"C165","R180"} and B.keys()-A.keys()=={"C168","U154"},"position changes")
    move=[r for r in sorted(A.keys()&B.keys()) if any(A[r][k]!=B[r][k] for k in pose)]
    require(len(move)==32 and {r for r in move if A[r]["face"]!=B[r]["face"]}=={"C1401","R159"},"placements")
    table(dest/"pins.csv",delta)
    table(dest/"positions.csv",edits)
    # Compare multiplicities as well as coordinates, using oriented endpoints.
    tracks=[]
    stats={}
    for k,desc in (("t","track"),("v","via")):
        x,y=(Counter(json.dumps(t,sort_keys=True) for t in z[k]) for z in (a,b))
        common=(x&y).total()
        require(common==(4756 if k=="t" else 786),"copper change")
        stats[desc]=dict(E911=x.total(),kept=common,E912=y.total())
        for action,items in (("remove",x-y),("add",y-x)):
            for token in sorted(items.elements()):
                t=json.loads(token)
                require("USB_D" not in t["n"],"USB conductors changed")
                aa,bb=(t["a"],t["b"]) if k=="t" else (t["xy"],["",""])
                tracks.append(dict(conductor=desc,action=action,net=t["n"],layer=1+t["l"] if k=="t" else "through",
                        X1=aa[0],Y1=aa[1],X2=bb[0],Y2=bb[1],width_mm=t["w"],drill_mm=t.get("d",""),
                        length_mm=round(math.dist(aa,bb),6) if k=="t" else ""))
    table(dest/"routing.csv",tracks)
    def zones(doc):
        return Counter(json.dumps({k:v for k,v in z.items() if k!="fill"},sort_keys=True) for z in doc["z"])
    require(zones(a)==zones(b) and len(a["z"])==79,"zone boundary or keepout")
    for r in A:
        if r.startswith("MH"):require(A[r]==B[r],"mounting land")
    pro=[(d/"cad"/(stem+".kicad_pro")).read_text() for d in (old,new)]
    changes=list(difflib.unified_diff(*(s.splitlines(True) for s in pro),fromfile=v0,tofile=v1))
    require(len([s for s in changes if s[0] in "+-" and "TPS22953" in s])==2,"PG clarification")
    x,y=map(json.loads,pro)
    for item in (x,y):
        ex,=item["erc"]["erc_exclusions"]
        ex[1]="same"
    require(x==y,"rules changed")
    (dest/"project.diff").write_text("".join(changes))
    rules=[{f.name:sha(f) for f in (d/"cad").glob("*.kicad_dru")} for d in (old,new)]
    require(rules[0]==rules[1]=={stem+".kicad_dru":"bd9906d3adee94d613ebc8c6d48caef7b096903cf19c28a6432312b925fa5e17"},"rule deck")
    require(len(edits)==109 and len(delta)==15 and len(tracks)==837,"unreviewed CAD change")
    return b,edits,dict(rule_deck=rules[0],changes=len(edits),poses=move,pin_rows=len(delta),zones=79,
        net_entries=[sum(len(z) for z in p.values()) for p in (pins0,pins1)],**stats)


LAYER=[
    ("gtl","L1  /  Top copper"),("g1","L2  /  Ground return"),("g2","L3  /  Inner copper"),
    ("g3","L4  /  Inner copper"),("g4","L5  /  Ground return"),("gbl","L6  /  Bottom copper"),
    ("gts","Top mask openings"),("gbs","Bottom mask openings"),("gtp","Top stencil"),
    ("gbp","Bottom stencil"),("gto","Top legend"),("gbo","Bottom legend"),
    ("PTH","Plated drills and slots"),("NPTH","Non-plated drills and slots")]


def unpack(folder,name):
    out=stage/name
    out.mkdir(exist_ok=True)
    index={}
    with ZipFile(folder/"checks/plots-HOLD.zip") as src:
        require(len(src.namelist())==15,"film count")
        for path in src.namelist():
            p=Path(path)
            require(p.parent==Path("HOLD"),"film identity")
            key=p.suffix[1:] if p.suffix!=".drl" else p.stem.split("-")[-1]
            require(key not in index,"duplicate layer")
            index[key]=out/p.name
            index[key].write_bytes(src.read(path))
    require(index.keys()=={k for k,_ in LAYER}|{"gm1"},"layer inventory")
    return index


def shape(item,layer):
    from gerbonara.graphic_objects import Arc
    from gerbonara.utils import MM,approximate_arc
    # Some legend strokes have a radius exactly half their line width.
    # An annular sector then has a zero-radius inner arc. Offset the
    # centreline directly, with the same round ends as the drawing tool.
    if not isinstance(item,Arc) or layer not in (".gto",".gbo"):
        return object_shape(item)
    a,=item.to_primitives(MM)
    curve=sh.LineString(list(approximate_arc(a.cx,a.cy,a.x1,a.y1,a.x2,a.y2,
                        a.clockwise,max_error=.00002)))
    require(curve.length>0 and a.width>0,"legend arc")
    return curve.buffer(a.width/2,quad_segs=64)


def filled(path):
    if path.suffix==".drl":
        cuts=read_excellon(path,path.stem.split("-")[-1],6)
        def tool(t):
            obj=sh.Point(t.start) if t.start==t.end else sh.LineString((t.start,t.end))
            return obj.buffer(t.diameter*.5,quad_segs=32)
        return sh.union_all([tool(t) for t in cuts])
    # Apply the file's draw/clear order, merging only adjacent objects
    # of the same polarity. Compare Gerber artwork before subtracting drills.
    from itertools import groupby
    result=sh.GeometryCollection()
    for dark,group in groupby(GerberFile.open(path).objects,key=lambda q:q.polarity_dark):
        patch=sh.union_all([shape(g,path.suffix) for g in group])
        result=(result.union(patch) if dark else result.difference(patch))
    return result


def extract():
    # Regenerate in every fresh run. WKB files are private intermediates
    # so reviewers can rerender without altering the plotted films.
    a,b=unpack(old,v0),unpack(new,v1)
    rows=[]
    for k,name in [("gm1","Outline"),*LAYER]:
        x,y=filled(a[k]),filled(b[k])
        require(x.is_valid and y.is_valid and not x.is_empty and not y.is_empty,k)
        common=x.intersection(y)
        drop=x.difference(y)
        add=y.difference(x)
        for key,part in (("shared",common),("retired",drop),("new",add)):
            (stage/(k+"-"+key+".wkb")).write_bytes(sh.to_wkb(part))
        require(abs(x.area-common.area-drop.area)<1.e-5 and abs(y.area-common.area-add.area)<1.e-5,"area conservation")
        if k=="gm1":require(x.equals(y),"board outline")
        if k=="NPTH":
            # Two pegs each on F1 and J706 move 10 um to the specified
            # 2.15 mm offset. No tooling, mounting or other holes move.
            first,last=[Counter(t.coordinates() for t in read_excellon(path,"NPTH",6)) for path in (a[k],b[k])]
            def pegs(dy):
                return Counter((3.,u,round(v+dy,2),u,round(v+dy,2))
                      for u,v in ((3.98,-10.65),(3.98,-21.35),(5.38,-56.25),(5.38,-60.95)))
            require(first.total()==last.total()==21 and first-last==pegs(.01) and last-first==pegs(0.),
                    "non-plated holes other than the four peg corrections")
        rows.append(dict(layer=k,description=name,E911_mm2=round(x.area,6),E912_mm2=round(y.area,6),
            removed_mm2=round(drop.area,6),added_mm2=round(add.area,6),common_mm2=round(common.area,6),
            before_sha256=sha(a[k]),after_sha256=sha(b[k])))
        print(name,rows[-1]["removed_mm2"],rows[-1]["added_mm2"],flush=True)
    table(dest/"films.csv",rows)
    return rows


def sheets_readback():
    for folder,tag,doc in ((old,v0,"E9-schematics.pdf"),(new,v1,"E912-schematics.pdf")):
        name=stage/tag
        pdf("pdftotext","-layout",folder/doc,name/"sheets.txt")
        pages=(name/"sheets.txt").read_text().strip().split("\f")
        require(len(pages)==len(sheets)==21,"schematic count")
        for page,text in enumerate(pages,1):
            require(f"SHEET {page:02} / 21" in " ".join(text.split()),(name,page))
        pdf("pdftoppm","-gray","-scale-to","3100","-png",folder/doc,name/"sch")
        require(len(list(name.glob("sch-*.png")))==21,"raster count")


def sheet_graphic(index):
    # Register by full sheet boundary only. Preserve any title or border change.
    images=[Image.open(stage/tag/f"sch-{index}.png").convert("L") for tag in (v0,v1)]
    require(images[0].size==images[1].size and images[0].width==3100,index)
    mask=[np.asarray(pic,dtype=np.uint8)<225 for pic in images]
    keys=mask[0].astype(np.uint8)+2*mask[1].astype(np.uint8)
    dark=np.bincount(keys.ravel(),minlength=4)
    require(dark[3]>10000 and dark[1]+dark[2]>0,index)
    out=Image.fromarray(keys)
    palette=[]
    for col in ("#FFFFFF",rust,sea,"#ABB9C2"):palette.extend(bytes.fromhex(col[1:]))
    out.putpalette(palette)
    return out.convert("RGB"),[int(x) for x in dark]



def page(path,pts,title):
    c=Canvas(str(path),pagesize=pts,invariant=1,pageCompression=1)
    c.setTitle("GR86  /  B3-E9.12  /  "+title)
    c.setAuthor("tranquilWorks")
    c.setCreator("GR86 native revision comparison")
    return c


def text(c,x,y,msg,size=10,fill=ink,font="Helvetica",right=False):
    c.setFillColor(HexColor(fill))
    c.setFont(font,size)
    (c.drawRightString if right else c.drawString)(x,y,msg)


def rule(c,x,y,xx,yy,color=light,w=.6):
    c.setLineWidth(w)
    c.setStrokeColor(HexColor(color))
    c.line(x,y,xx,yy)


def ribbon(c,width,height,i,category,title):
    c.setFillColor(HexColor(sea))
    c.rect(34,height-32,5,12,fill=1,stroke=0)
    text(c,48,height-30,"GR86   /   TELEMETRY CCA    /    REV 2",10,ink,bold)
    text(c,344,height-30,category.upper(),10,sea,bold)
    text(c,width-34,height-30,"B3-E9.12    /    ENGINEERING HOLD",10,rust,bold,True)
    text(c,34,height-61,title,22,ink,bold)
    rule(c,34,height-76,width-34,height-76)
    rule(c,34,39,width-34,39)
    text(c,34,20,"E9.11    /    "+sha(old/"cad"/(stem+".kicad_pcb"))[:16],9,quiet,mono)
    text(c,240,20,"E9.12    /    "+sha(new/"cad"/(stem+".kicad_pcb"))[:16],9,quiet,mono)
    text(c,width-74,20,"REVIEW COPY    /    DO NOT ORDER",9,rust,bold,True)
    text(c,width-34,20,f"{i:02d}",11,ink,bold,True)


def key(c,x,y):
    for dx,t,col in ((0,"Only in E9.11",rust),(114,"Only in E9.12",sea),(228,"In both","#879BA8")):
        c.setFillColor(HexColor(col))
        c.rect(x+dx,y-1,10,10,stroke=0,fill=1)
        text(c,x+dx+15,y,t,10,ink,bold)


def draw(c,g,pt,fill,stroke=None,w=.5):
    if fill:c.setFillColor(HexColor(fill))
    if stroke:c.setStrokeColor(HexColor(stroke))
    c.setLineWidth(w)
    for f in components(g):
        if f.is_empty or f.area<1.e-7:continue
        path=c.beginPath()
        for r in (f.exterior,*f.interiors):
            for i,(x,y) in enumerate(r.coords):
                (path.moveTo if i==0 else path.lineTo)(*pt(x,y))
            path.close()
        c.drawPath(path,stroke=int(bool(stroke)),fill=int(bool(fill)),fillMode=0)


def film(k,mode="shared"):
    return sh.from_wkb((stage/(k+"-"+mode+".wkb")).read_bytes())


def film_book(rows):
    # Vector comparisons are based on plotted files, not PCB screenshots.
    # Never change the Gerber polarity for the bottom face.
    W,H=1080,780
    c=page(dest/"copper-and-films.pdf",(W,H),"PCB and drill comparison")
    def pt(x,y):return (415+6.12*(x-37.6),355+6.12*(y+39.5))
    border=film("gm1")
    for i,((k,name),row) in enumerate(zip(LAYER,rows[1:],strict=True),1):
        c.bookmarkPage(k)
        c.addOutlineEntry(name,k)
        ribbon(c,W,H,i,"Layer comparison",name)
        key(c,37,H-99)
        text(c,W-34,H-99,"Top view of both files. Values in mm. Use the native plot for measurements.",10,quiet,right=True)
        for x in range(-20,100,10):
            a,_=pt(x,0)
            text(c,a-4,664,str(x),8,quiet,mono)
            text(c,a-4,43,str(x),8,quiet,mono)
        for y in range(-80,11,10):
            _,b=pt(0,y)
            text(c,36,b-2,str(y),8,quiet,mono,True)
        for mode,col in (("shared","#B0C0C9" if k not in ("PTH","NPTH") else "#8AA2AE"),("retired",rust),("new",sea)):
            draw(c,film(k,mode).simplify(.004),pt,col)
        draw(c,border.simplify(.003),pt,ink)
        rule(c,804,56,804,654)
        x=825
        text(c,x,634,"Image area",13,sea,bold)
        for j,(col,label,tone) in enumerate((("E911","E9.11",ink),("E912","E9.12",ink),
                ("common","Common",quiet),("removed","Removed",rust),("added","Added",sea))):
            y=603-j*23
            text(c,x,y,label,11,tone)
            text(c,W-35,y,f'{float(row[col+"_mm2"]):,.3f} mm²',11,tone,mono,True)
        rule(c,x,489,W-35,489)
        if k=="NPTH":
            tip=["The F1 and J706 locating holes","move 0.010 mm to the drawing","positions. All six mounting","centres remain unchanged."]
        elif k=="PTH":
            tip=["The drill display shows swept","tool area, including G85 slots.",
                 "Compare the plated and bare","hole reports separately."]
        elif k in ("gtl","gbl","g1","g2","g3","g4"):
            tip=["Copper includes flashes before","drill subtraction. A plane void","can move when a via moves.","Inspect returns on both sides."]
        elif k in ("gtp","gbp"):
            tip=["These are the issued stencil","apertures. Check manual sites","and segmented pads against","the placement split."]
        elif k in ("gts","gbs"):
            tip=["The image marks openings in","the mask. Confirm registration,","web, via treatment and copper","after etch with the fabricator."]
        else:
            tip=["Inspect pin one, orientation and","component identifiers against","the actual assembly and the","matching placement file."]
        for j,(title,body) in enumerate((("How to read this sheet",tip),
                 ("Coordinates",["The lower layers also look down","from the top. X increases right.","Y increases up, matching the","CPL. Fit views on the back","reverse X instead."]),
                 ("Evidence",["films.csv lists both full digests","and areas before display","simplification. The vector view","uses a 0.004 mm tolerance."]))):
            top=459-127*j
            text(c,x,top,title,12,sea,bold)
            for z,s in enumerate(body):text(c,x,top-23-15*z,s,10.5,quiet)
        text(c,x,78,"File IDs    /    SHA-256",10,quiet,bold)
        text(c,x,62,row["before_sha256"][:14]+"  >  "+row["after_sha256"][:14],10,ink,mono)
        c.showPage()
    c.save()


def sheet_book(edits):
    W,H=1260,976
    c=page(dest/"schematic-overlays.pdf",(W,H),"Schematic comparison")
    for k,name in sorted(sheets.items()):
        c.bookmarkPage("p"+k)
        c.addOutlineEntry(k+"   "+name.replace("_"," "),"p"+k)
        count=sum(t["sheet"]==name for t in edits)
        ribbon(c,W,H,int(k),"Electrical comparison",k+"   /   "+name.replace("_"," "))
        key(c,34,H-98)
        text(c,W-34,H-98,
             f"{count} changed position records     /     Includes drawing and title changes     /     Check pins.csv for circuit changes",11,quiet,right=True)
        pic,_=sheet_graphic(k)
        h=810
        w=h*pic.width/pic.height
        c.drawImage(ImageReader(pic),(W-w)/2,49,w,h)
        c.showPage()
    c.save()


def fit(d):
    # Actual A4 physical geometry at 72 points per inch. CAD courtyards,
    # holes and lands are independent of the mesh envelopes in the GLB.
    W,H=A4
    c=page(dest/"fit.pdf",A4,"Actual size fit check")
    view=film("gm1")
    mount={k:f["xy"] for k,f in d["fp"].items() if k.startswith("MH")}
    top_th={t["Designator"] for t in read(new/"assembly/manual.csv") if t["Layer"]=="Top"}
    require(len(top_th)==9 and len(mount)==6,"assembly")
    sites={t["reference"]:t for t in read(new/"checks/fit.csv")}
    require(len(sites)==368 and set(sites)=={"J201","U401",*{r["Designator"] for r in read(new/"assembly/CPL.csv")}},"fit sites")
    for side,i,m in (("Top",1,1),("Bottom",2,-1)):
        c.bookmarkPage(side)
        c.addOutlineEntry(side,side)
        text(c,39,H-41,"GR86   /   TELEMETRY CCA    /    REV 2",10,ink,bold)
        text(c,W-39,H-41,"B3-E9.12   /   FIT CHECK ONLY",10,rust,bold,True)
        rule(c,39,H-55,W-39,H-55)
        text(c,39,H-89,side+" side    /    actual size",22,ink,bold)
        text(c,39,H-111,"Look at the fitted face. " + ("F1 is on the left. X increases to the right." if i==1 else
             "Flip the board about its vertical axis. X increases to the left."),11,quiet)
        text(c,39,H-129,"Print on A4 at 100% with scaling disabled. Verify both 100 mm bars before use.",11,quiet)
        text(c,39,H-161,"LANDS",9,sea,bold)
        text(c,121,H-161,"COURTYARDS",9,quiet,bold)
        text(c,232,H-161,"HEADER COURTYARDS" if i==1 else "X REVERSED",9,blue,bold)
        text(c,394,H-161,"SPECIAL FIT",9,rust,bold)
        x0=W/2
        y0=H-366
        def pt(x,y):
            return x0+m*mm*(x-37.6),y0+mm*(y+39.5)
        draw(c,view,pt,ink)
        for r in sorted(sites):
            if sites[r]["side"]!=side:continue
            color=blue if r in top_th else rust if r in ("U401","C407","J1201","J401","J201") else "#8D9EA9"
            for q in d["fp"][r]["court"]:
                draw(c,sh.Polygon([(x,-y) for x,y in q]),pt,None,color,.50 if color in (rust,blue) else .23)
        for pad in d["p"]:
            if (0 if i==1 else 5) in pad["l"]:
                for q in pad["poly"]:draw(c,sh.Polygon([(x,-y)for x,y in q]),pt,sea)
        for key in ("PTH","NPTH"):
            allholes=film(key).union(film(key,"new"))
            draw(c,allholes,pt,"#FFFFFF",ink,.18)
        for site,(x,y) in sorted(mount.items()):
            u,v=pt(x,-y)
            rule(c,u-3,v,u+3,v,ink,.23)
            rule(c,u,v-3,u,v+3,ink,.23)
        # Two 100 mm calibration bars, outside the geometry.
        bx=x0-50*mm
        by=y0-61*mm
        tx=x0+74*mm
        ty=y0-50*mm
        rule(c,bx,by,bx+100*mm,by,ink)
        rule(c,tx,ty,tx,ty+100*mm,ink)
        for z in range(0,101,10):
            u=bx+z*mm
            v=ty+z*mm
            w=4 if z%50==0 else 2
            rule(c,u,by-w,u,by+w,ink)
            rule(c,tx-w,v,tx+w,v,ink)
            if z in (0,50,100):
                text(c,u-5,by-15,str(z),8,quiet,mono)
                text(c,tx+9,v-2,str(z),8,quiet,mono)
        text(c,39,249,"Physical check",12,sea,bold)
        if i==1:
            body=["Use the six mounting centres and check all nine top-entry headers against the harness.",
                  "Check the fixture under the ceramic bank and clearance around the programming pads.",
                  "Confirm the PA1616D antenna keepout and access to the owner solder joints."]
        else:
            body=["Check the USB shell and plug approach, the four blade slots and both alignment pegs.",
                  "Check C407 from below. Allow for the 12 mm body, actual standoff, support and vent.",
                  "Confirm the U154 pin-one corner and the underside fixture height at the populated sites."]
        for j,line in enumerate(body):
            text(c,39,226-16*j,line,10,ink)
        rule(c,39,176,W-39,176)
        text(c,39,154,"Mounting centres    /    native PCB coordinates in mm, Y down",11,sea,bold)
        for j,(r,(x,y)) in enumerate(sorted(mount.items())):
            text(c,39+(j%2)*268,132-14*(j//2),f"{r:<8} X {x:9.4f}   Y {y:9.4f}",9.4,ink,mono)
        text(c,39,75,"Courtyards are clearance guides. Confirm actual bodies, seating and cable motion on the hardware.",9,quiet)
        rule(c,39,58,W-39,58)
        text(c,39,37,"PCB   "+sha(new/"cad"/(stem+".kicad_pcb"))[:16],9,ink,mono)
        text(c,W-39,37,f"NOT A DRILL TEMPLATE    /    HOLD    /    {i:02}",9,rust,bold,True)
        c.showPage()
    c.save()


def locator(board,edits):
    # Self-contained site and contact directory. No release, networking,
    # persistence or external scripts. Follow KiCad's native positive-Y down.
    def path(q):
        return "M"+" ".join(f"{x:.4f},{y:.4f}"for x,y in q)+"Z"
    parts=load(new/"parts.json")
    pins=load(new/"checks/pins.json")
    contacts={t["reference"]:t["contact"] for t in read(new/"assembly/contact-landmarks.csv")}
    contacts["U401"]="1"
    changes={r["ref"] for r in edits}
    by_ref=defaultdict(list)
    for p in board["p"]:
        by_ref[p["ref"]].append(p)
    items=[]
    for r,f in sorted(board["fp"].items()):
        part=parts.get(r,{})
        face="Top" if f["l"]==0 else "Bottom"
        artist=part.get("Assembly","")
        if f["dnp"]:role="omit"
        elif artist=="FACTORY_SMT":role="smt"
        elif artist=="FACTORY_THT":role="manual"
        elif artist=="OWNER":role="owner"
        else:role="bare"
        poly=sh.union_all([sh.Polygon(q) for q in f["court"]])
        x,y,b,t=poly.bounds
        require(all(math.isfinite(a) for a in poly.bounds) and x<b and y<t,r)
        geometry=[]
        for p in by_ref[r]:
            if f["l"] not in p["l"]:continue
            for q in p["poly"]:
                geometry.append([p["num"],path(sh.Polygon(q).simplify(.009).exterior.coords)])
        if r in contacts:require(contacts[r] in {z[0]for z in geometry},("contact",r))
        items.append(dict(ref=r,value=f["value"],mpn=part.get("MPN") or "",code=part.get("LCSC") or "",
            face=face,x=f["xy"][0],y=f["xy"][1],deg=f["angle"],package=f["part"],role=role,
            changed=r in changes,contact=contacts.get(r,""),pins=pins.get(r,{}),shapes=geometry,
            box=[x,y,round(b-x,5),round(t-y,5)],path="".join(path(q)for q in f["court"])))
    profile,=components(film("gm1"))
    outline=path([(x,-y)for x,y in profile.simplify(.006).exterior.coords])
    usage=Counter(o["role"] for o in items)
    require(usage==dict(smt=356,manual=10,owner=1,bare=48,omit=5),"locator counts")
    native=sha(new/"cad"/(stem+".kicad_pcb"))
    template=(HOME/"tools/locator.html.in").read_text()
    payload=json.dumps(items,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    body=template.replace("@@OUTLINE@@",outline).replace("@@DIGEST@@",native).replace("@@ITEMS@@",payload)
    require("@@" not in body and body.count("application/json")==1,"unexpanded locator")
    file=dest/"locator.html"
    file.write_text(body)
    saved=json.loads(file.read_text().split('type="application/json">')[1].split("</script>")[0])
    require(saved==items and {t["ref"] for t in saved if t["role"] in ("smt","manual")}==
            {v["Designator"] for v in read(new/"assembly/CPL.csv")},"locator fit list")
    require({t["ref"] for t in saved if t["role"]=="smt" or (t["role"]=="manual" and t["ref"]!="C407")}==
            {v["Designator"] for v in read(new/"assembly/fallback/CPL.csv")},"locator alternate")
    return usage


def confirm():
    for name,n in (("fit",2),("copper-and-films",14),("schematic-overlays",21)):
        path=dest/(name+".pdf")
        txt=stage/(name+".txt")
        pdf("pdftotext","-layout",path,txt)
        pages=txt.read_text().strip().split("\f")
        require(len(pages)==n and all("HOLD" in p and "E9.12" in p for p in pages),name)
        if name=="fit":
            require(all("100 mm" in p and "MH901" in p and "MH1402" in p for p in pages),"fit callouts")
        # Exercise all pages from the delivered files.
        pdf("pdftoppm","-scale-to","1100","-png",path,stage/name)
        require(len(list(stage.glob(name+"-*.png")))==n,name)


def run():
    board,edits,stats=compare()
    layers=extract()
    sheets_readback()
    sheet_book(edits)
    film_book(layers)
    fit(board)
    usage=locator(board,edits)
    confirm()
    stats.update(control_board=sha(old/"cad"/(stem+".kicad_pcb")),candidate_board=sha(new/"cad"/(stem+".kicad_pcb")),
        locator=usage,views=37,boundary="Drawing comparisons, 3100 pixel schematic overlays and plot area checks only. Fit and process acceptance require physical records.")
    output("checks/review/index.json",stats)
    print("PASS native revisions, plot and schematic comparisons, locator",stats,flush=True)


if __name__=="__main__":run()
