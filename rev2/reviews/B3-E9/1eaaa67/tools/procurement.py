#!/usr/bin/env python3
"""Offline two-setup JLC component price comparison. No order actions.

Run from the repository root with --out pointing to a new directory. Public
prices reproduce the engineering stress estimate, including unavailable parts.
A partial public export leaves missing rows unpriced. Supply --quotes with one
row per exact maker, MPN, route and SKU. Dates are inclusive YYYY-MM-DD UTC.
price_USD contains inclusive quantity bands "1:24:1.2|25:49:1.0|50:-1:0.9"
in USD per piece. A firm price at 50 only is "50:50:0.9". Use 0 for an
explicitly zero loss or setup floor. Blank means unknown. Stock and orderable
are independent aggregate piece balances. allocation_A and allocation_B are
distinct reserved piece quantities for each setup. Approval fields use YES.
The optional mode is POOLED, SEPARATE or BOTH (default). Submit two rows for
one SKU if terms differ between scenarios. Use the three exception flags from
the factory response to document a resolved buy block, OEM trace and automated
SMT approval when the public row raises the corresponding exception.

Only complete in-date JLC terms with matching SKU, sufficient orderable stock,
approval flags and allocation counts enter the conditional cost comparison.
ALTERNATE is a third-party price lead for the same MPN only. Use an evidence
reference per quote. This tool cannot authenticate receipts or reserve parts.
Apply the candidate's factory intake validation separately for date codes,
allocation IDs, actual purchase and build dates, shelf life and landed prices.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

FACTORY = Path("rev2/qualification/E920/factory")
QUOTE = ("maker mpn route source_key observed_UTC valid_until stock moq multiple loss_A loss_B "
         "price_USD evidence intake_approved assembly_approved allocation_A allocation_B "
         "month6_approved setup_min_A setup_min_B storage_loss orderable mode buy_status_resolved OEM_trace automated_SMT").split()
ROUTES = {"JLC_INVENTORY", "JLC_PREORDER", "JLC_GLOBAL", "ALTERNATE"}
# Same bounded public-label exceptions as E920/factory/catalogue.py.
MOLEX = {"0430450402", "0430450602", "0430450802", "0430451202"}
BRAND = {
    "Würth Elektronik": "Wurth Elektronik", "Vishay": "Vishay Intertech",
    "Murata": "Murata Electronics", "KOA Speer": "KOA Speer Elec", "Samwha": "Samwha Capacitor",
    "ROHM": "ROHM Semicon", "Stackpole Electronics": "SEI(Stackpole Elec)",
    "Analog Devices / Maxim Integrated": "Analog Devices Inc./Maxim Integrated",
    "Viking": "Viking Tech", "Espressif": "Espressif Systems", "Vishay Dale Thin Film": "Vishay Intertech",
    "Resistor.Today": "RESI", "Hirose": "HRS(Hirose)",
}
PUBLIC = ("observed_UTC code listed_mpn brand package process isBuyComponent noBuyReason "
          "preMinPurchaseNum canPresaleNumber leastPatchNumber lossNumber price_USD source page_sha256").split()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def records(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        headers = reader.fieldnames or []
        require(len(headers) == len(set(headers)) and set(fields) <= set(headers),
                f"{path} has duplicate or missing columns {sorted(set(fields)-set(headers))}")
        for row in reader:
            require(None not in row and None not in row.values(), f"{path} malformed line {reader.line_num}")
            yield row


def write(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def qty(value):
    require(re.fullmatch(r"[0-9]{1,12}", value), f"invalid quantity {value!r}")
    return int(value)


def dated(s):
    d = date.fromisoformat(s)
    require(s == d.isoformat(), f"expected YYYY-MM-DD, got {s}")
    return d


def tiers(s):
    result = []
    for item in s.split("|") if s else []:
        lo, hi, value = item.split(":")
        lo, hi = qty(lo), qty(hi) if hi != "-1" else None
        require(re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,12})?", value), f"bad price {value}")
        price = Decimal(value)
        require(price > 0 and lo > 0 and (hi is None or hi >= lo), f"bad tier {item}")
        require(not result or (result[-1][1] is not None and result[-1][1] < lo),
                f"overlapping or unordered tiers {s}")
        result.append((lo, hi, price))
    return result


def cost(schedule, units):
    if units is not None:
        for low, high, rate in schedule:
            if low <= units and (high is None or units <= high):
                return units * rate
    return None


def packed(units, minimum, multiple):
    require(multiple > 0, "pack multiple must be positive")
    return (max(units, minimum) + multiple - 1) // multiple * multiple


def demand(lots, intake):
    by_mpn = {}
    refs = set()
    for row in records(lots, ("maker mpn refs assembly catalog_lead per_start A_net B_net pool_net "
                              "A_floor B_floor pool_floor historical_setup_floor historical_loss_each").split()):
        ids = row["refs"].split()
        mpn = row["mpn"]
        require(mpn and row["maker"] and mpn not in by_mpn, f"invalid or duplicate MPN {mpn}")
        require(row["assembly"] in {"FACTORY_SMT", "FACTORY_THT"} and ids and
                len(set(ids)) == len(ids) and refs.isdisjoint(ids) and "U401" not in ids,
                f"ambiguous factory references {ids}")
        refs.update(ids)
        n = 25 * len(ids)
        require(qty(row["per_start"]) == len(ids) and qty(row["A_net"]) == qty(row["B_net"]) == n
                and qty(row["pool_net"]) == 2*n, f"two-setup demand mismatch {mpn}")
        by_mpn[mpn] = row
    seen = set()
    for r in records(intake, "maker mpn refs CAD_code public_lookup net_each net_annual exact_Global_key".split()):
        row = by_mpn.pop(r["mpn"], None)
        code = r["public_lookup"]
        require(row and row["refs"] == r["refs"] and row["maker"] == r["maker"]
                and r["CAD_code"] == row["catalog_lead"] and (not r["CAD_code"] or r["CAD_code"] == code)
                and r["net_each"] == row["A_net"] and r["net_annual"] == row["pool_net"],
                f"stale intake or duplicate identity {r['mpn']}")
        require(not code or (re.fullmatch(r"C[1-9][0-9]+", code) and code not in seen), f"bad lookup {code}")
        seen.add(code)
        yield dict(row, lookup=code, lead=r["exact_Global_key"])
    require(not by_mpn, f"missing intake lines {list(by_mpn)}")


def line(part, route, key, raw, buys, stock, schedule, flags):
    a, b, pool = buys
    net = qty(part["A_net"])
    ans = dict(maker=part["maker"], mpn=part["mpn"], refs=part["refs"], assembly=part["assembly"],
               public_lookup=part["lookup"], route=route, source_key=key, observed_UTC=raw.get("observed_UTC"),
               valid_until=raw.get("valid_until"), evidence=raw.get("evidence") or raw.get("source"),
               page_sha256=raw.get("page_sha256"), stock_or_public_hint=stock, orderable=raw.get("orderable"),
               net_each=net, net_each_USD=cost(schedule, net), net_annual_USD=cost(schedule, 2*net))
    for tag, count in (("A", a), ("B", b), ("pool", pool)):
        ans["buy_"+tag] = count
        ans["USD_"+tag] = cost(schedule, count)
    ans["buy_separate"] = None if a is None or b is None else a+b
    ans["USD_separate"] = None if None in (ans["USD_A"], ans["USD_B"]) else ans["USD_A"] + ans["USD_B"]
    for tag, mult in (("A", 1), ("B", 1), ("separate", 2), ("pool", 2)):
        count = ans["buy_"+tag]
        ans["excess_"+tag] = None if count is None else count-net*mult
        ans["balance_"+tag] = None if stock is None or count is None else stock-count
    for field in QUOTE[7:]:
        if field not in ("price_USD", "evidence", "orderable", "mode"):
            ans[field] = raw.get(field)
    ans.update(mode=raw.get("mode") or "BOTH", price_USD=raw.get("price_USD"),
               package=raw.get("package"), process=raw.get("process"), noBuyReason=raw.get("noBuyReason"),
               observed_brand=raw.get("brand"), observed_mpn=raw.get("listed_mpn"))
    ans["issues"] = "|".join(flags)
    ans["status"] = "HOLD"
    return ans


def public_line(part, r, asof):
    flags = ["PUBLIC_ONLY"]
    code = part["lookup"]
    def missing():
        return line(part, "PUBLIC", code, r or {}, (None, None, None), None, [], flags)
    if not r:
        flags.append("NO_CAPTURE")
        return missing()
    if not r["observed_UTC"] or not re.fullmatch(r"[a-f0-9]{64}", r["page_sha256"]) or (
            r["page_sha256"] == "0"*64 or
            r["source"] != "https://jlcpcb.com/partdetail/"+code):
        flags.append("NO_PROVENANCE")
        return missing()
    observed = dated(r["observed_UTC"])
    require(observed <= asof, f"future public capture {code}")
    if observed < asof:
        flags.append("HISTORICAL")
    mpn, maker = part["mpn"], part["maker"]
    if r["listed_mpn"] != mpn:
        if mpn in MOLEX and maker == "MOLEX" and r["listed_mpn"] == mpn[1:]:
            flags.append("MOLEX_ZERO_CHECK_PLATING")
        else:
            flags.append("MPN_MISMATCH")
            return missing()
    if r["brand"].casefold() != maker.casefold():
        if r["brand"].casefold() == BRAND.get(maker, maker).casefold():
            flags.append("BRAND_ALIAS")
        elif (mpn, maker, code, r["brand"]) == ("TCJB476M010R0070", "KYOCERA AVX", "C308912", "--"):
            flags.append("OEM_TRACE_MISSING")
        else:
            flags.append("BRAND_MISMATCH")
            return missing()
    if not part["catalog_lead"]:
        flags.append("CAD_CODE_UNCONFIRMED")
    if r["isBuyComponent"] != "1" or r["noBuyReason"]:
        flags.append("BUY_DISABLED_OR_UNKNOWN")
    if not r["package"]:
        flags.append("PACKAGE_UNKNOWN")
    if part["assembly"] == "FACTORY_SMT" and r["process"] != "smtWeld":
        flags.append("AUTOMATED_SMT_UNCONFIRMED")
    if part["assembly"] == "FACTORY_THT":
        flags.append("FACTORY_THT_REVIEW")
    stock = qty(r["canPresaleNumber"]) if r["canPresaleNumber"] else None
    if stock is None:
        flags.append("NO_HINT")
    nums = ["preMinPurchaseNum", "leastPatchNumber", "lossNumber"]
    buys = (None, None, None)
    if all(r[k] for k in nums):
        moq, floor, loss = (qty(r[k]) for k in nums)
        use = max(qty(part["A_net"]) + max(loss, qty(part["historical_loss_each"] or "0")),
                  floor, qty(part["historical_setup_floor"] or "0"))
        buys = (max(use, moq, qty(part["A_floor"])), max(use, moq, qty(part["B_floor"])),
                max(2*use, moq, qty(part["pool_floor"])))
        for label, count in zip(("A", "SEPARATE", "POOL"), (buys[0], buys[0]+buys[1], buys[2])):
            if stock is not None and stock < count:
                flags.append("HINT_SHORT_"+label)
    else:
        flags.append("QUANTITY_UNKNOWN")
    schedule = tiers(r["price_USD"])
    if not all(cost(schedule, q) for q in buys):
        flags.append("PRICE_INCOMPLETE")
    return line(part, "PUBLIC", code, r, buys, stock, schedule, flags)


def quote_line(part, r, asof, public_issues):
    route = {"GLOBAL": "JLC_GLOBAL"}.get(r["route"], r["route"])
    key = r["source_key"]
    require(route in ROUTES and key.strip() == key and key, f"missing quote route or SKU for {part['mpn']}")
    if route in {"JLC_INVENTORY", "JLC_PREORDER"}:
        require(key == part["lookup"], f"wrong C number {key}")
    flags = []
    mode = r.get("mode") or "BOTH"
    require(mode in {"BOTH", "SEPARATE", "POOLED"}, "invalid mode")
    for issue, field in (("BUY_DISABLED_OR_UNKNOWN", "buy_status_resolved"),
                         ("AUTOMATED_SMT_UNCONFIRMED", "automated_SMT"),
                         ("OEM_TRACE_MISSING", "OEM_trace"), ("MOLEX_ZERO_CHECK_PLATING", "OEM_trace")):
        if issue in public_issues and r.get(field) != "YES":
            flags.append("UNRESOLVED_"+issue)
    if route in {"JLC_INVENTORY", "JLC_PREORDER"} and any(
            i in public_issues for i in ("BRAND_MISMATCH", "MPN_MISMATCH")):
        flags.append("CONFLICTING_C_NUMBER")
    if route == "ALTERNATE":
        flags.append("PRICE_LEAD_ONLY")
    if not r["observed_UTC"] or not r["valid_until"]:
        flags.append("UNDATED")
    elif not dated(r["observed_UTC"]) <= asof <= dated(r["valid_until"]):
        flags.append("OUT_OF_DATE")
    if not r["evidence"].strip():
        flags.append("NO_EVIDENCE")
    for k in ("intake_approved", "assembly_approved", "month6_approved"):
        if r[k] != "YES":
            flags.append(k.upper()+"_MISSING")
    values = {k: qty(r[k]) if r.get(k) else None for k in (
        "moq", "multiple", "loss_A", "loss_B", "setup_min_A", "setup_min_B", "storage_loss",
        "stock", "orderable", "allocation_A", "allocation_B")}
    if any(n is None for n in values.values()):
        flags.append("TERMS_INCOMPLETE")
    stock, orderable = values["stock"], values["orderable"]
    if stock is not None and orderable is not None:
        require(orderable <= stock, "orderable exceeds stock")
    if any(values[k] is None for k in ("storage_loss", "setup_min_A", "setup_min_B")):
        flags.append("ESTIMATE_ZERO_MISSING_FLOORS_OR_STORAGE")
    demand = []
    for tag in "AB":
        loss, floor = values["loss_"+tag], values["setup_min_"+tag]
        need = None if loss is None else max(qty(part[tag+"_net"])+loss, floor or 0)
        if tag == "B" and need is not None:
            need += values["storage_loss"] or 0
        demand.append(need)
    def buy(count):
        if None not in (count, values["moq"], values["multiple"]):
            return packed(count, values["moq"], values["multiple"])
    buys = (buy(demand[0]), buy(demand[1]), buy(sum(demand)) if None not in demand else None)
    row = line(part, route, key, r, buys, stock, tiers(r["price_USD"]), flags)
    extra = []
    for scenario in ("separate", "pool"):
        issues = []
        if mode not in {"BOTH", "SEPARATE" if scenario == "separate" else "POOLED"}:
            issues.append("MODE_NOT_QUOTED")
            row["USD_"+scenario] = None
            if scenario == "separate":
                row["USD_A"] = row["USD_B"] = None
        count = row["buy_"+scenario]
        if row["USD_"+scenario] is None:
            issues.append("NO_PRICE")
        if count is None or stock is None or orderable is None or min(stock, orderable) < count:
            issues.append("INSUFFICIENT_OR_UNKNOWN")
        a, b = values["allocation_A"], values["allocation_B"]
        minima = buys[:2] if scenario == "separate" else demand
        if (None in (a, b, count, *minima) or a < minima[0] or b < minima[1] or a+b != count):
            issues.append("ALLOCATION")
        row[scenario+"_comparison"] = "EXCLUDED" if flags or issues else "CONDITIONAL"
        extra.extend(scenario.upper()+"_"+issue for issue in issues)
    row["issues"] = "|".join(flags + extra)
    return row


def aggregate(lines, field):
    items = [r[field] for r in lines if r[field] is not None]
    return {"priced": len(items), "subtotal": sum(items) if items else None,
            "total": sum(items) if len(items) == len(lines) else None}


def compare(lots, intake, public, quotes, asof, out):
    parts = {r["mpn"]: r for r in demand(lots, intake)}
    require(parts, "empty factory list")
    lookups = {p["lookup"]: p["mpn"] for p in parts.values() if p["lookup"]}
    pages = {}
    for r in records(public, PUBLIC):
        key = r["code"]
        require(key in lookups and key not in pages, f"unknown or duplicate public row {key}")
        pages[key] = r
    priced = {m: public_line(p, pages.get(p["lookup"]), asof) for m, p in parts.items()}
    offers = defaultdict(list)
    sku_owner = {}
    seen = set()
    if quotes:
        for r in records(quotes, QUOTE[:18]):
            if not any(r.get(k) for k in QUOTE[2:]):
                continue
            m = r["mpn"]
            require(m in parts and r["maker"] == parts[m]["maker"], f"quote identity mismatch {m}")
            item = quote_line(parts[m], r, asof, priced[m]["issues"])
            k = item["source_key"]
            require(lookups.get(k, m) == m and sku_owner.setdefault(k, m) == m,
                    f"SKU mapped to wrong part {k}")
            for mode in (("SEPARATE", "POOLED") if item["mode"] == "BOTH" else (item["mode"],)):
                index = (item["route"], k, mode)
                require(index not in seen, f"duplicate quote {index}")
                seen.add(index)
            offers[m].append(item)
    lines, report, choices, templates = [], [], [], []
    for m, p in parts.items():
        pub = priced[m]
        lines.append(pub)
        pub.update(separate_comparison="EXCLUDED", pool_comparison="EXCLUDED")
        report.append(pub)
        report.extend(offers[m])
        row = dict(maker=p["maker"], mpn=m, refs=p["refs"], public_issues=pub["issues"],
                   Global_search_only=p["lead"], quote_rows=len(offers[m]), status="HOLD")
        for tag in ("separate", "pool"):
            key = "USD_"+tag
            valid = [r for r in offers[m] if r[tag+"_comparison"] == "CONDITIONAL"]
            best = min(valid, key=lambda r: (r[key], r["route"], r["source_key"]), default={})
            row[key] = best.get(key)
            row[tag+"_route"] = best.get("route")
            row[tag+"_SKU"] = best.get("source_key")
            row[tag+"_vs_public_USD"] = (best[key]-pub[key]) if best and pub[key] is not None else None
        choices.append(row)
        templates.append({k: p[k] if k in ("maker", "mpn") else "" for k in QUOTE})
    summary = {
        "status": "HOLD", "as_of_UTC": asof.isoformat(), "lines": len(lines),
        "net_each": sum(r["net_each"] for r in lines),
        "public_dates": sorted({r["observed_UTC"] for r in lines if r["observed_UTC"]}),
        "public_zero_hint": sum(r["stock_or_public_hint"] == 0 for r in lines),
        "public_issues": Counter(flag for r in lines for flag in r["issues"].split("|")),
        "public_estimates": {k: aggregate(lines, k) for k in
            ("net_each_USD", "net_annual_USD", "buy_A", "buy_B", "buy_separate", "buy_pool",
             "USD_A", "USD_B", "USD_separate", "USD_pool")},
        "quote_rows": Counter(r["route"] for group in offers.values() for r in group),
        "unquoted": sum(not r["quote_rows"] for r in choices),
        "conditional_estimates": {k: aggregate(choices, k) for k in ("USD_separate", "USD_pool")},
        "basis": "USD components only. Public totals include blocked and historical list prices. "
                 "No actual inventory, landed cost, storage or release is proven. Validate formal receipts separately.",
        "input_sha256": {label: hashlib.sha256(path.read_bytes()).hexdigest() for label, path in
                         (("lots", lots), ("intake", intake), ("public", public), ("quotes", quotes)) if path},
    }
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), "use a fresh output directory")
    write(out/"report.csv", report)
    write(out/"choices.csv", choices)
    write(out/"quotes-template.csv", templates)
    (out/"summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True, default=str)+"\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--factory", type=Path, default=FACTORY)
    for name in ("lots", "intake", "public", "quotes"):
        parser.add_argument("--"+name, type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--as-of", default=datetime.now(timezone.utc).date().isoformat())
    args = parser.parse_args()

    def latest(name):
        files = sorted(p for p in args.factory.glob(name+"-*-HOLD.csv")
                       if re.fullmatch(name+r"-[0-9]{8}-HOLD.csv", p.name))
        require(files, "missing "+name+" snapshot")
        return files[-1]

    try:
        result = compare(args.lots or args.factory/"lots-HOLD.csv", args.intake or latest("intake"),
                         args.public or latest("public"), args.quotes, dated(args.as_of), args.out)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
