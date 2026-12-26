"""Rank a procurement.py run locally. All stock gaps are public hints only."""
import argparse
from collections import defaultdict
from decimal import Decimal as D
import json
from pathlib import Path
import os
import tempfile

from procurement import records, require, write

SCENARIOS = ("separate", "pool")


def per_board(total):
    return D(total) / 50 if total not in (None, "") else None


def usd(value):
    return "unknown" if value is None else f"${value:.2f}"


def action(row):
    issues = set(row["public_issues"].split("|"))
    if all(row["USD_"+tag] for tag in SCENARIOS):
        return 6, "Validate receipts"
    if "BUY_DISABLED_OR_UNKNOWN" in issues:
        return 0, "Resolve buy block"
    if issues & {"MPN_MISMATCH", "BRAND_MISMATCH", "OEM_TRACE_MISSING", "AUTOMATED_SMT_UNCONFIRMED"}:
        return 1, "Verify OEM and assembly"
    if not row["public_USD_pool"] or row["hint_gap_A"] is None:
        return 2, "Refresh missing data"
    if row["hint_gap_A"]:
        return 3, "Check Global for A"
    if row["hint_gap_pool"] or row["hint_gap_separate"]:
        return 4, "Check Global for both lots"
    return 5, "Confirm JLC terms"


def queue(folder, summary):
    pub, offers = {}, defaultdict(list)
    for r in records(folder/"report.csv", ["route", "mpn", "maker"]):
        key = (r["maker"], r["mpn"])
        if r["route"] == "PUBLIC":
            require(key not in pub, "duplicate public row")
            pub[key] = r
        elif r["issues"]:
            offers[key].append("/".join((r["route"], r["source_key"], r["issues"])))
    result = []
    for c in records(folder/"choices.csv", ["mpn", "maker"]):
        key = (c["maker"], c["mpn"])
        p = pub.pop(key, None)
        require(p and p["refs"] == c["refs"] and p["issues"] == c["public_issues"], "inconsistent run")
        r = dict(priority=None, action=None, **c, quote_issues="; ".join(offers[key]))
        for field in ("public_lookup", "assembly", "stock_or_public_hint", "observed_UTC", "noBuyReason"):
            r[field] = p[field]
        for tag in ("A", "B", *SCENARIOS):
            diff = p["balance_"+tag]
            r["hint_gap_"+tag] = max(0, -int(diff)) if diff else None
            r["public_buy_"+tag] = p["buy_"+tag]
            r["public_USD_"+tag] = p["USD_"+tag]
        for tag in SCENARIOS:
            r["public_board_USD_"+tag] = per_board(p["USD_"+tag])
            r["conditional_board_USD_"+tag] = per_board(c["USD_"+tag])
        r["priority"], r["action"] = action(r)
        result.append(r)
    require(not pub and len(result) == summary["lines"] > 0, "incomplete run")
    return sorted(result, key=lambda r: (r["priority"], -(r["public_board_USD_pool"] or 0), r["mpn"]))


def summary_at(folder):
    return json.loads((folder/"summary.json").read_text(encoding="utf-8"))


def totals(summary, group):
    return [per_board(summary[group+"_estimates"]["USD_"+s]["total"]) for s in SCENARIOS]


def brief(folder, previous=None):
    info = summary_at(folder)
    rows = queue(folder, info)
    sep, pool = totals(info, "public")
    counts = [info["conditional_estimates"]["USD_"+s]["priced"] for s in SCENARIOS]
    priced = "/".join(map(usd, totals(info, "conditional")))
    gaps = [sum(bool(r["hint_gap_"+t]) for r in rows) for t in ("A", "pool", "separate")]
    unknown = sum(r["hint_gap_A"] is None for r in rows)
    lines = [
        f"HOLD {info['as_of_UTC']} | {len(rows)} lines | 25+25 | components per board, separate/pooled",
        f"Public incl. blocked/historical {usd(sep)}/{usd(pool)} | conditional {priced} ({counts[0]}/{counts[1]} lines)",
        f"Public hint short A/pool/separate {gaps[0]}/{gaps[1]}/{gaps[2]} | A unknown {unknown} | no quote {info['unquoted']}",
    ]
    if previous:
        old = totals(summary_at(previous), "public")
        delta = [usd(x-y if None not in (x, y) else None) for x, y in zip((sep, pool), old)]
        lines.append("Public change per board " + "/".join(delta))
    def label(r):
        return r["mpn"]+" "+usd(r["public_board_USD_pool"])
    top = sorted((r for r in rows if r["public_board_USD_pool"] is not None),
                 key=lambda r: -r["public_board_USD_pool"])[:3]
    lines.append("Highest public pooled spend per board | " + (", ".join(map(label, top)) or "unknown"))
    for r in rows[:5]:
        gap = r["hint_gap_A"]
        lines.append(f"{r['action']} | {r['refs'].split()[0]} {label(r)} | A gap {gap if gap is not None else '?'}")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        target = Path(tmp)/"queue.csv"
        write(target, rows)
        os.replace(target, folder/"queue.csv")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    print(brief(args.folder, args.previous))
