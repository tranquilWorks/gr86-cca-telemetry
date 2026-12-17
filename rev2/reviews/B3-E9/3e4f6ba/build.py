#!/usr/bin/env python3
"""Rebuild a review BOM from the sealed E9 inputs without writing into E9."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
E9 = HERE.parents[2] / "qualification/E9"
BASE = "3e4f6ba72c013d93ba5253bddfec05f274996b39"
HASHES = {
    "assembly/BOM.csv":"ee019c04aaa461b4802174c718d433227e75d857e75bb313670bf8b4c38a6a7e",
    "assembly/CPL.csv":"31b381ab7630047d2922a2e25d6f82ecdce396acfa543d36bd494a0e52e5e0bb",
    "parts.json":"4e51af1cf226df0f6b7896ca4549d48ac9c652cef584d8748f0a2815bc1e941a",
    "checks/pins.json":"e592ac6413c21a158428c31152449da2f6eb1de1c1fb86e170aa1941c9519935",
}

def require(ok, problem):
    if not ok:
        raise ValueError(problem)

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def encode(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()

def expand(rows):
    indexed = {}
    for row in rows:
        for ref in row["Designator"].split(","):
            require(ref and ref not in indexed, "duplicate or blank reference " + ref)
            indexed[ref] = row
    return indexed

def generate(spec):
    require(spec["base"] == BASE and spec["status"] == "ENGINEERING CANDIDATE ONLY", "wrong revision or status")
    for file, digest in HASHES.items():
        require(hashlib.sha256((E9/file).read_bytes()).hexdigest() == digest, "refresh against new " + file)
    bom = read_csv(E9/"assembly/BOM.csv")
    old = expand(bom)
    cpl = expand(read_csv(E9/"assembly/CPL.csv"))
    parts = json.loads((E9/"parts.json").read_text())
    pins = json.loads((E9/"checks/pins.json").read_text())
    require(set(old) == set(cpl) and len(old) == 366 and 'U401' not in old, "assembly split")
    groups = spec["changes"]
    require(Counter(a["trigger"] for a in groups) ==
            {"short or missing":22,"lifecycle":2,"second lot":7,"unmapped":3,"reserve":10}, "findings coverage")
    byref = {}
    for a in groups:
        k = a["refs"][0]
        refs = set(a["refs"])
        require(len(a["refs"]) == len(refs) and not refs.intersection(byref), "duplicate decision " + k)
        require(refs == {r for r, b in old.items() if b["MPN"] == a["original"]}, "partial MPN or source drift " + k)
        require(a["mpn"] and a["maker"] and a["validate"] and a["url"].startswith("https://"), "missing evidence " + k)
        require((a["mpn"] != a["original"]) == (a["action"] == "substitute"), "wrong action " + k)
        if a["source"] == "JLCPCB":
            require(a["code"] and a["url"].endswith("/"+a["code"]) and a["stock"] == a["jlc_stock"], "code mismatch " + k)
        need = 50 * len(refs)
        depth = max([a["stock"]] + [l["stock"] for l in a["other_leads"] if l["mpn"] == a["mpn"]])
        require(a["stock"] >= need and depth >= 3*need, "insufficient unpooled evidence " + k)
        for ref in refs:
            byref[ref] = a
    changed = []
    for row in bom:
        refs = row["Designator"].split(",")
        a = byref.get(refs[0])
        if a:
            require(all(byref.get(r) == a for r in refs), "mixed choice")
            row = dict(row)
            row.update(MPN=a["mpn"], Manufacturer=a["maker"])
            row["LCSC Part #"] = a["code"] if a["source"] == "JLCPCB" else ""
            if a["comment"]:
                row["Comment"] = a["comment"]
            if refs == ["R1131"]:
                row["Comment"] += " DISPLAY DIV RTN"
            elif refs == ["R169"]:
                row["Comment"] += " BULK EN TOP"
            elif refs[0] in ("U152", "U153"):
                row["Comment"] += " REVERSE BLOCKING" if refs[0]=="U152" else " BULK CHARGER"
        changed.append(row)
    new = expand(changed)
    require(set(new) == set(old) and len(changed) == 224 and len({b["MPN"] for b in changed}) == 155, "BOM population")
    seen, overlay = {}, {}
    for r,b in new.items():
        x = parts[r]
        require(not x["dnp"] and x["MPN"] == old[r]["MPN"] and b["Footprint"] == old[r]["Footprint"], "land or fit drift " + r)
        code = b["LCSC Part #"]
        if code:
            require(seen.setdefault(code,b["MPN"]) == b["MPN"], "ambiguous code "+code)
        if r not in byref:
            require(b==old[r],"unscoped change "+r)
            continue
        a = byref[r]
        overlay[r] = dict(expected_mpn=x["MPN"], proposed_mpn=b["MPN"], manufacturer=b["Manufacturer"],
                          proposed_value=b["Comment"], existing_footprint=b["Footprint"], pins=pins[r],
                          side=cpl[r]["Layer"], assembly=x["Assembly"], catalog_match=code,
                          sourcing=a["source"], status="HOLD")
    for r in ["F101","F1101","C407","R115","R116","U101","U1103","C127","C128","U122"]:
        require(new[r]["MPN"] == old[r]["MPN"],"protected identity "+r)
    require(new["R1404"]["MPN"]=="CPF0603B14R3E1" and new["R122"]["MPN"]=="RT0805BRD071K33L"
            and new["R123"]["MPN"]=="RT0603BRD0715K8L", "precision pair or excitation identity")
    require(new["D103"]["MPN"]=="SMCJ24A" and new["D1101"]["MPN"]=="SMCJ24CA", "TVS direction")
    require(new["L151"]["MPN"]=="XAL6060-682MEC", "inductance")
    require(sum(new[k]["MPN"]!=old[k]["MPN"] for k in old) == 39, "substitution coverage")
    require(len(seen)==141, "catalog coverage")
    return {"BOM-CANDIDATE-HOLD.csv": encode(changed),
            "overlay.json": json.dumps(overlay,indent=2,ensure_ascii=False)+"\n"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="write the two local review files")
    args=parser.parse_args()
    outputs=generate(json.loads((HERE/"selection.json").read_text()))
    for filename, text in outputs.items():
        p=HERE/filename
        if args.write:
            p.write_bytes(text.encode())
        require(p.read_bytes()==text.encode(), "stale output " + filename)
    print("HOLD | E9.11 | 224 rows | 366 factory positions | 155 MPNs | 141 catalog | 14 external")
    print("31 substituted MPNs on 39 sites. U401 remains owner-installed. No CAD or allocation approval.")

if __name__ == "__main__":
    main()
