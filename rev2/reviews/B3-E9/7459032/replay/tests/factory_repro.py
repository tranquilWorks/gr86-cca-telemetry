"""Count E9.19 placements, joints, dry lands and commercial data gaps using the archived tables."""
import csv
from collections import Counter
from pathlib import Path

def rows(name):
    with Path(name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

if not __debug__:
    raise SystemExit("Enable Python assertions.")
lots = rows("factory/lots-HOLD.csv")
routes = rows("factory/routes-HOLD.csv")
parts = rows("factory/process-HOLD.csv")
placed = [x for x in parts if x["role"].startswith("FACTORY_")]
assert len(lots)==len(routes)==len(set(x["mpn"] for x in lots))==163
assert {x["ref"]:x["mpn"] for x in placed} == {ref:x["mpn"] for x in lots for ref in x["refs"].split()}
assert all(int(x["per_start"])==len(x["refs"].split()) for x in lots)
assert Counter(x["role"] for x in placed)=={"FACTORY_SMT":357,"FACTORY_THT":10}
assert [x["ref"] for x in parts if x["role"]=="OWNER"]==["U401"]
joints=sum(int(x["thru"]) for x in placed)
dry=sum(int(x["dry_smd_required"]) for x in parts)
assert (joints,dry)==(52,31)
print("Factory lines",len(lots),"placements",len(placed),"secondary joints",joints,"dry SMT lands",dry)
print("Net per lot, separate historical floor, pooled historical floor",*(sum(int(x[k]) for x in lots) for k in ("A_net","A_floor","pool_floor")))
for k in ("catalog_lead","historical_stock","historical_moq","historical_loss_each","current_stock","assembly_approved"):
    print("Missing",k,sum(not x[k] for x in lots))
print("Historical orderable quantity available for",sum(bool(x["orderable_then"]) for x in routes),"MPNs")
print("Unmapped",[(x["refs"],x["mpn"]) for x in lots if not x["catalog_lead"]])
print("Other historical one-lot deficits",[x["refs"] for x in lots if x["old_stock_minus_A_floor"] and float(x["old_stock_minus_A_floor"])<0])
print("Further pooled deficits",[x["refs"] for x in lots if x["old_stock_minus_pool_floor"] and float(x["old_stock_minus_pool_floor"])<0<=float(x["old_stock_minus_A_floor"])])
print("No inventory or assembly acceptance is inferred.")
