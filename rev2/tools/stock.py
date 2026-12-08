"""Convert a public catalog snapshot to a part-by-part pilot quantity check."""
import argparse
import csv
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("snapshot", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--boards", type=int, default=5)
parser.add_argument("--exceptions", type=Path, help="Also write the lines requiring a supplier stock or allocation decision")
args = parser.parse_args()
if args.boards < 1:
    parser.error("Board quantity must be positive")
entries = json.loads(args.snapshot.read_text())
columns = ("JLC_code", "MPN", "references", "per_board", "pilot_quantity", "required",
           "public_stock", "public_presale", "pilot_shortfall", "assessment", "retrieved_utc", "source")
with args.output.open("w", newline="") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(columns)
    for e in entries:
        if e.get("error") or e["bom_mpn"] != [e["mpn"]]:
            raise ValueError(f"Unverified supplier identity for {e['code']}")
        needed = args.boards * e["per_board"]
        gap = max(0, needed - e["overseas_stock"])
        state = ("source required" if gap else "confirm allocation" if
                 (e.get("presale") or 0) < needed else "public quantity covers nominal demand")
        writer.writerow((e["code"], e["mpn"], " ".join(e["references"]), e["per_board"], args.boards,
                         needed, e["overseas_stock"], e["presale"], gap, state, e["retrieved_utc"], e["url"]))

if args.exceptions:
    with args.output.open() as source, args.exceptions.open("w", newline="") as out:
        reader = csv.DictReader(source)
        writer = csv.DictWriter(out, reader.fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(r for r in reader if r["assessment"] != "public quantity covers nominal demand")
