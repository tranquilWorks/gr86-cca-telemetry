"""Compute a reproducible price screen for the exact installed factory population."""
import csv
from decimal import Decimal
import json
from pathlib import Path


root = Path(__file__).resolve().parents[1]
snapshot = root / "production/factory-catalog.json"
catalog = {r["code"]:r for r in json.loads(snapshot.read_text())}
with (root/"production/stock-25x2-quote.csv").open() as file:
    supply = {r["code"]:r for r in csv.DictReader(file)}
if set(supply) != set(catalog):
    raise ValueError("Cost and stock snapshots differ")
factory = {}
with (root/"manufacturing/by-designator.csv").open() as file:
    for row in csv.DictReader(file):
        factory[row["Designator"]] = (row["MPN"],row["LCSC Part #"])
entries = []
matched = set()
for code, entry in catalog.items():
    stock = supply[code]
    refs=entry["references"]
    if (set(refs) & matched or stock["mpn"]!=entry["mpn"] or set(refs)!=set(stock["references"].split())
            or any(factory[r]!=(entry["mpn"],code) for r in refs)):
        raise ValueError(f"Price or supply identity differs for {code}")
    matched.update(refs)
    price = Decimal(str(entry["initial_price_usd"]))
    if not price.is_finite() or price <= 0:
        raise ValueError(f"No usable public price for {code}")
    lot = int(stock["budget_25"])
    both = int(stock["budget_two_lots"])
    def tier(quantity):
        match, = [t for t in entry["price_tiers_usd"]
                  if t["minimum"] <= quantity and (t["maximum"] < 0 or quantity <= t["maximum"])]
        return Decimal(match["unit_usd"])
    each, pooled = tier(lot), tier(both)
    entries.append([code,entry["mpn"]," ".join(refs),price,len(refs),price*len(refs),
                    lot,each,lot*each,both,pooled,both*pooled,2*lot*each-both*pooled,entry["url"]])
if matched!=set(factory):
    raise ValueError("Unpriced factory placements")
entries.sort(key=lambda r:(-r[5],r[0]))
with (root/"production/cost-25x2.csv").open("w") as out:
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(["code","mpn","references","public_initial_USD","per_board","installed_USD_per_board",
                     "lot_25_allowance_qty","lot_tier_USD","lot_25_USD","two_lots_allowance_qty","pooled_tier_USD",
                     "pooled_two_lots_USD","pooling_saving_USD","source"])
    writer.writerows(entries)
print("Nominal installed parts, lot of 25 with allowances, pooled two lots, gross pooling difference")
print(*(sum(row[i] for row in entries).quantize(Decimal(".01")) for i in (5,8,11,12)))
