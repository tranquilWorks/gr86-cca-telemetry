#!/usr/bin/env python3
"""Derive two JLCPCB-only procurement trials. Never alter CAD or the issued lot files."""
from pathlib import Path
from collections import defaultdict
import argparse
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import E9, expand, read_csv, require, encode, generate

# Restore established values/grades when the previous swap only changed distributor.
KEEP = {"R110", "R160", "R503", "R131", "R136", "R1205"}
# Full MPN for one entire assembly batch from one JLC channel.
LOOKUP = {
    "CPF1206B590KE1": "Try original RT1206BRC07590KL first. Recheck divider before TE.",
    "CPF0603B14R3E1": "Try original RT0603BRB0714R3L first. Preserve ohms and excitation error.",
    "CGA6M1X7S1A336M200AC": "Same part at both sites. Check recommended lands.",
    "FMR0H104ZF": "Require explicit bottom THT assembly and shipment acceptance. Only optional second owner fit.",
    "08851.25DR": "Display fuse. Confirm inspection charge.",
    "HVCB0603FDD20M0": "High voltage grade at both positions.",
    "WSLP0603R0330FEA": "Original shunts on both return branches. Also quote WSTM0603QLR033FNR.",
    "RT0603BRD07267KL": "Also quote TNPW0603267KBEEA. Compare MOQ and engineering cost.",
    "LTC4367HMS8#TRPBF": "Both controllers. Preserve H-grade and 32 ms timing.",
    "LM4030AMF-4.096/NOPB": "Keep A grade with the feedback pair.",
    "0885001.DR": "Input fuse. Check first lot against actual losses and book the second separately if needed."
}

def assemble(candidate, original, inventory, second=False):
    original_index = expand(original)
    owner = {"U401"} | ({"C407"} if second else set())
    result, groups, seen = [], defaultdict(list), {}
    for b in candidate:
        refs = b["Designator"].split(",")
        if set(refs) & owner:
            require(second and refs == ["C407"], "owner conflict")
            continue
        if set(refs) & KEEP:
            require(set(refs) <= KEEP and original_index[refs[0]]["Designator"]==b["Designator"], "keep scope")
            b = original_index[refs[0]]
        b = dict(b)
        m = b["MPN"]
        info = inventory.get(m)
        if info:
            c = info["code"]
            require(info["screen"] == "2026-12-16" and info["available"].isdigit(), "catalog snapshot "+m)
            if m == "WSLP0603R0330FEA":
                require(c == "C1517467", "wrong original shunt")
            require(c and (not b["LCSC Part #"] or b["LCSC Part #"] == c), "different catalog code "+m)
            require(seen.setdefault(c,m)==m, "code collision")
            require(info['listing']=='https://jlcpcb.com/partdetail/'+c, "listing mismatch")
            b["LCSC Part #"] = c
        else:
            require(m in {"FMR0H104ZF","CPF1206B590KE1"} and not b["LCSC Part #"], "missing catalog evidence "+m)
        groups[m].extend(refs)
        result.append(b)
    idx = expand(result)
    require(set(idx)==set(original_index)-owner and not owner.intersection(idx), "population")
    require(all(idx[k]["Footprint"] == original_index[k]["Footprint"] for k in idx), "geometry")
    require(all(idx[k][f] == original_index[k][f] for k in KEEP for f in original_index[k] if f != "LCSC Part #"), "restored grades")
    require(sum(idx[k]["MPN"]!=original_index[k]["MPN"] for k in idx)==33, "changed sites")
    need_lookup = set(LOOKUP) - ({"FMR0H104ZF"} if second else set())
    require(set(groups)==set(inventory) | ({"FMR0H104ZF","CPF1206B590KE1"} & need_lookup), "catalog key set")
    schedule=[]
    for m,refs in sorted(groups.items()):
        inf = inventory.get(m,{})
        n = len(refs)
        available = inf.get("available","")
        enough = available != "" and int(available) >= 50*n
        require(enough == (m not in need_lookup), "refresh plan for "+m)
        schedule.append(dict(mpn=m,refs=" ".join(refs),jlc_code=inf.get('code',''),
                             net_25=n*25,net_50=n*50,public_stock=available,
                             review="JLC library" if enough else "JLC preorder or Global Sourcing",
                             status="HOLD",notes=LOOKUP.get(m,"")))
    queue=[r for r in schedule if r["mpn"] in need_lookup]
    require(len(queue)==11-int(second) and len(schedule)==155-int(second), "lookup list")
    require(sum(r["net_50"] for r in queue)==750-50*int(second), "exception demand")
    require(sum(r["net_50"] for r in schedule)==50*len(idx), "annual population")
    return result, schedule, queue

def outputs():
    spec=json.loads((HERE.parent/"selection.json").read_text())
    for file, text in generate(spec).items():
        require((HERE.parent/file).read_bytes()==text.encode(), "stale upstream "+file)
    before=read_csv(E9/"assembly/BOM.csv")
    trial=read_csv(HERE.parent/"BOM-CANDIDATE-HOLD.csv")
    raw=read_csv(HERE/"catalog.csv")
    inv={r["mpn"]:r for r in raw}
    require(len(inv)==len(raw), "duplicate MPN")
    output={}
    for second in [False, True]:
        b, schedule, queue = assemble(trial,before,inv,second)
        idx=expand(b)
        key='two-owner' if second else 'one-owner'
        output[key+'/BOM-HOLD.csv']=encode(b)
        if not second:
            output['routing.csv']=encode(schedule)
            output['lookup.csv']=encode(queue)
        for name in ["CPL","SMT","manual"]:
            placements=[r for r in read_csv(E9/("assembly/"+name+".csv")) if r["Designator"] in idx]
            refs=set(expand(placements))
            if name=="CPL":
                require(refs==set(idx),"CPL scope")
            elif name=="SMT":
                require(len(refs)==356,"SMT scope")
                smt=refs
            else:
                require(len(refs)==10-int(second) and refs.isdisjoint(smt) and refs|smt==set(idx),"manual scope")
            if second and name in ("CPL","manual"):
                output[key+'/'+name+'-HOLD.csv']=encode(placements)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    for name,text in outputs().items():
        dest=HERE/name
        if args.write:
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(text.encode())
        require(dest.read_bytes()==text.encode(),"stale "+name)
    print("Review only | 144 library screens | 11 or 10 sourcing checks | 366 or 365 factory placements")
