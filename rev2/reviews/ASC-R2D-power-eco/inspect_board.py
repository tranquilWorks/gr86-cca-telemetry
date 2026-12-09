"""Compare the routed ECO to the native netlist and map every issued finding to its evidence."""
import argparse
import csv
import json
import hashlib
from pathlib import Path
from xml.etree import ElementTree
from assembly_preview import EDITS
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
criteria=json.loads((ISSUED/"verification/criteria/changed-circuits.json").read_text())
issued_parts={r["reference"]:r for r in criteria["parts"]}
updated_pins={
    "R122":["5V_SHUNT_ANODE","5V_FB"],
    "U122":["unconnected-(U122-NC1-Pad1)","unconnected-(U122-NC_OR_ANODE-Pad2)","unconnected-(U122-NC3-Pad3)","5V_SOURCE","5V_SHUNT_ANODE"],
    "R129":["5V_SOURCE","5V_SHUNT_ANODE"],"C130":["5V_SOURCE","5V_SHUNT_ANODE"],
    "C132":["5V_EN","GND"],"R126":["5V_EN","GND"],
    "C131":["5V_SOURCE","GND"],"C507":["OIL_5V","GND"],"C1409":["SENSOR_REG","EXC_FB"],
    "C501":["OIL_DVDT","OIL_EFUSE_RTN"]}
contract=json.loads((ISSUED/"verification/criteria/native-contract.json").read_text())["factory"]
review=[]
for ref in sorted(issued_parts.keys()|EDITS.keys()):
    original=issued_parts.get(ref,{})
    old_mpn,old_land=contract.get(ref,("",""))
    expected_mpn,expected_land=EDITS.get(ref,(original.get("mpn"),original.get("footprint")))
    expected={str(i):net for i,net in enumerate(updated_pins.get(ref,original.get("nets",[])),1)}
    component=parts[ref]
    actual={p:net for (part,p),net in pins.items() if part==ref}
    if actual!=expected or expected_land!=component.findtext("footprint") or expected_mpn!=component.findtext("fields/field[@name='SupplierMPN']"):
        raise ValueError("Part, land or designed net differs at "+ref)
    prior=original.get("nets",[])
    net_change="; ".join(f"{i}: {old} to {expected.get(str(i))}" for i,old in enumerate(prior,1) if expected.get(str(i))!=old)
    review.append(dict(reference=ref,issued_criterion=bool(original),issued_mpn=old_mpn,
                       current_mpn=expected_mpn,issued_land=old_land,current_land=expected_land,
                       expected_and_routed_nets=json.dumps(actual,sort_keys=True),change_to_issued_pin_criteria=net_change,
                       source=component.findtext("datasheet") or original.get("source",""),
                       status="Native MPN, land, schematic and copper match; independent approval open"))
save("part-review.csv",review)
added=EDITS.keys()-contract.keys()
previous={(r,k):v for (r,k),v in pins.items() if r not in added}
previous["R122","1"]="5V_SOURCE"
def wiring_hash(wires):
    values=sorted((net,r,pin) for (r,pin),net in wires.items())
    return hashlib.sha256(json.dumps(values,separators=(",",":")).encode()).hexdigest()
previous_hash=wiring_hash(previous)
expected_hash=json.loads((ISSUED/"verification/criteria/native-contract.json").read_text())["wiring_digest"]
if previous_hash!=expected_hash:
    raise ValueError("Unexpected delta from the issued full wiring contract")
firmware=json.loads((ISSUED/"firmware/build-identity.json").read_text())
change=dict(issued_pins=len(previous),candidate_pins=len(pins),added_components=sorted(added),
            added_pin_count=len(pins)-len(previous),moved_existing_pin="R122.1 from 5V_SOURCE to 5V_SHUNT_ANODE",
            verified_issued_wiring_sha256=previous_hash,candidate_wiring_sha256=wiring_hash(pins),
            firmware_profile=firmware["firmware_profile"],harness_contract=firmware["harness_contract"],
            paired_app_sha256=firmware["products"]["cca_telemetry.ino.bin"])
(args.out/"wiring-delta.json").write_text(json.dumps(change,indent=2)+"\n")

routing=criteria["routing"]
routes={}
for name in routing["nets"]:
    tracks=[t for t in pcb.GetTracks() if t.GetNetname()==name]
    vias=sum(t.GetClass()=="PCB_VIA" for t in tracks)
    segments=[t for t in tracks if t.GetClass()!="PCB_VIA"]
    width=min(pcbnew.ToMM(t.GetWidth()) for t in segments)
    length=sum(pcbnew.ToMM(t.GetLength()) for t in segments)
    layers=sorted({pcb.GetLayerName(t.GetLayer()) for t in segments})
    if width<routing["min_width_mm"] or length>routing["max_length_mm_per_net"] or vias>routing["max_vias"] or layers!=[routing["layer"]]:
        raise ValueError("Switch routing outside issued limits on "+name)
    routes[name]=dict(min_width_mm=width,total_length_mm=length,vias=vias,layers=layers,segments=len(segments))
(args.out/"switch-routing.json").write_text(json.dumps(dict(criteria=routing,measured=routes),indent=2)+"\n")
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
        evidence="part-review.csv row "+ref;close="Approve exact-MPN datasheet-to-land and pin mapping."
    else:
        checks={
            "RUNTIME-SWITCH-WIDTH":("Width, length, layer and via limits measured; criterion approval open","switch-routing.json","Approve the compact switch-routing criterion."),
            "RUNTIME-R2D-JLC":("Supplier acceptance open","issued assembly-order.md","Obtain written process and exact material acceptance for the final build files."),
            "RUNTIME-R2D-PCBA":("Native placement cross-check done; assembly approval open","assembly-preview.csv and RFQ/placement-datums.csv","Review rotations, polarity, rear retention and factory population against the final preview."),
            "RUNTIME-R2D-Z1-UNUSED":("Makera Z1 milling outside the JLC plated-board process; scope approval open","issued production/assembly-order.md and cam-connectivity.json","Record owner concurrence that the Z1 milled-board process is outside this four-layer plated build.")}
        status,evidence,close=checks[key]
    rows.append(dict(issued_finding=key,item=loc,original_disposition=issue["disposition"],candidate_status=status,
                     evidence=evidence,remaining=close))
if len({r["issued_finding"] for r in rows})!=len(findings):
    raise ValueError("Duplicate finding ID")
save("discrepancies.csv",rows)
print(json.dumps(dict(footprints=len(footprints),native_components=len(parts),pins=len(pins),
                      netlisted_footprints=sum(covered.values()),issued_findings=len(rows))))
