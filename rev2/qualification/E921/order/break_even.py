"""Rank JLC Global requests using exact distributor search leads, never bids."""

from decimal import Decimal as D
from pathlib import Path
import sys
from urllib.parse import urlparse
from pilot import index, save, require

HERE = Path(__file__).resolve().parent


def unit_price(item, q):
    tiers = [p.split(":") for p in item["USD_tiers"].split("|")]
    tiers = [(int(n), D(p)) for n, p in tiers]
    require(tiers[0][0] == 1 and 0 < q <= 1000, "index quantity")
    require(
        all(a[0] < b[0] and a[1] >= b[1] > 0 for a, b in zip(tiers, tiers[1:])),
        "index breaks",
    )
    return next(p for n, p in reversed(tiers) if n <= q)


def build():
    product = index(HERE / "indices-20261227.csv", "mpn")
    plan = {
        p: index(HERE / (p + "-HOLD.csv"), "mpn")
        for p in ("pilot2", "pilot5", "lot25", "stored", "mix")
    }
    require(
        len(product) == 30 and len({x["search_key"] for x in product.values()}) == 30,
        "distinct parts",
    )
    costs = []
    for m, indexed in product.items():
        link = urlparse(indexed["source"])
        require(
            link.scheme == "https"
            and link.hostname == "www.digikey.com"
            and not link.query
            and link.path.split("/")[-1].isdigit()
            and (
                link.path.split("/")[-2]
                == m.replace(".", "-").replace("#", "-").replace("+", "-")
                or link.path.split("/")[-3:-1] == [m, indexed["search_key"]]
            ),
            "SKU path " + m,
        )
        require(
            indexed["status"] == "UNQUOTED" and indexed["reviewed_UTC"] == "2026-12-27",
            "No quote conversion",
        )
        for topic in ["pilot2", "pilot5", "lot25", "separate", "stored"]:
            starts = 2 if topic == "separate" else 1
            p = plan["lot25" if starts == 2 else topic][m]
            require(
                p["code"] == indexed["code"]
                and p["refs"] == plan["mix"][m]["refs"]
                and not p["actual_USD"]
                and not p["confirmed_units"],
                "population or order state",
            )
            need = int(p["required"])
            extra = int(p["Global_if_two_short"])
            require(extra == need + 2, "short shipment challenge")
            spot = int(indexed["index_spot_units"])
            # Each separate setup uses its own break. Lack of stock for
            # both orders combined cannot count as a covered comparison.
            sub = starts * need * unit_price(indexed, need)
            buffer = starts * extra * unit_price(indexed, extra)
            tiers = [int(t.split(":")[0]) for t in indexed["USD_tiers"].split("|")]
            upper = max(extra, min(max(tiers), spot // starts))
            charged, units = min(
                (starts * n * unit_price(indexed, n), n)
                for n in [extra, *tiers]
                if extra <= n <= upper
            )
            # Brute force across the usable tiers and force equal-cost
            # ties to keep the smaller buy. Never count a short line.
            assert (charged, units) == min(
                (starts * n * unit_price(indexed, n), n)
                for n in range(extra, upper + 1)
            )
            base = starts * D(p["trial_USD"])
            if topic in ("separate", "stored"):
                base = D(plan["mix"][m]["trial_USD"])
            costs.append(
                dict(
                    mpn=m,
                    refs=p["refs"],
                    plan=topic,
                    starts=starts,
                    search_key=indexed["search_key"],
                    required_each_buy=need,
                    plus2_each_buy=extra,
                    index_spare_after_plus2=spot - starts * extra,
                    indexed_USD=sub,
                    plus2_USD=buffer,
                    trial_each_buy=units,
                    trial_USD=charged,
                    JLC_comparison_USD=base,
                    allowance_USD=base - charged,
                    after30pct_USD=base - D("1.30") * charged,
                    JLC_actual_USD="",
                    reserved="",
                    status="UNQUOTED",
                )
            )
    return costs


def best(rows):
    require(len(rows) in (1, 2), "expected separate and stored or one pilot")
    # Debit two per procurement, reject a short historical balance,
    # and take at most one annual option per exact fitted part.
    useful = [
        r for r in rows if r["index_spare_after_plus2"] >= 0 and r["allowance_USD"] > 0
    ]
    return max(useful, key=lambda r: r["allowance_USD"], default=None)


def check(rows):
    for plans in (["pilot2"], ["pilot5"], ["lot25"], ["separate", "stored"]):
        parts = sorted({r["mpn"] for r in rows})
        options = [
            best([x for x in rows if x["mpn"] == m and x["plan"] in plans])
            for m in parts
        ]
        ranked = sorted([r for r in options if r], key=lambda r: -r["allowance_USD"])
        # Independent aggregation using charge minima. Count no
        # arithmetic upside to blind quotes or partly covered indices.
        for rate in (D(1), D("1.30")):
            totals = sum(
                max(
                    [D(0)]
                    + [
                        r["JLC_comparison_USD"] - rate * r["trial_USD"]
                        for r in rows
                        if r["plan"] in plans
                        and r["mpn"] == m
                        and r["index_spare_after_plus2"] >= 0
                    ]
                )
                for m in parts
            )
            field = "allowance_USD" if rate == 1 else "after30pct_USD"
            assert totals == sum(max(D(0), r[field]) for r in ranked)
            print(plans, rate, len([r for r in ranked if r[field] > 0]), totals)
        if len(plans) > 1:
            assert [r["mpn"] for r in ranked[:3]] == [
                "RNCF0603TKW10K0",
                "PHV-5R4V474-R",
                "WSL1206R1500FEA",
            ]
            assert not any(
                r["mpn"] in {"PHPA1206E1002BST1", "HVCB0603FDD20M0"} for r in ranked
            )
            for row in ranked:
                print(
                    row["mpn"], row["plan"], row["plus2_each_buy"], row["allowance_USD"]
                )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("enable assertions")
    result = build()
    check(result)
    save("break-even-HOLD.csv", result, sys.argv[1:] == ["--write"])
