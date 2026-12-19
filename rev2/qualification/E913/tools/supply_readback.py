"""Independent readback. Join the review, native netlist, CAD coordinates,
assembly variants and unsigned planning files without importing the generator.
"""
from collections import defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET


product = Path(__file__).resolve().parents[1]
brief = product.parents[1]/"reviews/B3-E9/918be7e/PERSISTENT.md"
out = product/"sourcing"
board = Path(sys.argv[1])
if not __debug__:
    raise SystemExit("Enable assertions")


def rows(path):
    with path.open(encoding="utf8",newline="") as f:
        data = list(csv.DictReader(f))
    assert data and all(None not in r and None not in r.values() for r in data),path
    return data


def index(path,key):
    data = rows(path)
    result = {r[key]:r for r in data}
    assert len(data)==len(result) and "" not in result,path
    return result


def save(name,entries):
    with (out/name).open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,list(entries[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(entries)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def readback():
    for file in ("portal-index.csv","catalog-leads.csv"):
        assert digest(product/"tools"/file)==digest(product.parent/"E912/tools"/file)
    assert digest(product/"cad/GR86_Rev1.kicad_pcb")==digest(board/"cad/GR86_Rev1.kicad_pcb")
    targets = {}
    for line in brief.read_text().splitlines():
        cells=[c.strip() for c in line.strip("|").split("|")]
        if len(cells)!=5 or not cells[2].startswith("[C"):
            continue
        sites,mpn,link,stock,qty = cells
        code,url = re.fullmatch(r"\[(C[0-9]+)\]\((https://jlcpcb.com/partdetail/[^)]+)\)",link).groups()
        refs = sites.replace(",","")
        obs,_,moq = stock.partition(", preorder min ")
        assert url.endswith("-"+mpn+"/"+code)
        targets[mpn] = dict(refs=refs,mpn=mpn,code=code,public_url=url,stock=obs.replace(",",""),
                            minimum=moq,first="preorder" if moq else "library")
        assert [int(n) for n in qty.split(" / ")]==[k*len(refs.split()) for k in (25,50)]
    dated=index(product/"tools/jlc-dec18.csv","mpn")
    assert len(targets)==5 and targets.keys()==dated.keys()
    for m,r in targets.items():
        assert all(dated[m][k]==v for k,v in r.items()) and dated[m]["process"]=="SMT"
    xml={c.get("ref"):{f.get("name"):f.text or "" for f in c.findall("fields/field")}
         for c in ET.parse(product/"checks/native.xml").iterfind("components/comp")}
    assert len(xml)==414
    native=json.loads((board/"evidence/board.json").read_text())["fp"]
    positions=json.loads((product/"parts.json").read_text())
    assigned={r for r,p in positions.items() if p.get("Assembly") in ("FACTORY_SMT","FACTORY_THT","OWNER")}
    assert len(assigned)==367
    for r in assigned:
        for k in ("MPN","LCSC","Manufacturer","SupplierMPN","Assembly","ProcurementURL","ProcurementRoute","Footprint"):
            assert xml[r].get(k,"")==positions[r].get(k,""),(r,k)
        assert xml[r]["Footprint"]==native[r]["part"] and not native[r]["dnp"],r
    assert [xml[r]["MPN"] for r in ("R155","R156","C407","U401")]==[
        "RNCF0603TKY4K70","RNCF0603TKY2K00","FMR0H104ZF","PA1616D"]
    assert all(xml[r]["MPN"]=="CGA6M1X7S1A336M200AC" and xml[r]["LCSC"]=="C3833292"
               for r in ("C127","C128"))
    assert {r for r in assigned if r!="U401" and not xml[r].get("LCSC")}=={"R155","C407"}
    assert all(xml[r].get("LCSC")!="C4050076" for r in assigned)
    market=index(out/"availability-HOLD.csv","mpn")
    rec=index(out/"reconciliation.csv","mpn")
    summaries=[]
    details=[]
    plates={}
    for label,exception in (("preferred",False),("contingency",True)):
        directory=product/"assembly"/("fallback" if exception else "")
        cpl=index(directory/"CPL.csv","Designator")
        plates[label]=cpl
        marks=index(directory/"contact-landmarks.csv","reference")
        owner=index(directory/"owner.csv","Designator")
        smt=index(directory/"SMT.csv","Designator")
        tht=index(directory/"manual.csv","Designator")
        assert set(owner)==({"C407","U401"} if exception else {"U401"})
        assert len(smt)==356 and len(tht)==10-exception and not set(tht)&set(smt) and smt|tht==cpl
        assert len(cpl)==366-exception and set(cpl)==set(marks)==assigned-set(owner)
        assert sum(p["Layer"]=="Top" for p in tht.values())==9
        for r,loc in cpl.items():
            pose=native[r]
            mk=marks[r]
            assert (float(loc["Mid X"][:-2]),-float(loc["Mid Y"][:-2]))==tuple(pose["xy"]),r
            assert (float(mk["center_x_mm"]),-float(mk["center_y_mm"]))==tuple(pose["xy"]),r
            assert (float(loc["Rotation"])-pose["angle"])%360==0 and loc["Layer"]==mk["side"]
            assert loc["Layer"]==("Top" if pose["l"]==0 else "Bottom")
        sites={}
        codes={}
        for line in rows(directory/"BOM.csv"):
            for r in line["Designator"].split(","):
                assert r not in sites and r in cpl,r
                sites[r]=line
                assert (line["MPN"],line["Manufacturer"],line["Footprint"],line["LCSC Part #"])==(
                    xml[r]["MPN"],xml[r]["Manufacturer"],xml[r]["Footprint"],xml[r].get("LCSC","")),r
                code=line["LCSC Part #"]
                if code:
                    assert codes.setdefault(code,line["MPN"])==line["MPN"]
        assert sites.keys()==cpl.keys() and len(codes)==160
        grouped=defaultdict(list)
        for r in sorted(assigned):
            grouped[xml[r]["MPN"]].append(r)
        plan=index(out/label/"schedule-HOLD.csv","mpn")
        assert len(plan)==163 and grouped.keys()==plan.keys()
        for m,refs in grouped.items():
            line=plan[m]
            assert refs==line["refs"].split() and line["code"]==xml[refs[0]].get("LCSC",""),m
            assert (int(line["fitted25"]),int(line["fitted50"]))==(25*len(refs),50*len(refs))
            assert all(line["installer"]==("owner" if r in owner else "JLCPCB") for r in refs)
            if m in targets:
                source=targets[m]
                assert line["refs"]==market[m]["refs"]==source["refs"] and set(refs)<=smt.keys()
                assert line["code"]==market[m]["code"]==rec[m]["library_code"]==source["code"]
                assert line["check_first"]==market[m]["first"]==source["first"]
                assert line["exact_link"]==market[m]["public_link"]==source["public_url"]
                assert line["stock"]==market[m]["dec18_public"]==source["stock"]
                assert line["buy_minimum"]==market[m]["public_min"]==source["minimum"]
                assert line["orderable"]==market[m]["dec18_orderable"]==line["loss_25"]==line["pool_display_usd"]==""
                assert line["process"]==market[m]["process"]=="SMT" and line["package"]==dated[m]["package"]
                assert all(xml[r]["ProcurementURL"]==source["public_url"] and
                           xml[r]["ProcurementRoute"]=="JLC_"+source["first"].upper() and
                           xml[r]["Footprint"]==dated[m]["footprint"] for r in refs)
                details.append(dict(population=label,**source,package=line["package"],process=line["process"],
                                    net_A=line["fitted25"],net_B=line["fitted25"],net_pool=line["fitted50"],
                                    A_floor=line["buy_A_floor"],B_floor=line["buy_B_floor"],
                                    pool_floor=line["buy_pool_floor"],basis=line["basis"],outcome="supplier pending"))
        factory=[p for p in plan.values() if p["installer"]=="JLCPCB"]
        assert len(factory)==162-exception and sum(bool(p["code"]) for p in factory)==160
        for tag,count,offset in (("A",25,0),("B",25,6),("pool",50,0)):
            request=index(out/label/(tag+"-request-HOLD.csv"),"mpn")
            assert len(request)==176 and {k for k,p in request.items() if p["refs"]!="LOT"}==plan.keys()
            for m,p in request.items():
                assert (p["schedule"],int(p["starts"]),int(p["need_month"]),p["status"])==(tag,count,offset,"HOLD")
                assert not any(p[k] for k in ("incoming_code","buy","receipt_date","unit_usd","confirmed_qty","allocation_id"))
                if m not in plan:
                    assert p["installer"]=="service" and p["required"]=="1"
                    continue
                s=plan[m]
                assert (p["lcsc"],p["refs"],p["installer"],p["observed_moq"],p["observed_orderable"])==(
                    s["code"],s["refs"],s["installer"],s["buy_minimum"],s["orderable"]),m
                assert int(p["required"])==count*len(grouped[m])
                if m in targets:
                    assert p["permitted_channels"]==targets[m]["first"]+"|global"
                if p["installer"]=="JLCPCB" and not s["code"]:
                    assert p["permitted_channels"]=="global"
            groups=[p for p in request.values() if p["installer"]=="JLCPCB"]
            summaries.append(dict(population=label,option=tag,month=offset,starts=count,
                factory_mpn=len(groups),factory_net=sum(int(p["required"])for p in groups),
                owner_sites=" ".join(sorted(owner)),owner_net=len(owner)*count,
                public_or_prior_codes=len(codes),missing_ids=" ".join(sorted(p["refs"]for p in groups if not p["lcsc"])),
                recorded_loss_groups=sum(p["loss_25"]!="" for p in factory),
                observed_orderable_groups=sum(p["orderable"]!="" for p in factory),
                floor_known_groups=sum(p["buy_A_floor"]!="" for p in factory),
                price_complete=False,firm_allocation=False,receipt_confirmed=False,status="HOLD"))
        subtotal=sum(Decimal(p["pool_display_usd"] or p["legacy_pool_usd"] or "0") for p in factory)
        assert subtotal==Decimal("4639.8986" if exception else "4870.2686")
        assert sum(not (p["pool_display_usd"] or p["legacy_pool_usd"]) for p in factory)==60
    assert {r:p for r,p in plates["preferred"].items()if r!="C407"}==plates["contingency"]
    assert all(t["net_A"]==t["A_floor"] and t["net_B"]==t["B_floor"] and t["net_pool"]==t["pool_floor"] for t in details)
    assert len(details)==10
    save("readback-HOLD.csv",summaries)
    save("dec18-crosscheck-HOLD.csv",details)
    print("PASS review to 414 native records, 367 fitted sites, both BOM/CPL pairs and six schedules. Supplier pending.")


if __name__=="__main__":
    readback()
