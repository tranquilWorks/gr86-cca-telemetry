"""Reconcile the 17 December supplier observations with both E9.11 review populations."""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import argparse
import sys

D = Path(__file__).resolve().parent
P = D.parent
sys.path.insert(0, str(P))
from plan import E9, expand, read_csv, encode, require, outputs

RESTORE = {"L151", "J1201", "R165", "U1102"}
ALTERNATE_ONLY = {"RT1206BRC07590KL", "RT0603BRB0714R3L", "PTFR0603B11K8N9"}
TDK = "CGA6M1X7S1A336M200AC"
CAP = "FMR0H104ZF"


def keyed(rows):
    idx = {x["mpn"]: x for x in rows}
    require(len(rows) == len(idx) and "" not in idx, "MPN key")
    return idx


def load():
    return keyed(read_csv(D / "library.csv")), keyed(read_csv(D / "global.csv"))


def costs(lib, gs):
    choices = {}
    if lib.get("mode") == "preorder":
        choices["Preorder"] = Decimal(lib["display_usd"])
    if gs:
        choices["Global"] = Decimal(gs["extended_usd"]) + Decimal(gs["shown_extra_usd"])
    require(all(p > 0 for p in choices.values()), "price")
    return choices


def get_parts(one, original):
    result = []
    for row in one:
        sites = row["Designator"].split(",")
        if RESTORE.intersection(sites):
            require(len(sites) == 1 and original[sites[0]]["Designator"] == sites[0], "restore grouping")
            row = original[sites[0]]
        result.append(row)
    byref = expand(result)
    require(set(byref) == set(original) and len(original) == 366, "population")
    require(all(byref[r]["Footprint"] == original[r]["Footprint"] for r in original), "footprint")
    edits = [r for r in original if byref[r]["MPN"] != original[r]["MPN"]]
    require(len(edits) == 29 and len({byref[r]["MPN"] for r in edits}) == 22, "changes")
    return result


def evaluate(lib, gs):
    for name, expected in outputs().items():
        require((P / name).read_bytes() == expected.encode(), "stale input " + name)
    original = expand(read_csv(E9 / "assembly/BOM.csv"))
    before = keyed(read_csv(P / "routing.csv"))
    watch = set(keyed(read_csv(P / "lookup.csv")))
    require(set(gs) & watch == watch - {TDK}, "expected 10 global matches")
    require(len(gs) == 14 and len(lib) == 24, "coverage")
    require(set(gs) - set(lib) == {"CPF1206B590KE1", CAP}, "missing library records")
    group = defaultdict(list)
    bom = get_parts(read_csv(P / "one-owner/BOM-HOLD.csv"), original)
    index = expand(bom)
    for site, row in index.items():
        group[row["MPN"]].append(site)
    require(len(group) == 155 and set(gs) <= set(group), "matching")
    require(set(lib) - set(group) == ALTERNATE_ONLY, "incumbents")
    for m in ALTERNATE_ONLY:
        old = [r for r in original.values() if r["MPN"] == m]
        require(len(old) == 1 and old[0]["LCSC Part #"] == lib[m]["code"], "original code")
        x = lib[m]
        require(int(x["qty_priced"]) >= max(int(x["minimum"]), 2*max(25+int(x["loss_25"]), int(x["assembly_min"]))), "incumbent quantity")
    schedule = []
    sums = Counter()
    for m, sites in sorted(group.items()):
        a, b = lib.get(m, {}), gs.get(m, {})
        code = index[sites[0]]["LCSC Part #"]
        require(all(index[r]["LCSC Part #"] == code for r in sites), "inconsistent codes")
        n = len(sites)*25
        loss = minimum = lot = annual = price = buy = ""
        if a:
            require(a["code"] == code, "identity " + m)
            require(a["mode"] in {"preorder", "library"}, "source mode")
            require(0 <= int(a["orderable_now"] or 0) <= int(a["stock"]), "reservation limit " + m)
        if a or b:
            loss = max(int(a.get("loss_25", 0)), int(b.get("est_loss", 0)))
            minimum = max(int(a.get("assembly_min", 0)), int(b.get("assembly_min", 0)))
            lot = max(n + loss, minimum)
            annual = 2 * lot
            require(loss >= 0 and minimum >= 0, "allowance")
            if b:
                require(int(b["stock"]) >= int(b["qty_priced"]) >= max(annual, int(b["moq"])), "global quantity " + m)
            if a.get("mode") == "preorder":
                require(int(a["qty_priced"]) >= max(annual, int(a["minimum"])), "preorder quantity " + m)
            if a.get("mode") == "library":
                require(int(a["orderable_now"]) >= annual, "orderable balance " + m)
                route = "Library"
                buy = annual
            else:
                c = costs(a, b)
                route = min(c, key=c.get)
                buy = (b if route == "Global" else a)["qty_priced"]
                price = c[route]
                if m in watch:
                    sums["global_first"] += c.get("Global", c.get("Preorder"))
                    sums["lower"] += price
                    sums["pieces"] += annual
                    sums["inc_moq"] += int(buy)
            date = "2026-12-17"
        else:
            prior = before[m]
            require(code and prior["jlc_code"] == code and int(prior["public_stock"]) >= n*2, "prior code " + m)
            require(set(prior["refs"].split()) == set(sites), "prior sites " + m)
            date, route = "2026-12-16", "Recheck library"
        schedule.append(dict(mpn=m, refs=" ".join(sorted(sites)), code=code, screened=date,
                             group="shortlist" if m in watch else "original restored" if RESTORE.intersection(sites) else "other",
                             net25=n, loss25=loss, minimum_assembly=minimum, plan25=lot, plan25x2=annual,
                             stock=a.get("stock", before.get(m, {}).get("public_stock", "")),
                             orderable=a.get("orderable_now", ""), global_offer=b.get("distributor", ""),
                             compare_first=route, buy_qty=buy, estimate_usd=price, status="HOLD"))
    require(Counter(r["compare_first"] for r in schedule) ==
            {"Recheck library": 132, "Library": 8, "Preorder": 9, "Global": 6}, "review routing changes")
    require(sums == {"global_first": Decimal("2435.61"), "lower": Decimal("1573.20"),
                     "pieces":790, "inc_moq":813}, "review the 11-line rollup")
    files = {"schedule-HOLD.csv":encode(schedule)}
    for name in ["one-owner", "two-owner"]:
        second = name == "two-owner"
        rows = [r for r in bom if not second or r["Designator"] != "C407"]
        refs = set(expand(rows))
        cpl = P / "two-owner/CPL-HOLD.csv" if second else E9 / "assembly/CPL.csv"
        require(refs == set(expand(read_csv(cpl))) and len(refs) == 366 - second, "CPL")
        require(set(original) - refs == ({"C407"} if second else set()), "owner")
        require("U401" not in refs, "GNSS")
        files[name + "-BOM-HOLD.csv"] = encode(rows)
    return files, sums


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    files, amounts = evaluate(*load())
    for name, data in files.items():
        path = D / name
        if args.write:
            path.write_bytes(data.encode())
        require(path.read_bytes() == data.encode(), "out of date " + name)
    print("HOLD | 11 lines only | amounts in USD", dict(amounts))
