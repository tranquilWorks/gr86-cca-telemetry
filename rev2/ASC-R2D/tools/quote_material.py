"""Reconcile the candidate's exact BOM and both-side placements into the quote register."""
import csv
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
from stock import assembly_requirement

ROOT=Path(__file__).resolve().parents[1]
def read(path):
    with path.open() as f:return list(csv.DictReader(f))
def write(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)

def main():
    historical=json.loads((ROOT.parent/"ASC-R2C/production/factory-catalog.json").read_text())
    observations={(e["code"],e["mpn"]):e for e in historical}
    components=read(ROOT/"manufacturing/by-designator.csv")
    placements={e["Designator"]:e for e in read(ROOT/"manufacturing/CPL.csv")}
    datums={e["reference"]:e for e in read(ROOT/"assembly/placement-datums.csv")}
    groups=defaultdict(list)
    preview=[]
    for c in components:
        ref=c["Designator"];p=placements[ref];d=datums[ref]
        groups[c["MPN"],c["LCSC Part #"],c["Manufacturer"]].append(ref)
        preview.append(dict(reference=ref,mpn=c["MPN"],footprint=c["Footprint"],side=p["Layer"],
                            x_mm=d["center_x_mm"],y_mm=d["center_y_mm"],rotation_deg=p["Rotation"],
                            datum=d["contact"],datum_net=d["contact_net"],datum_x_mm=d["contact_x_mm"],datum_y_mm=d["contact_y_mm"],
                            supplier_rotation_deg="",preview_file="",landmark_verified="",inspector=""))
    if len(preview)!=len(placements) or len(preview)!=len({p["reference"] for p in preview}):
        raise ValueError("Incomplete placement preview")
    quote=[]
    routes={"08851.25DR":"https://www.digikey.com/en/products/detail/littelfuse-inc/08851-25DR/8345700",
            "RNCF0805TKY4K99":"https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0805TKY4K99/4072350",
            "RNCF0603TKY1K60":"https://www.digikey.com/en/products/detail/stackpole-electronics-inc/RNCF0603TKY1K60/27751301"}
    for (mpn,code,brand),refs in sorted(groups.items()):
        old=observations.get((code,mpn),{})
        sides={placements[r]["Layer"] for r in refs};n=len(refs)
        budget=assembly_requirement(old,n*25,len(sides))
        quote.append(dict(maker=brand,MPN=mpn,C_code=code,designators=" ".join(refs),sides=" ".join(sorted(sides)),
                          per_board=n,net_5=n*5,net_25=n*25,net_50=n*50,modeled_loads_per_lot=len(sides),
                          budget_5=assembly_requirement(old,n*5,len(sides)),budget_25=budget,budget_two_separate_lots=2*budget if budget is not None else None,
                          baseline_stock_observed_utc=old.get("retrieved_utc"),baseline_public_qty=old.get("overseas_stock"),baseline_presale_qty=old.get("presale"),
                          alternate="none approved",route=("https://jlcpcb.com/partdetail/"+code if code else routes[mpn]),
                          lot1_allocation="",lot2_allocation="",actual_loading_allowance="",unit_price="",lead_time="",PCN_PDN="",supplier_disposition="pending"))
    if sum(x["net_25"] for x in quote)!=len(preview)*25:raise ValueError("Lot count differs from placements")
    write(ROOT/"production/quote-material.csv",quote);write(ROOT/"assembly/factory-preview.csv",preview)

if __name__=="__main__":main()
