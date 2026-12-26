"""Offline checks. Run python3 -B path/to/test_procurement.py from the repository root."""
import csv
from datetime import date
from decimal import Decimal as D
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import procurement as p

F = Path(os.getenv("E920_FACTORY", p.FACTORY))
LOTS = F/"lots-HOLD.csv"
INTAKE = F/"intake-20261226-HOLD.csv"
PUBLIC = F/"public-20261226-HOLD.csv"
DAY = date(2026, 12, 26)


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def offer(**changes):
    # Synthetic terms for D122. No reservations.
    q = dict.fromkeys(p.QUOTE, "")
    q.update(maker="Nexperia", mpn="BZT52H-A24-QX", route="JLC_GLOBAL", source_key="synthetic-SKU",
             observed_UTC="2026-12-26", valid_until="2026-12-27", stock="200", orderable="85",
             moq="1", multiple="10", loss_A="2", loss_B="3", setup_min_A="0", setup_min_B="0",
             storage_loss="1", price_USD="1:49:2|50:-1:1.25", evidence="synthetic",
             intake_approved="YES", assembly_approved="YES", month6_approved="YES",
             allocation_A="30", allocation_B="30")
    q.update(changes)
    return q


class TestProcurement(unittest.TestCase):
    def run_report(self, quotes=(), pages=None, day=DAY):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        d = Path(directory.name)
        if quotes:
            p.write(d/"q.csv", quotes)
        if pages is not None:
            p.write(d/"p.csv", pages)
        info = p.compare(LOTS, INTAKE, PUBLIC if pages is None else d/"p.csv",
                         d/"q.csv" if quotes else None, day, d/"out")
        return info, read(d/"out/report.csv"), read(d/"out/choices.csv")

    def test_frozen_population_and_prices(self):
        info, rows, choices = self.run_report()
        self.assertEqual((info["lines"], info["net_each"], info["unquoted"]), (217, 11250, 217))
        self.assertEqual(info["public_zero_hint"], 61)
        flags = info["public_issues"]
        self.assertEqual([flags["HINT_SHORT_"+k] for k in ("A", "SEPARATE", "POOL")], [76, 81, 79])
        self.assertEqual([flags[k] for k in ("BUY_DISABLED_OR_UNKNOWN", "AUTOMATED_SMT_UNCONFIRMED",
                                             "OEM_TRACE_MISSING", "MOLEX_ZERO_CHECK_PLATING")], [1, 3, 1, 4])
        for r, old in zip(rows, read(INTAKE), strict=True):
            self.assertEqual((r["mpn"], r["buy_A"], r["buy_pool"], r["USD_A"], r["USD_pool"]),
                             (old["mpn"], old["per_setup_trial"], old["pool_trial"],
                              old["USD_at_trial"], old["USD_at_pool"]))
        self.assertEqual(info["public_estimates"]["USD_pool"]["total"], D("11039.4516"))
        self.assertEqual(info["public_estimates"]["USD_separate"]["total"], D("12833.3578"))
        self.assertIsNone(info["conditional_estimates"]["USD_pool"]["total"])
        self.assertTrue(all(r["status"] == "HOLD" for r in rows + choices))

    def test_missing_unknown_mismatch(self):
        pages = read(PUBLIC)
        pages[0]["listed_mpn"] += "X"
        pages[1]["brand"] = "Unrelated"
        pages[2]["canPresaleNumber"] = ""
        pages[3]["price_USD"] = ""
        pages[4]["lossNumber"] = ""
        info, rows, _ = self.run_report(pages=pages[:-1], day=date(2026, 12, 27))
        for tag in ("NO_CAPTURE", "HISTORICAL", "MPN_MISMATCH", "BRAND_MISMATCH", "NO_HINT",
                    "QUANTITY_UNKNOWN", "PRICE_INCOMPLETE"):
            self.assertIn(tag, info["public_issues"])
        self.assertFalse(rows[2]["balance_A"])
        self.assertIsNone(info["public_estimates"]["USD_pool"]["total"])

    def test_order_independent(self):
        prior, *_ = self.run_report()
        again, *_ = self.run_report(pages=read(PUBLIC)[::-1])
        self.assertEqual(prior["public_estimates"], again["public_estimates"])

    def test_global_one_sku_per_scenario(self):
        info, rows, choices = self.run_report([offer(), offer(route="JLC_INVENTORY",
            source_key="C7507867", price_USD="1:49:1.8|50:-1:1.6"), offer(route="ALTERNATE", price_USD="1:-1:0.01")])
        row = next(r for r in rows if r["route"] == "JLC_GLOBAL")
        self.assertEqual((row["buy_A"], row["buy_B"], row["buy_pool"]), ("30", "30", "60"))
        self.assertEqual((row["USD_separate"], row["USD_pool"]), ("120", "75.00"))
        best = next(r for r in choices if r["refs"] == "D122")
        self.assertEqual((best["separate_route"], best["pool_route"]), ("JLC_INVENTORY", "JLC_GLOBAL"))
        self.assertEqual(info["conditional_estimates"]["USD_pool"]["subtotal"], D("75"))
        self.assertIsNone(info["conditional_estimates"]["USD_pool"]["total"])

    def test_distinct_allocations(self):
        a = offer(mode="SEPARATE", moq="35", allocation_A="40", allocation_B="40")
        b = offer(mode="POOLED", moq="35", allocation_A="28", allocation_B="32")
        _, _, choices = self.run_report([a, b])
        self.assertEqual((choices[1]["USD_separate"], choices[1]["USD_pool"]), ("160", "75.00"))
        q = offer(moq="35", allocation_A="35", allocation_B="25")
        info, *_ = self.run_report([q])
        self.assertEqual(info["conditional_estimates"]["USD_pool"]["priced"], 0)

    def test_incomplete_approval_price_or_balance(self):
        for changes in (dict(assembly_approved="NO"), dict(intake_approved=""), dict(orderable="59"),
                        dict(storage_loss=""), dict(evidence=""), dict(month6_approved="NO"),
                        dict(valid_until="2026-12-25"), dict(observed_UTC="2026-12-27"),
                        dict(price_USD="61:61:0.99"), dict(stock="", orderable="")):
            with self.subTest(changes=changes):
                info, *_ = self.run_report([offer(**changes)])
                for summary in info["conditional_estimates"].values():
                    self.assertIsNone(summary["subtotal"])

    def test_buy_block_and_manual_conflicts(self):
        base = read(INTAKE)
        blocked = [next(r for r in base if r["refs"] == ref) for ref in ("L121", "D101")]
        offers = [offer(maker=r["maker"], mpn=r["mpn"], source_key=r["public_lookup"],
                        route="JLC_PREORDER") for r in blocked]
        info, *_ = self.run_report(offers)
        self.assertEqual(info["conditional_estimates"]["USD_pool"]["priced"], 0)

    def test_refuse_duplicates_and_wrong_identity(self):
        for q in ([offer(maker="nexperia")], [offer(mpn="BZT52H-A24")], [offer(), offer()],
                  [offer(route="JLC_PREORDER")], [offer(source_key="C1331247")], [offer(multiple="0")]):
            with self.assertRaises(ValueError):
                self.run_report(q)
        with self.assertRaises(ValueError):
            self.run_report(pages=read(PUBLIC) * 2)

    def test_pricing_boundaries(self):
        for value in ("1:9:1|9:20:2", "1:-1:0", "1:-1:NaN", "2:1:1", "1:-1:0.2|2:3:1"):
            with self.assertRaises(ValueError):
                p.tiers(value)
        self.assertIsNone(p.cost(p.tiers("50:50:1.2"), 49))
        self.assertEqual(p.cost(p.tiers("50:50:1.2"), 50), D("60"))


if __name__ == "__main__":
    unittest.main()
