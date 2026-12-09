"""Compare the routed ECO to the native netlist and map every issued finding to its evidence."""
import argparse
import csv
import json
from pathlib import Path
from xml.etree import ElementTree
import pcbnew

HERE=Path(__file__).resolve().parent
ISSUED=HERE.parents[1]/"ASC-R2D"
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("board",type=Path);p.add_argument("xml",type=Path);p.add_argument("out",type=Path)
args=p.parse_args();args.out.mkdir(exist_ok=True)
pcb=pcbnew.LoadBoard(str(args.board));doc=ElementTree.parse(args.xml)
parts={c.get("ref"):c for c in doc.findall("components/comp")}
pins={(p.get("ref"),p.get("pin")):n.get("name") for n in doc.findall("nets/net") for p in n}
covered={};footprints=[]
for fp in sorted(pcb.GetFootprints(),key=lambda f:f.GetReference()):
    ref=fp.GetReference()
    seen={}
    for pad in fp.Pads():
        key=pad.GetNumber()
        if not key:
            continue
        if key in seen and seen[key]!=pad.GetNetname():
            raise ValueError("Conflicting duplicate land at "+ref+"."+key)
        seen[key]=pad.GetNetname()
    e=parts.get(ref)
    mpn=fp.GetFieldText("MPN") if fp.HasFieldByName("MPN") else ""
    native={k[1]:v for k,v in pins.items() if k[0]==ref}
    if e is not None:
        if fp.GetFPIDAsString()!=e.findtext("footprint"):
            raise ValueError("Footprint mismatch "+ref)
        if mpn!=(e.findtext("fields/field[@name='MPN']") or ""):
            raise ValueError("MPN mismatch "+ref)
        if any(seen.get(k)!=v for k,v in native.items()) or any(v and k not in native for k,v in seen.items()):
            raise ValueError("Net mismatch "+ref)
    covered[ref]=e is not None
    footprints.append(dict(ref=ref,mpn=mpn,footprint=fp.GetFPIDAsString(),side=pcb.GetLayerName(fp.GetLayer()),
                           netlisted=e is not None,pins=json.dumps(seen,sort_keys=True)))
if any(r not in covered for r in parts):
    raise ValueError("Missing board reference "+str(set(parts)-set(covered)))
def save(name,rows):
    with (args.out/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)
save("as-routed-pins.csv",footprints)
findings=json.loads((ISSUED/"verification/assurance/findings.json").read_text())["findings"]
rows=[]
for issue in findings:
    key=issue["id"];loc=issue["location"]
    if key.startswith("CORE-MODEL-EXC-LOOP"):
        status="Passed in routed candidate simulation";evidence="sensor.csv";close="Correlate the rail on an assembled board."
    elif key.startswith("CORE-FA"):
        status="Open physical qualification";evidence="issued first-article.csv row "+loc
        close="Complete this traveler with an identified board, fixture and evidence."
    elif key.startswith("RUNTIME-COVERAGE-"):
        ref=key.removeprefix("RUNTIME-COVERAGE-")
        if ref not in covered:raise ValueError("Unmapped legacy footprint "+ref)
        status="Native footprint inventoried; independent coverage approval open"
        evidence="as-routed-pins.csv row "+ref
        close="Approve the applicable per-instance check set and repeat the formal assessment."
    elif key.startswith("RUNTIME-PINS-"):
        ref=key.removeprefix("RUNTIME-PINS-")
        if not covered.get(ref):raise ValueError("Unmapped electrical part "+ref)
        status="Schematic and PCB agree; independent part review open"
        evidence="as-routed-pins.csv row "+ref;close="Approve exact-MPN datasheet-to-land and pin mapping."
    else:
        checks={
            "RUNTIME-SWITCH-WIDTH":("Configured DRC passes; switch geometry signoff open","native-checks.json","Approve the switch trace-width criterion."),
            "RUNTIME-R2D-JLC":("Supplier acceptance open","issued assembly-order.md","Obtain written process and exact material acceptance for the final build files."),
            "RUNTIME-R2D-PCBA":("Native placement cross-check done; assembly approval open","as-routed-pins.csv","Review rotations, polarity, rear retention and factory population against the final preview."),
            "RUNTIME-R2D-Z1-UNUSED":("Independent unused-pad disposition open","issued physical-pads.json","Approve the declared unused physical pad classification.")}
        status,evidence,close=checks[key]
    rows.append(dict(issued_finding=key,item=loc,original_disposition=issue["disposition"],candidate_status=status,
                     evidence=evidence,remaining=close))
if len({r["issued_finding"] for r in rows})!=len(findings):
    raise ValueError("Duplicate finding ID")
save("discrepancies.csv",rows)
print(json.dumps(dict(footprints=len(footprints),native_components=len(parts),pins=len(pins),
                      netlisted_footprints=sum(covered.values()),issued_findings=len(rows))))
