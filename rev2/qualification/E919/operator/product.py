"""Bind inspection to the native candidate. No order files or physical authority."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/"inspection"
BOARD=ROOT/"cad/GR86_Rev1.kicad_pcb"
PARTS=ROOT/"parts.json"
NETS=ROOT/"checks/native.xml"
BOM=HERE/"population-HOLD.csv"
BIND=HERE/"binding-HOLD.json"
STENCIL=HERE/"stencil-input-HOLD.json"
FW=ART=ROOT/"images"
TREE=ROOT/"firmware-source"
MANIFEST=TREE/"firmware/rev1/SOURCE_MANIFEST.json"
LEGACY_SOURCE="62b57247ef3fe8c1566e8d8e53f30a2c0c52ad33cd846ee0b0284f5d52b8ef86"
LEGACY_APP="ff24673c4ff4c20aa6a100d4c1d3ace6d12bc125a50dc995a060addcade2c255"
RETIRED=set("U153 U155 Q154 Q155 Q156 C166 C167 C169 C206 R158 R168 R169 R170 R171 R172 R173".split())
BOARD_ONLY=set("MH901 MH902 MH903 MH904 MH1401 MH1402".split())
IMAGE_IDS={"logger":"cca_telemetry.ino.bin","display":"dash.ino.bin"}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def pin(file):
    return sha256(file.read_bytes()).hexdigest()


def serial(data):
    return (json.dumps(data,sort_keys=True,indent=2)+"\n").encode()


def unique(items):
    require(len(items)==len(dict(items)),"duplicate identity")
    return dict(items)


def design():
    parts=json.loads(PARTS.read_bytes(),object_pairs_hook=unique)
    net=ET.parse(NETS)
    components=unique([(r.get("ref"),r) for r in net.iterfind("components/comp")])
    require(set(parts)==set(components),"native reference mismatch")
    footprints={}
    board_pins={}
    for land,raw in re.findall(r'^\t\(footprint "([^"]+)"\n(.*?)^\t\)',BOARD.read_text(),re.M|re.S):
        props=unique(re.findall(r'\(property "(\w+)" "([^"]*)"',raw))
        ref=props["Reference"]
        require(ref not in footprints,"duplicate board reference "+ref)
        props["Footprint"]=land
        props["dnp"]=bool(re.search(r'^\t\t\(attr [^)]*\bdnp\b',raw,re.M))
        props["side"]=re.search(r'\(layer "([FB])\.Cu"\)',raw)[1]
        footprints[ref]=props
        for pad in raw.split('\n\t\t(pad ')[1:]:
            pin=re.match(r'^"([^"]*)"',pad)[1]
            signal=re.search(r'\(net \d+ "([^"]+)"\)',pad)
            if pin and signal:
                key=ref,pin
                require(board_pins.setdefault(key,signal[1])==signal[1],"inconsistent shared pad net "+ref)
    require(footprints.keys()-parts.keys()==BOARD_ONLY and parts.keys()<=footprints.keys(),"board-only references")
    require(not RETIRED.intersection(parts),"C206 branch remains on PCB")
    require(all(parts[r]["MPN"]==m for r,m in (
        ("U121","LM76002QRNPRQ1"),("R153","WSLP0603R1000FEA"),("R165","CRM2512-FX-4R70ELF"),
        ("R156","RNCF0603TKW2K00"),("C139","GRM1885C1H680JA01D"),("C170","C0603C331F5GACAUTO"),("R138","RNCF0603BTE15R8"),
        ("R140","RC0603FR-07680KL"),("C141","GRM1885C1H102JA01D"),("C132","C0603C152F5GACAUTO"),
        ("C802","GRM1885C1H472JA01D"),("C805","GRM1885C1H472JA01D"),("R174","TNPW08051M00BEEA"),("R155","RNCF0603TKW4K70"),("U405","TPS70936DBVR"),
        ("C407","PHV-5R4V474-R"),("U401","PA1616D"),("U202","TPS3808EG33DBVRQ1"))),
        "wrong power or GNSS design")
    pins={(v.get("ref"),v.get("pin")):n.get("name") for n in net.iterfind("nets/net") for v in n.findall("node")}
    require(board_pins==pins,"native terminal net mismatch")
    for ref,pin,node in (("R140","1","5V_VIN"),("R140","2","5V_EN"),
                         ("C141","1","5V_UV_RELEASE"),("C141","2","GND"),
                         ("C170","1","3V3_SOURCE"),("C170","2","3V3_FB_ADJ"),
                         ("R174","1","GND"),("C139","1","5V_SOURCE"),("C139","2","5V_FB"),
                         ("U405","1","3V3_VIN"),("U405","5","GPS_CHARGE_3V6"),
                         ("U405","3","CORE_RAILS_GOOD"),("U801","5","unconnected-(U801-QOD-Pad5)"),
                         ("U801","6","SD_3V3"),("C805","2","+3V3"),("C805","1","SD_SLEW"),("C802","2","+3V3"),("C802","1","SD_SLEW"),
                         ("R809","1","GND"),("R809","2","SD_3V3"),("Q121","2","5V_EN"),
                         ("Q121","1","5V_UV_RELEASE"),("R174","2","3V3_FB_ADJ"),("R412","1","/GPS/GPS_STORE"),
                         ("R412","2","/GPS/VBACKUP"),("U401","4","/GPS/VBACKUP")):
        require(pins.get((ref,pin))==node,"wrong pin binding "+ref+"."+pin)
    require(parts["U801"]["MPN"]=="TPS22917DBVR","wrong SD switch")
    rows=[]
    positions=[]
    for ref,a in sorted(parts.items()):
        c=components[ref]
        info={f.get("name"):f.text or "" for f in c.findall("fields/field")}
        info.update(Reference=ref,Value=c.findtext("value"),Footprint=c.findtext("footprint"),
                    dnp=c.find("property[@name='dnp']") is not None)
        f=footprints[ref]
        for key in ("Reference","MPN","Manufacturer","Value","Footprint","Assembly","dnp"):
            require(a.get(key)==info.get(key)==f.get(key),f"native mismatch {ref} {key}")
        assembly=a.get("Assembly","")
        if a["dnp"]:
            assembly="DNP"
        elif assembly in ("","BARE PCB","BARE_PCB"):
            require(assembly or ref in ("TP1001","TP1301"),"unclassified "+ref)
            assembly="BARE_PCB"
        else:
            require(assembly in ("OWNER","FACTORY_SMT","FACTORY_THT") and
                    a.get("MPN") and a.get("Manufacturer"),"missing component identity "+ref)
        row={key:a.get(key,"") for key in ("Reference","MPN","Manufacturer","Value","Footprint")}
        row.update(Assembly=assembly,side=f["side"])
        rows.append(row)
        if assembly=="FACTORY_SMT":
            positions.append([ref,f["side"],a["Footprint"]])
    require([r["Reference"] for r in rows if r["Assembly"]=="OWNER"]==["U401"] and
            parts["C407"]["Assembly"]=="FACTORY_THT","owner split or C407 assembly")
    return rows,positions


def provenance():
    """Recompute the complete build input ID and match its GR1 header constant."""
    manifest=json.loads(MANIFEST.read_bytes(),object_pairs_hook=unique)
    inputs=[TREE/"firmware/rev1/build.sh",TREE/"firmware/rev1/tools/build_source_id.py"]
    for folder in ("firmware/rev1/cca_telemetry","libraries/NimBLE-Arduino/src"):
        inputs.extend(p for p in (TREE/folder).rglob("*") if p.is_file())
    digest=sha256()
    for p in sorted(inputs):
        digest.update(p.relative_to(TREE).as_posix().encode()+b"\0")
        digest.update(sha256(p.read_bytes()).digest())
    source=digest.hexdigest()
    require(source==manifest["input_sha256"] and source!=LEGACY_SOURCE,"stale logger source")
    app=(FW/IMAGE_IDS["logger"]).read_bytes()
    require(sha256(app).hexdigest()!=LEGACY_APP and bytes.fromhex(source[:16])[::-1] in app,
            "source ID absent or stale logger app")
    return dict(source_sha=source,source_id=source[:16],manifest_sha=pin(MANIFEST),
                profiles_sha=pin(FW/"flash_check.py"),provisioning_sha=pin(FW/"provisioning-HOLD.json"),
                worker_sha=pin(FW/"worker.csv"))


def captures():
    rows,positions=design()
    out=io.StringIO()
    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    bom=out.getvalue().encode()
    stencil=serial(dict(status="HOLD • planning inputs only, no approved paste artwork",
                         board_sha=pin(BOARD),smt=positions))
    groups=Counter(r["Assembly"] for r in rows)
    fitted=[r["Reference"] for r in rows if r["Assembly"].startswith("FACTORY_")]
    require(pin(BOARD) not in {pin(ROOT.with_name(v)/"cad/GR86_Rev1.kicad_pcb") for v in ("E913","E917","E918")},"historical board")
    sys.path.insert(0,str(FW))
    from flash_check import PROFILES, validate, read_bundle
    inputs=provenance()
    devices={}
    proof=json.loads((FW/"provisioning-HOLD.json").read_bytes(),object_pairs_hook=unique)["targets"]
    control=json.loads((ROOT.with_name("E918")/"inspection/binding-HOLD.json").read_bytes())["images"]
    for target,label in IMAGE_IDS.items():
        sku,mib,_,app,loader,readback=PROFILES[target]
        z=FW/(target+"-blank-HOLD.zip")
        require(pin(ART/label)==app,"logger or display image drift")
        payload=read_bundle(z)
        package,data=validate(target,sku,mib,payload)
        require(proof[target]["manifest"]==package,"provisioning receipt drift")
        partitions=label[:-4]+".partitions.bin"
        require((FW/partitions).read_bytes()==payload[partitions],"partition drift")
        if target=="display":
            require(all(control[target][k]==v for k,v in
                    (("profile",sku),("mib",mib),("app_sha",app),("bootloader_sha",loader),("readback_sha",readback))),
                    "unexpected display change")
        require(sha256(data).hexdigest()==readback,"assembled readback drift")
        devices[target]=dict(profile=sku,mib=mib,app_sha=app,bootloader_sha=loader,
                             readback_sha=readback,blank_zip_sha=pin(z),partition_sha=pin(FW/partitions),
                             init_sha=sha256(payload['boot_app0.bin']).hexdigest(),args_sha=package['args_sha256'])
    manifest=dict(status="HOLD",inspection="E9.19",logger_board="B3-E9.19",owner_refs="U401",
                  board_sha=pin(BOARD),netlist_sha=pin(NETS),source_parts_sha=pin(PARTS),
                  parts=sha256(bom).hexdigest(),stencil=sha256(stencil).hexdigest(),
                  reference_sha=sha256(serial(fitted)).hexdigest(),counts=dict(groups),
                  factory_qty=len(fitted),backup_part="PHV-5R4V474-R",images=devices,logger_inputs=inputs)
    return {BOM:bom,STENCIL:stencil,BIND:serial(manifest)}


def load():
    b=json.loads(BIND.read_bytes(),object_pairs_hook=unique)
    require(b["status"]=="HOLD" and b["inspection"]=="E9.19" and b["owner_refs"]=="U401"
            and b["logger_board"]=="B3-E9.19" and b["backup_part"]=="PHV-5R4V474-R",
            "wrong inspection design")
    for key,path in (("parts",BOM),("stencil",STENCIL),("board_sha",BOARD),
                     ("netlist_sha",NETS),("source_parts_sha",PARTS)):
        require(pin(path)==b[key],"stale "+key)
    with BOM.open() as f:
        records=list(csv.DictReader(f,strict=True))
    ids=[r["Reference"] for r in records]
    counts=Counter(r["Assembly"] for r in records)
    fitted=[r["Reference"] for r in records if r["Assembly"].startswith("FACTORY_")]
    smt=[[r["Reference"],r["side"],r["Footprint"]] for r in records if r["Assembly"]=="FACTORY_SMT"]
    require(ids==sorted(set(ids)) and not RETIRED.intersection(ids) and
            [r["Reference"] for r in records if r["Assembly"]=="OWNER"]==["U401"] and
            [r["MPN"] for r in records if r["Reference"]=="C407" and r["Assembly"]=="FACTORY_THT"]==[b["backup_part"]],
            "stale reference population")
    require(type(b["factory_qty"]) is int and b["factory_qty"]==len(fitted) and dict(counts)==b["counts"]
            and b["reference_sha"]==sha256(serial(fitted)).hexdigest(),"stale reference identity")
    expected=dict(status="HOLD • planning inputs only, no approved paste artwork",board_sha=b["board_sha"],smt=smt)
    require(STENCIL.read_bytes()==serial(expected),"stale stencil population")
    proof=json.loads((FW/"provisioning-HOLD.json").read_bytes(),object_pairs_hook=unique)["targets"]
    for k,n in IMAGE_IDS.items():
        require(pin(ART/n)==b["images"][k]["app_sha"] and
                pin(FW/(k+"-blank-HOLD.zip"))==b["images"][k]["blank_zip_sha"],"stale image "+k)
        require(pin(FW/(n[:-4]+".partitions.bin"))==b["images"][k]["partition_sha"],"stale partition "+k)
        pkg=proof[k]["manifest"]
        pins=[r["sha256"] for r in pkg["images"]]
        actual=b["images"][k]
        require(actual["readback_sha"]==pkg["merged_sha256"] and actual["args_sha"]==pkg["args_sha256"]
                and actual["profile"]==pkg["identity"] and actual["mib"]==pkg["capacity_MiB"]
                and pins==[actual[x+"_sha"] for x in ("bootloader","partition","init","app")],
                "stale package "+k)
    require(b["logger_inputs"]==provenance(),"stale logger provenance")
    return b


def run_fields():
    b=load()
    return dict(inspection=b["inspection"],logger_board=b["logger_board"],board_sha=b["board_sha"],
        logger_sha=b["images"]["logger"]["app_sha"],display_sha=b["images"]["display"]["app_sha"],
        owner_refs=b["owner_refs"],backup_part=b["backup_part"],parts=b["parts"],stencil=b["stencil"],
        reference_sha=b["reference_sha"],design_sha256=pin(BIND),factory_qty=str(b["factory_qty"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="update inspection inputs only")
    args=parser.parse_args()
    for p,raw in captures().items():
        if args.write:
            p.write_bytes(raw)
        require(raw==p.read_bytes(),"stale "+p.name)
    b=load()
    print("PASS native board, netlist, full population, reference and both image/readback identities")
    print("FACTORY",b["factory_qty"],"OWNER U401 only",b["counts"],"HOLD")
