"""Independently join both BOM/CPL splits to native pads, printed apertures and operations."""
from collections import defaultdict, Counter
from hashlib import sha256
from itertools import groupby
from math import dist
from pathlib import Path
import json
import re
import sys
import zipfile
from xml.etree import ElementTree as ET
from gerbonara import GerberFile
import shapely as sh
from supply import E,B,read,index,table

sys.path.insert(0,str(E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape

OUT=E/"package"
A=OUT/"factory"
M=OUT/"machine"
P=OUT/"review"
DIAG=E/"audit"
OMIT={"R306","C203","R1006","D1203","R1217"}
THT={"F1","J202","J203","J701","J702","J703","J704","J705","J706","C407"}
MOLEX={"F1":"0430451202","J705":"0430450602","J706":"0430450802",
       **{r:"0430450402" for r in ("J701","J702","J703","J704")}}


def parse_bill(rows):
    result={}
    for row in rows:
        group=row["Designator"].split(",")
        assert 1<=len(group)<=200
        for ref in group:
            assert re.fullmatch(r"[A-Z]+[0-9]+",ref) and ref not in result,ref
            result[ref]=row
    return result


def unique(rows):
    return index(rows,"Designator")


def flatten(path):
    union=sh.GeometryCollection()
    for positive,objects in groupby(GerberFile.open(path).objects,lambda obj:obj.polarity_dark):
        group=sh.union_all([object_shape(o) for o in objects])
        union=union.union(group) if positive else union.difference(group)
    return union


def xy(line,a,b):
    assert all(re.fullmatch(r"-?[0-9]+\.[0-9]+mm",line[k]) for k in (a,b))
    return float(line[a][:-2]),-float(line[b][:-2])


def verify(folder,contingency,native,parts,pads,fields,paste):
    bill=parse_bill(read(folder/"BOM.csv"))
    cpl=unique(read(folder/"CPL.csv"))
    smt=unique(read(folder/"SMT.csv"))
    manual=unique(read(folder/"manual.csv"))
    owner=unique(read(folder/"owner.csv"))
    datums=index(read(folder/"contact-landmarks.csv"),"reference")
    pos=index(read(folder/"placements.csv"),"Ref")
    assert set(owner)==({"U401","C407"} if contingency else {"U401"})
    assert set(manual)==THT-set(owner)
    assert len(smt)==356 and not set(smt)&set(manual) and {**manual,**smt}==cpl
    assert len(cpl)==366-contingency and bill.keys()==cpl.keys()==pos.keys()==datums.keys()
    assert not (cpl.keys() & owner.keys()) and not (cpl.keys() & OMIT)
    assert set(cpl)|set(owner)=={r for r,v in parts.items() if v.get("Assembly") in ("FACTORY_THT","FACTORY_SMT","OWNER")}
    assert {r:bill[r]["MPN"] for r in MOLEX}==MOLEX
    assert bill["D101"]["MPN"]=="SDT15150VP5-13D" and bill["J1201"]["MPN"]=="USB4105-GF-A"
    assert bill["L121"]["MPN"]=="7443551600" and bill["L121"]["LCSC Part #"]=="C6089378"
    assert all(bill[r]["MPN"]=="CGA6M1X7S1A336M200AC" and bill[r]["LCSC Part #"]=="C3833292" for r in ("C127","C128"))
    assert "R301" in smt and "SJ301" not in cpl
    assert {r for r,v in bill.items() if not v["LCSC Part #"]}==({"R155"} if contingency else {"R155","C407"})
    rows=[]
    for ref in sorted(cpl.keys()|owner.keys()):
        n=native[ref]
        p=parts[ref]
        xml=fields[ref]
        side="Top" if n["l"]==0 else "Bottom"
        assert n["models"] and not n["dnp"] and not p["dnp"]
        b=(owner if ref in owner else bill)[ref]
        assert b["MPN"]==p["MPN"]==p["SupplierMPN"]==xml.findtext('fields/field[@name="MPN"]'),ref
        assert b["Footprint"]==n["part"]==p["Footprint"]==xml.findtext("footprint"),ref
        assert n["value"]==p["Value"]==xml.findtext("value"),ref
        contacts=[q for q in pads[ref] if q["num"] and q["attr"]!=3]
        holes=[q for q in contacts if q["attr"]==0]
        surface=[q for q in contacts if q["attr"]==1]
        assert contacts and len(surface)+len(holes)==len(contacts),ref
        if ref in cpl:
            row=cpl[ref]
            k=datums[ref]
            assert b["Comment"]==p["Value"]==pos[ref]["Val"] and b["LCSC Part #"]==p["LCSC"],ref
            assert b["Manufacturer"]==p["Manufacturer"],ref
            assert side==row["Layer"]==pos[ref]["Side"].title()==k["side"]
            assert abs(float(row["Rotation"])-n["angle"])<1e-6 and float(row["Rotation"])==float(pos[ref]["Rot"])==float(k["native_degrees"]),ref
            for point in (xy(row,"Mid X","Mid Y"),(float(pos[ref]["PosX"]),-float(pos[ref]["PosY"])),
                          (float(k["center_x_mm"]),-float(k["center_y_mm"]))):
                assert dist(point,n["xy"])<.000002,(ref,point,n["xy"])
            pin=k["contact"]
            pt=(float(k["contact_x_mm"]),-float(k["contact_y_mm"]))
            assert any(q["num"]==pin and dist(q["xy"],pt)<.000002 and q["n"]==k["contact_net"] for q in contacts),ref
        else:
            assert side==b["Side"]
            pin="1"
            pt=next(q["xy"] for q in contacts if q["num"]==pin)
        if ref in smt:
            assert p["Assembly"]=="FACTORY_SMT" and surface and len(holes)==(4 if ref=="J1201" else 0),ref
            assert paste[ref]["surface"]>0,ref
        elif ref in manual:
            assert p["Assembly"]=="FACTORY_THT" and holes and not surface,ref
        if ref not in smt:
            assert paste[ref]["surface"]==0 and paste[ref]["through"]==0,(ref,paste[ref])
        process="owner" if ref in owner else "factory manual" if ref in manual else "SMT + four factory shell joints" if ref=="J1201" else "SMT"
        rows.append(dict(ref=ref,mpn=p["MPN"],package=p["Footprint"],value=p["Value"],site_side=side,
            native_X_mm=n["xy"][0],native_Y_mm=n["xy"][1],native_deg=n["angle"],contact=pin,
            contact_X_mm=pt[0],contact_Y_mm=pt[1],process=process,numbered_SMD_lands=len(surface),
            PTH_joints=len(holes),face_SMD_paste_mm2=round(paste[ref]["surface"],6),
            face_slot_paste_mm2=round(paste[ref]["through"],6)))
    assert sum(r["PTH_joints"] for r in rows)==52
    return rows


def main():
    board=Path(sys.argv[1])
    assert __debug__ and (board/"cad/GR86_Rev1.kicad_pcb").read_bytes()==(B/"cad/GR86_Rev1.kicad_pcb").read_bytes()
    for d in (A,M,P,DIAG,OUT/"fabrication"):
        d.mkdir(parents=True,exist_ok=True)
    x=json.loads((board/"evidence/board.json").read_text())
    native=x["fp"]
    parts=json.loads((B/"parts.json").read_text())
    xml=ET.parse(B/"checks/native.xml")
    fields={t.get("ref"):t for t in xml.findall("components/comp")}
    assert len(native)==420 and len(parts)==414
    assert {r for r,p in parts.items() if p["dnp"]}==OMIT
    assert {r for r in native.keys()-parts.keys()}=={"MH901","MH902","MH903","MH904","MH1401","MH1402"}
    fp=board/"readback/films"
    archive=B/"checks/plots-HOLD.zip"
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==15 and z.testzip() is None
        films={Path(f).name:z.read(f) for f in z.namelist()}
    assert len(films)==15 and set(films)=={p.name for p in fp.iterdir()}
    assert all((fp/f).read_bytes()==content for f,content in films.items())
    readback=[]
    with zipfile.ZipFile(OUT/"fabrication/E913-Gerber-NC-HOLD.zip","w") as z:
        for name,b in sorted(films.items()):
            z.writestr(zipfile.ZipInfo(name,(2026,12,19,0,0,0)),b,zipfile.ZIP_DEFLATED,compresslevel=9)
            readback.append(dict(file=name,bytes=len(b),sha256=sha256(b).hexdigest()))
    table(P/"film-hashes.csv",readback)
    stencil={i:flatten(next(fp.glob("*."+ext))) for i,ext in [(0,"gtp"),(5,"gbp")]}
    pads=defaultdict(list)
    paste=defaultdict(Counter)
    lands=defaultdict(list)
    for q in x["p"]:
        r=q["ref"]
        pads[r].append(q)
        if not q["num"] or q["attr"]==3:
            continue
        polygon=sh.union_all([sh.Polygon([(x,-y) for x,y in points]) for points in q["poly"]])
        for l in (0,5):
            if l not in q["l"]:
                continue
            area=stencil[l].intersection(polygon).area
            if r in OMIT|THT|{"U401","SJ301","J201"}:
                assert area<1e-7,(r,l,area)
            if r in parts and parts[r].get("Assembly")=="FACTORY_SMT":
                lands[l].append(polygon)
                if q["attr"]==1:
                    assert area>1e-6,(r,l,q["num"],area)
            if l==native[r]["l"] and area>1e-7:
                paste[r]["through" if q["attr"]==0 else "surface"]+=area
    aperture={}
    for l in (0,5):
        apertures=list(sh.get_parts(stencil[l]))
        land=sh.union_all(lands[l])
        missing=[a for a in apertures if a.intersection(land).area<1.e-6]
        assert not missing,("unmatched apertures",l,len(missing))
        aperture["Top" if l==0 else "Bottom"]=dict(regions=len(apertures),area_mm2=stencil[l].area,unmatched=0)
    for i,d in enumerate([B/"assembly",B/"assembly/fallback"]):
        records=verify(d,i,native,parts,pads,fields,paste)
        table(DIAG/("fallback-HOLD.csv" if i else "preferred-HOLD.csv"),records)
        if i:
            continue
        smt=unique(read(d/"SMT.csv"))
        bill=read(d/"BOM.csv")
        machine=[]
        for row in bill:
            refs=[ref for ref in row["Designator"].split(",") if ref in smt]
            if refs:
                machine.append(dict(row,Designator=",".join(refs)))
        assert parse_bill(machine).keys()==smt.keys()
        table(M/"BOM-SMT-HOLD.csv",machine)
        table(M/"CPL-SMT-HOLD.csv",list(smt.values()))
        for name in ("BOM","CPL","contact-landmarks","owner"):
            (A/(name+"-HOLD.csv")).write_bytes((d/(name+".csv")).read_bytes())
        work=[]
        for row in records:
            r=row["ref"]
            if r in THT|{"J1201"}:
                for pad in pads[r]:
                    if pad["attr"]!=0:
                        continue
                    work.append(dict(ref=r,MPN=row["mpn"],insert=row["site_side"],joint=pad["num"],
                        net=pad["n"],native_X=pad["xy"][0],native_Y=pad["xy"][1],hole_X=pad["drill"][0],
                        hole_Y=pad["drill"][1],method="shell solder in addition to SMT" if r=="J1201"
                        else "post-reflow hand iron only" if r=="C407" else "seat and factory solder"))
        assert len(work)==52
        table(A/"manual-joints-HOLD.csv",work)
        print("PTH",Counter(x["ref"] for x in work),"SMT",len(smt),len(machine))
    exclusions=[]
    for ref,n in native.items():
        if ref in {r["ref"] for r in records}:
            continue
        exclusions.append(dict(ref=ref,value=n["value"],package=n["part"],
            classification="DNP" if ref in OMIT else "mechanical" if ref not in parts else "bare PCB"))
    assert len(exclusions)==53
    table(DIAG/"excluded-HOLD.csv",sorted(exclusions,key=lambda x:x["ref"]))
    (DIAG/"paste.json").write_text(json.dumps(aperture,indent=2)+"\n")
    print(aperture)


if __name__=="__main__":
    main()
