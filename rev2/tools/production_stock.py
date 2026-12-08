"""Screen two separate 25-board orders against a dated, exact-MPN JLC catalog."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from stock import screen, write

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def generate(snapshot, quote_alternates=None):
    factory = rows(ROOT / "manufacturing/by-designator.csv")
    parts = {r["Designator"]: (r["LCSC Part #"], r["MPN"]) for r in factory}
    if len(parts) != len(factory):
        raise ValueError("Duplicate factory designator")
    cpl = rows(ROOT / "manufacturing/CPL.csv")
    if Counter(r["Designator"] for r in cpl) != Counter(parts.keys()):
        raise ValueError("Factory population differs from placement file")
    owner = rows(ROOT / "manufacturing/owner-install.csv")
    if owner != [{"Designator": "U401", "MPN": "PA1616D"}] or "U401" in parts:
        raise ValueError("The owner-install contract changed")
    catalog = json.loads(snapshot.read_text())
    indexed = {}
    for entry in catalog:
        if entry.get("error") or entry["bom_mpn"] != [entry["mpn"]]:
            raise ValueError(f"Unresolved source for {entry['code']}")
        for ref in entry["references"]:
            if ref in indexed:
                raise ValueError(f"Repeated catalog designator {ref}")
            indexed[ref] = (entry["code"], entry["mpn"])
        if entry["per_board"] != len(entry["references"]):
            raise ValueError(f"Invalid quantity for {entry['code']}")
    if indexed != parts or len({e["code"] for e in catalog}) != len(catalog):
        raise ValueError("Inventory is incomplete or disagrees with the native BOM export")
    if quote_alternates:
        from production_quote import QUOTE_BOM, make_bom, read_inputs

        if make_bom(read_inputs()) != (ROOT / QUOTE_BOM).read_bytes():
            raise ValueError("The derived quote BOM needs regeneration")
        observed = {e["code"]: e for e in catalog}
        for e in json.loads(quote_alternates.read_text()):
            if e.get("error") or e["bom_mpn"] != [e["mpn"]]:
                raise ValueError(f"Duplicate or incomplete alternate {e['code']}")
            if e["code"] in observed and observed[e["code"]]["mpn"] != e["mpn"]:
                raise ValueError(f"Conflicting identity for {e['code']}")
            observed.setdefault(e["code"], e)
        refs_by_code = defaultdict(list)
        for row in rows(ROOT / QUOTE_BOM):
            code = row["LCSC Part #"]
            if code not in observed or row["MPN"] != observed[code]["mpn"]:
                raise ValueError(f"No exact quote-part inventory for {code}")
            refs_by_code[code].extend(row["Designator"].split(","))
        catalog = [dict(observed[c], references=refs, per_board=len(refs),
                        bom_mpn=[observed[c]["mpn"]]) for c, refs in sorted(refs_by_code.items())]
    results = []
    for entry in catalog:
        item = screen(entry, 25)
        demand = item["double_allowance_total"]
        public, presale = item["public_stock"], item["public_presale"]
        if demand is None or presale is None:
            status = "allowance or allocation unknown"
        elif min(public, presale) < demand:
            status = "resolve first batch"
        elif min(public, presale) < 2 * demand:
            status = "resolve second batch"
        elif min(public, presale) < 4 * demand:
            status = "watch replenishment"
        else:
            status = "covered"
        results.append(dict(code=entry["code"], mpn=entry["mpn"], references=item["references"],
                            per_board=entry["per_board"], nominal_25=item["required"],
                            one_load_25=item["single_allowance_total"], budget_25=demand,
                            budget_two_lots=None if demand is None else 2 * demand,
                            public=public, presale=presale, first_lot_public_screen=item["assessment"],
                            cadence_status=status, checked_utc=entry["retrieved_utc"], source=entry["url"]))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--quote-alternates", type=Path, help="additional JLC records to screen the engineering quote BOM")
    args = parser.parse_args()
    report = generate(args.snapshot, args.quote_alternates)
    write(args.output, report, report[0].keys())
    print(dict(Counter(r["cadence_status"] for r in report)))
