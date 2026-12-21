"""Cross-check faces and raw paste layers in KiCad's native text output."""
from collections import Counter
import re


def check(e,parts,save):
    pcb=(e/"cad"/"GR86_Rev1.kicad_pcb").read_text()
    faces=Counter()
    rows={}
    secondary=0
    expected={r for r,p in parts.items() if p["dnp"] or p.get("Assembly") in
              ("OWNER","FACTORY_SMT","FACTORY_THT")}
    for block in pcb.split('(footprint "')[1:]:
        ref=re.search(r'\(property "Reference" "([^"]+)"',block)
        if not ref or ref[1] not in expected:
            continue
        ref=ref[1]
        assert ref not in rows
        p=parts[ref]
        face=re.search(r'\(layer "([FB])\.Cu"\)',block)[1]
        role="DNP" if p["dnp"] else p["Assembly"]
        faces[role,face]+=1
        pads=Counter()
        for b in block.split('(pad "')[1:]:
            shape=re.match(r'[^"]*" (\S+)',b)[1]
            layers=re.search(r'\(layers ([^\)]+)\)',b)[1]
            pads[shape]+=1
            if ".Paste" in layers:
                pads["paste_"+shape]+=1
        th=pads["thru_hole"]
        secondary+=th if role.startswith("FACTORY_") else 0
        action={"OWNER":"Dry all lands. Owner solder after factory stages.",
                "DNP":"No paste or assembly.",
                "FACTORY_THT":"Factory secondary solder.",
                "FACTORY_SMT":"Factory SMT process."}[role]
        if ref=="U401":
            assert role=="OWNER" and pads["smd"]==20 and face=="F"
        if ref=="C407":
            assert role=="FACTORY_THT" and th==2 and face=="B"
            action="Rear factory insertion after SMT. Verify vent, restraint and shipping."
        if ref=="J1201":
            assert role=="FACTORY_SMT" and th==4 and pads["smd"]==16 and face=="B"
            action="16 contacts. Suppress four S1 apertures for secondary solder or qualify pin-in-paste."
        rows[ref]=dict(ref=ref,mpn=p.get("MPN",""),face=face,role=role,thru=th,
            smd=pads["smd"],raw_paste_smd=pads["paste_smd"],raw_paste_thru=pads["paste_thru_hole"],
            dry_smd_required=pads["smd"] if role in ("OWNER","DNP") else 0,action=action,status="HOLD")
    assert expected==rows.keys()
    assert secondary==52 and faces["FACTORY_SMT","F"]==145 and faces["FACTORY_SMT","B"]==212
    assert faces["FACTORY_THT","F"]==9 and faces["FACTORY_THT","B"]==1
    assert sum(r["dry_smd_required"] for r in rows.values())==31
    save("process-HOLD.csv",[rows[k] for k in sorted(rows)])
    print("Raw layers",sum(r["raw_paste_smd"] for r in rows.values() if r["dry_smd_required"]),
          "paste assignments to exclude and",rows["J1201"]["raw_paste_thru"],"shell assignments to review.")
