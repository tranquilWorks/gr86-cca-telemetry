"""Build both HOLD populations directly from the new fitted instances, not legacy grouped rows."""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

import pcbnew as k
from selection import HOME, BASE, CENTERS, LAND, read, require, select, expand

sys.path.insert(0, str(HOME.parent))
from build_e8 import geometry, NAME
import timing

BOM_HEAD = ["Comment", "Designator", "Footprint", "LCSC Part #", "MPN", "Manufacturer"]
CPL_HEAD = ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]
POSITION = ["Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side"]
THT = {"F1","J202","J203","J701","J702","J703","J704","J705","J706","C407"}


def write(p, head, rows):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("w",newline="",encoding="utf-8") as stream:
        w=csv.writer(stream,lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def normalized(export):
    s=export.read_text()
    prefix=re.search(r"<source>([^<]*/)?cad/GR86_Rev1[.]kicad_sch</source>",s)[1] or ""
    for key in ("source","uri"):
        s=s.replace("<"+key+">"+prefix+"cad/","<"+key+">cad/")
    return re.sub(r"(<design>\s*<source>.*?</source>\s*)<date>.*?</date>",r"\1<date/>",s,count=1)


def pins(doc):
    result={}
    for net in doc.findall("./nets/net"):
        for pad in net.findall("node"):
            key=(pad.get("ref"),pad.get("pin"))
            require(key not in result, key)
            result[key]=net.get("name")
    return result


def collect(work):
    parts,factory,_=select()
    require(json.loads((HOME/"parts.json").read_text())==parts,"records drift")
    data=normalized(work/"native.xml")
    (HOME/"checks/native.xml").write_text(data)
    native=ET.fromstring(data)
    sp=pins(native)
    require(sp==timing.pin_delta(pins(ET.parse(BASE/"checks/native.xml"))) and len(sp)==1147,"schematic pin map")
    now=k.LoadBoard(str(HOME/"cad"/NAME))
    prior=k.LoadBoard(str(BASE/"cad"/NAME))
    footprints={f.GetReference():f for f in now.GetFootprints()}
    require(len(footprints)==len(list(now.GetFootprints()))==420,"board coverage")
    sites={c.get("ref"):c for c in native.findall("components/comp")}
    require(len(sites)==414 and set(sites)==set(parts),"schematic component set")
    require({r for r,d in parts.items() if d.get("Assembly","").startswith("FACTORY_")}==set(factory),"placement set")
    require({r for r,d in parts.items() if d.get("Assembly")=="OWNER"}=={"U401"},"owner")
    require({r for r,d in parts.items() if d.get("Assembly")=="FACTORY_THT"}==THT,"manual list")
    # Private KiCad drawing text is omitted from kicadxml. Read each native instance.
    props=re.compile(r'\(property (?:private )?"([^"]+)" "([^"]*)"')
    symbols={}
    for sheet in sorted((HOME/"cad").glob("*.kicad_sch")):
        for line in sheet.read_text().splitlines():
            if line.startswith("(symbol (lib_id "):
                fields=dict(props.findall(line))
                if fields.get("Reference") in parts:
                    require(fields["Reference"] not in symbols,fields["Reference"])
                    symbols[fields["Reference"]]=fields
    conn=defaultdict(dict)
    manifest=[]
    pos=[]
    rows=[]
    models=[]
    bills=defaultdict(list)
    for ref,f in sorted(footprints.items()):
        old=prior.FindFootprintByReference("C165" if ref in ("C168","U154") else ref)
        require(old and (f.GetLayer()==k.B_Cu and old.GetLayer()==k.F_Cu if ref in ("C1401","U154","R159") else f.GetLayer()==old.GetLayer()) and f.IsDNP()==old.IsDNP(),ref)
        priorpos=(*[v/1e6 for v in old.GetPosition()],old.GetOrientationDegrees())
        x,y=[v/1e6 for v in f.GetPosition()]
        angle=f.GetOrientationDegrees()
        require((x,y,angle)==CENTERS.get(ref,priorpos),(ref,x,y,angle))
        if ref not in LAND:
            require(old.GetFPIDAsString()==f.GetFPIDAsString(),ref)
        side="Top" if f.GetLayer()==k.F_Cu else "Bottom"
        for p in f.Pads():
            n=p.GetNumber()
            if n:
                net=p.GetNetname()
                require(sp.get((ref,n))==net,(ref,n,net))
                conn[ref][n]=net
                manifest.append([ref,n,net,side,*[v/1e6 for v in p.GetPosition()],
                                 *[v/1e6 for v in p.GetSize()],p.GetOrientationDegrees()])
        names=[m.m_Filename for m in f.Models()]
        for name in names:
            if name.startswith('$'+'{KIPRJMOD}/'):
                require((HOME/"cad"/name.split("/",1)[1]).is_file(),(ref,name))
        kind="missing" if not names else "visual" if "REVIEW_E912_" in names[0] else "envelope" if "ENVELOPE_" in names[0] else "local" if "KIPRJMOD" in names[0] else "external"
        models.append([ref,kind," ".join(names)])
        if ref not in factory and ref!="U401":
            continue
        require(names and all("KIPRJMOD" in name and name.lower().endswith(".step") for name in names),(ref,names))
        a=parts[ref]
        require(not f.IsDNP() and a["Footprint"]==f.GetFPIDAsString()==sites[ref].findtext("footprint"),ref)
        require(a["Value"]==sites[ref].findtext("value")==f.GetValue(),ref)
        require(a["SupplierMPN"]==a["MPN"]==(factory[ref]["MPN"] if ref in factory else "PA1616D"),ref)
        fields={t.get("name"):t.text or "" for t in sites[ref].findall("fields/field")}
        for key in ("Height","Drawing","MPN","SupplierMPN","Manufacturer","LCSC","Assembly","ProcurementRoute","ProcurementURL","Qualification","Datasheet","Description"):
            if key in a:
                require(symbols[ref].get(key,"")==a[key]==f.GetFieldText(key)
                        and (key=="Drawing" and key not in fields or fields.get(key,"")==a[key]),
                        (ref,key,a[key],fields.get(key),f.GetFieldText(key)))
        if ref=="U401":continue
        group=(a["Value"],a["Footprint"],a["LCSC"],a["MPN"],a["Manufacturer"])
        bills[group].append(ref)
        rows.append([ref,f"{x:.6f}mm",f"{-y:.6f}mm",side,f"{angle:.6f}"])
        pos.append([ref,f.GetValue(),a["Footprint"].split(":")[1],f"{x:.6f}",f"{-y:.6f}",f"{angle:.6f}",side.lower()])
    require(sum(len(v) for v in conn.values())==1147,"pads")
    for r,n,value in [("U152","7","/Power_3V3/ISO_PG"),("U153","7","GND"),("U153","8","+3V3"),
                      ("C407","1","/GPS/GPS_STORE"),("R123","2","5V_SOURCE"),
                      ("D103","1","PROTECTED_12V"),("D1101","1","DISPLAY_LIMITED")]:
        require(conn[r][n]==value,r)
    write(HOME/"checks/pin-map.csv","ref pad net side x_mm y_mm size_x_mm size_y_mm angle_deg".split(),manifest)
    (HOME/"checks/pins.json").write_text(json.dumps(conn,indent=1,sort_keys=True)+"\n")
    write(HOME/"assembly/models.csv",["reference","class","file"],models)
    for fallback in (False,True):
        folder=HOME/"assembly"
        if fallback:
            folder=folder/"fallback"
        owner={"U401","C407"} if fallback else {"U401"}
        selected=set(factory)-owner
        boardrows=[r for r in rows if r[0] in selected]
        lines=[]
        for (value,foot,code,mpn,maker),refs in sorted(bills.items()):
            fitted=sorted(selected.intersection(refs))
            if fitted:
                lines.append([value,",".join(fitted),foot,code,mpn,maker])
        write(folder/"BOM.csv",BOM_HEAD,lines)
        write(folder/"CPL.csv",CPL_HEAD,boardrows)
        write(folder/"placements.csv",POSITION,[r for r in pos if r[0] in selected])
        write(folder/"manual.csv",CPL_HEAD,[r for r in boardrows if r[0] in THT])
        write(folder/"SMT.csv",CPL_HEAD,[r for r in boardrows if r[0] not in THT])
        write(folder/"owner.csv",["Designator","MPN","Footprint","Side","Method"],
              [[r,parts[r]["MPN"],parts[r]["Footprint"],"Bottom" if r=="C407" else "Top",
                "post-SMT manual "+("polarized THT" if r=="C407" else "module")] for r in sorted(owner)])
        require(len(boardrows)==366-fallback and len(selected-THT)==356 and
                len({r[4] for r in lines})==162-fallback and set(expand(read(folder/"BOM.csv")))==selected,folder)
        print(folder.name,len(lines),"groups",len(boardrows),"factory",dict(Counter(r[3] for r in boardrows)),"owner",sorted(owner))
    new=geometry(HOME/"cad"/NAME)
    old=geometry(BASE/"cad"/NAME)
    (work/"E911.json").write_text(json.dumps(old))
    preserved,fresh=timing.digest(old,new)
    (work/"geometry.json").write_text(json.dumps(new))
    (work/"original.json").write_text(json.dumps(geometry(HOME.parent/"E8/cad"/NAME)))
    print(len(sp),"unique pin assignments",len(manifest),"numbered pads.",preserved,"tracks and 786 original vias retained.",fresh,"tracks and",len(timing.VIAS),"vias placed or moved.")


if __name__=="__main__":
    collect(Path(sys.argv[1]).resolve())
