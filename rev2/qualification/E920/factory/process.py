"""Cross-check faces and raw paste layers in KiCad's native text output."""
from collections import Counter
import re


SUPPORT={"L151","C131","C136","C507","J1201"}
REVIEW={"J401","Q1103","D1101","D102","D1112"}


def process_order(rows):
    """The first side sees a second thermal excursion. Keep U201 on the final pass."""
    count=Counter()
    exposure=Counter()
    for r,v in rows.items():
        role=v["role"]
        if role=="FACTORY_SMT":
            stage,cycles=(1,2) if v["face"]=="B" else (2,1)
        else:
            stage,cycles={"FACTORY_THT":(3,0),"OWNER":(4,0),"DNP":(0,0)}[role]
        assert (v["stage"],v["oven_passes"])==(stage,cycles),r
        assert v["inverted_support"]==("positive" if r in SUPPORT else
                                        "check retention" if stage==1 else ""),r
        assert r not in SUPPORT|REVIEW or stage==1
        count[stage]+=1
        exposure[cycles]+=1
        assert v["joints_after_smt"]==(v["thru"] if role.startswith("FACTORY_") else 0),r
    assert count=={0:5,1:262,2:178,3:10,4:1} and exposure=={0:16,1:178,2:262}
    assert rows["U201"]["stage"]==2 and rows["U201"]["mpn"]=="ESP32-S3-WROOM-1-N8R2"
    assert all(rows[r]["stage"]==1 for r in ("C131","C136","C507","L151","J401","J1201"))
    assert all(rows[r]["stage"]==2 for r in ("L121","J801","C162","U806","R822","C812"))
    assert all(rows[r]["stage"]==1 for r in ("U1404","C1414","C1415","R829","R830","R831","U202","U805","U807","U406","C408","R415","C410"))
    assert all(rows[r]["stage"]==2 for r in ("U808","U809","U1403","R416","C411"))
    assert rows["U401"]["stage"]==4 and rows["C407"]["stage"]==3
    assert sum(v["joints_after_smt"] for v in rows.values())==52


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
            action="16 contacts share 12 physical cuts. Suppress four S1 apertures. Factory secondary solder."
        stage={"OWNER":4,"DNP":0,"FACTORY_THT":3,"FACTORY_SMT":1 if face=="B" else 2}[role]
        cycles={1:2,2:1}.get(stage,0)
        if ref=="U201":
            action="Front, one reflow only. MSL 3. Verify conditioning and temperature record."
        elif ref in ("C131","C136","C507","L151","J401"):
            action="Rear first. Verify two-pass qualification, retention and clearance in the front fixture."
        elif ref=="U151":
            assert stage==1 and p["MPN"]=="TPS57112CQRTERQ1"
            action="Rear first. Verify MSL 3 floor life, both profiles, four filled capped vias, SPI and X-ray after each pass."
        elif ref=="U806":
            assert stage==2 and p["MPN"]=="TS3USB221AQRSERQ1" and pads["paste_smd"]==10
            action="Front only. RSE0010A, confirm pin 1 and 10 split-width apertures. Inspect paste, orientation and hidden joints."
        elif ref=="C162":
            action="Front only. Verify exact XY grade, polarity, profile and operating temperature."
        if ref in SUPPORT:
            action+=" Require positive support during inversion."
        elif ref in REVIEW:
            action+=" Verify retained joints during inversion or add qualified support."
        rows[ref]=dict(ref=ref,inverted_support="positive" if ref in SUPPORT else
            "check retention" if stage==1 else "",mpn=p.get("MPN",""),face=face,role=role,thru=th,
            smd=pads["smd"],raw_paste_smd=pads["paste_smd"],raw_paste_thru=pads["paste_thru_hole"],
            dry_smd_required=pads["smd"] if role in ("OWNER","DNP") else 0,stage=stage,oven_passes=cycles,
            joints_after_smt=th if role.startswith("FACTORY_") else 0,action=action,status="HOLD")
    assert expected==rows.keys()
    assert {r for r in rows if rows[r]["dry_smd_required"]}==set("C203 R306 R1006 D1203 R1217 U401".split())
    assert sum(r["raw_paste_smd"] for r in rows.values() if r["dry_smd_required"])==31
    assert rows["J1201"]["raw_paste_thru"]==4
    mf=["F1",*[f"J{i}" for i in range(701,707)]]
    assert len(mf)==7 and sum(rows[r]["thru"] for r in mf)==42
    assert all(rows[r]["role"]=="FACTORY_THT" and rows[r]["face"]=="F" for r in mf)
    assert rows["J202"]["thru"]==rows["J203"]["thru"]==2
    assert rows["R301"]["role"]=="FACTORY_SMT"
    assert secondary==52 and faces["FACTORY_SMT","F"]==178 and faces["FACTORY_SMT","B"]==262
    assert faces["FACTORY_THT","F"]==9 and faces["FACTORY_THT","B"]==1
    assert sum(r["dry_smd_required"] for r in rows.values())==31
    process_order(rows)
    controls=[("U806","stage",1),("U806","oven_passes",2),("U201","stage",1),("U201","oven_passes",2),("U201","face","B"),
        ("C131","oven_passes",1),("C407","stage",2),("C407","oven_passes",1),
        ("L151","inverted_support","check retention"),("C131","inverted_support",""),
        ("J1201","inverted_support",""),("Q1103","inverted_support",""),
        ("J1201","joints_after_smt",0),("J401","stage",2),("U401","stage",3),("C203","stage",1)]
    for ref,key,val in controls:
        trial={**rows,ref:{**rows[ref],key:val}}
        try:process_order(trial)
        except AssertionError:continue
        raise AssertionError((ref,key,"unauthorized stage"))
    print("PASS rear first, U201 single reflow, secondary and owner sequence.",len(controls),"mutations refused.")
    save("process-HOLD.csv",[rows[k] for k in sorted(rows)])
    print("Raw layers",sum(r["raw_paste_smd"] for r in rows.values() if r["dry_smd_required"]),
          "paste assignments to exclude and",rows["J1201"]["raw_paste_thru"],"shell assignments to review.")
