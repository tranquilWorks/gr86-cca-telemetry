"""Screen nominal placements and JLC library calculator allowances for a pilot."""
import argparse
import csv
import json
from pathlib import Path


def assembly_requirement(entry, nominal, load_count):
    # JLC parts-calculator model. Actual order matching and feeder settings govern.
    # https://pkg.go.dev/github.com/PatrickWalther/go-jlcpcb-parts@v1.4.0#hdr-PCBA_attrition_and_order_quantity
    fields = [entry.get(k) for k in ("base_loss", "minimum_placement", "package_quantity")]
    if not all(isinstance(n, int) and n >= 0 for n in fields):
        return None
    loss, minimum, pack = fields
    extra = load_count * (loss + max(0, nominal - pack) // 500)
    return max(nominal + extra, minimum)


def screen(entry, boards):
    if entry.get("error") or entry["bom_mpn"] != [entry["mpn"]]:
        raise ValueError(f"Unverified supplier identity for {entry['code']}")
    nominal = boards * entry["per_board"]
    stock = entry["overseas_stock"]
    single = assembly_requirement(entry, nominal, 1)
    double = assembly_requirement(entry, nominal, 2)
    if stock < nominal:
        assessment = "source required"
    elif double is None:
        assessment = "assembly allowance unavailable"
    elif stock < single:
        assessment = "short including assembly allowance"
    elif stock < double:
        assessment = "confirm side-dependent allowance"
    elif entry.get("presale") is None or entry["presale"] < double:
        assessment = "confirm public assembly allocation"
    else:
        assessment = "public screen covered"
    return dict(JLC_code=entry["code"], MPN=entry["mpn"], references=" ".join(entry["references"]),
                per_board=entry["per_board"], pilot_quantity=boards, required=nominal,
                public_stock=stock, public_presale=entry.get("presale"),
                pilot_shortfall=max(0, nominal - stock), assessment=assessment,
                retrieved_utc=entry["retrieved_utc"], source=entry["url"],
                single_allowance_total=single, double_allowance_total=double,
                double_allowance_margin=stock-double if double is not None else None)


def write(path, rows, columns):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--boards", type=int, default=5)
    parser.add_argument("--exceptions", type=Path, help="Write the lines needing a supplier decision")
    args = parser.parse_args()
    if args.boards < 1:
        parser.error("Board quantity must be positive")
    records = json.loads(args.snapshot.read_text())
    if not records or len({e["code"] for e in records}) != len(records):
        raise ValueError("Expected a nonempty catalog with one entry per part code")
    rows = [screen(entry, args.boards) for entry in records]
    write(args.output, rows, rows[0].keys())
    if args.exceptions:
        write(args.exceptions, (r for r in rows if r["assessment"] != "public screen covered"), rows[0].keys())
