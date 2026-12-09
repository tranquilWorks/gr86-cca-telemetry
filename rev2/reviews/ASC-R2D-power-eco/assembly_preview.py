"""Cross-check the candidate factory population and placements before supplier review."""
import argparse
import csv
import json
from pathlib import Path
from xml.etree import ElementTree
from collections import Counter

HERE=Path(__file__).resolve().parent
ISSUED=HERE.parents[1]/"ASC-R2D"
EDITS={
    "R122":("RNCF0805TKY2K49","RevB:R_0805_2012Metric"),"R123":("RNCF0603TKY2K34","RevB:R_0603_1608Metric"),
    "U122":("LM4030AMF-2.5/NOPB","Package_TO_SOT_SMD:SOT-23-5"),"R129":("CRCW060322K0FKEA","RevB:R_0603_1608Metric"),
    "R126":("TNPW060327K4BEEA","RevB:R_0603_1608Metric"),"C132":("GRM1885C1H103FA01D","RevB:C_0603_1608Metric"),
    "C130":("GRM1885C1H103FA01D","RevB:C_0603_1608Metric"),"C131":("10SVPE220M","Capacitor_SMD:CP_Elec_6.3x5.9"),
    "C1409":("GRM188R71E224KA88D","RevB:C_0603_1608Metric"),"C507":("10SVPE220M","Capacitor_SMD:CP_Elec_6.3x5.9"),
    "R1404":("RT0603BRB0714R3L","RevB:R_0603_1608Metric"),"R507":("WSL2512R0200FEA","Resistor_SMD:R_2512_6332Metric"),
    "C501":("GRM32ER71A476KE15L","Rev1:Murata_GRM32_1210")}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("xml",type=Path);p.add_argument("positions",type=Path);p.add_argument("csv",type=Path)
    p.add_argument("--owner-csv", type=Path, help="Write the owner-installed population from the checked schematic")
    a=p.parse_args()
    with a.positions.open() as f:slots=list(csv.DictReader(f))
    positions={r["Ref"]:r for r in slots}
    if len(positions)!=len(slots):raise ValueError("Duplicate native placement")
    base=json.loads((ISSUED/"verification/criteria/native-contract.json").read_text())["factory"]
    expected={ref:tuple(vals) for ref,vals in base.items()}|EDITS
    found={};rows=[];owner=[]
    for comp in ElementTree.parse(a.xml).findall("components/comp"):
        ref=comp.get("ref");flags={p.get("name") for p in comp.findall("property")}
        if flags & {"dnp","exclude_from_bom"}:continue
        fields={v.get("name"):v.text or "" for v in comp.findall("fields/field")}
        if fields.get("Assembly")=="OWNER":
            owner.append((ref,fields.get("MPN")));continue
        land=comp.findtext("footprint");pos=positions[ref];value=comp.findtext("value");mpn=fields["SupplierMPN"]
        if fields.get("Assembly") not in ("FACTORY_SMT","FACTORY_THT") or pos["Package"]!=land.split(":")[-1] or pos["Val"]!=value:
            raise ValueError("Incomplete or mismatched factory placement "+ref)
        found[ref]=(mpn,land)
        code=fields.get("LCSC","")
        if not code and ref not in ("F1101","R122","R123"):
            raise ValueError("Unresolved sourcing route "+ref)
        rows.append(dict(ref=ref,mpn=mpn,schematic_mpn=fields["MPN"],manufacturer=fields["Manufacturer"],value=value,footprint=land,
                         catalog_code=code,procurement="catalog" if code else "exact-MPN factory quote",
                         assembly=fields["Assembly"],side=pos["Side"],x_mm=pos["PosX"],y_mm=pos["PosY"],native_rotation_deg=pos["Rot"]))
    if found!=expected or owner!=[("U401","PA1616D")]:
        changed={ref:(expected.get(ref),found.get(ref)) for ref in expected.keys()|found.keys() if expected.get(ref)!=found.get(ref)}
        raise ValueError(f"Unexpected factory population {changed} or owner assembly {owner}")
    with a.csv.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(sorted(rows,key=lambda r:r["ref"]))
    if a.owner_csv:
        with a.owner_csv.open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["Designator", "MPN"])
            writer.writerows(owner)
    print(json.dumps(dict(factory=len(rows),sides=dict(Counter(r["side"] for r in rows)),owner=owner,
                          exact_quote=[r["ref"] for r in rows if not r["catalog_code"]])))
