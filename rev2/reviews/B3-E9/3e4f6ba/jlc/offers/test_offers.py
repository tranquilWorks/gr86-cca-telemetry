import csv
from io import StringIO
import unittest
from reconcile import load, evaluate, keyed, expand, CAP, TDK


class Evidence(unittest.TestCase):
    def setUp(self):
        self.lib, self.gs = load()

    def test_populations_and_routes(self):
        files, sums = evaluate(self.lib, self.gs)
        data = lambda name: list(csv.DictReader(StringIO(files[name])))
        a = expand(data("one-owner-BOM-HOLD.csv"))
        b = expand(data("two-owner-BOM-HOLD.csv"))
        self.assertEqual(a.pop("C407")["MPN"], CAP)
        self.assertEqual(a, b)
        self.assertEqual(len(b), 365)
        routes = keyed(data("schedule-HOLD.csv"))
        self.assertEqual(routes[TDK]["compare_first"], "Preorder")
        self.assertEqual(routes["RT0603BRD0736K5L"]["plan25x2"], "82")
        self.assertEqual(routes["CPF0603B14R3E1"]["buy_qty"], "81")
        self.assertEqual(routes["DMG2302UKQ-7"]["plan25x2"], "116")
        self.assertEqual(sum(r["screened"] == "2026-12-16" for r in routes.values()), 132)
        self.assertEqual({r["status"] for r in routes.values()}, {"HOLD"})

    def test_short_by_one(self):
        self.gs["LTC4367HMS8#TRPBF"]["stock"] = "99"
        with self.assertRaisesRegex(ValueError, "global quantity"):
            evaluate(self.lib, self.gs)

    def test_public_stock_is_not_orderable_stock(self):
        self.lib["0430451202"]["orderable_now"] = "49"
        with self.assertRaisesRegex(ValueError, "orderable balance"):
            evaluate(self.lib, self.gs)

    def test_preorder_moq(self):
        self.lib["CPF0603B14R3E1"]["qty_priced"] = "58"
        with self.assertRaisesRegex(ValueError, "preorder quantity"):
            evaluate(self.lib, self.gs)

    def test_lost_allowance(self):
        self.gs["RT0603BRD07267KL"]["qty_priced"] = "66"
        with self.assertRaisesRegex(ValueError, "global quantity"):
            evaluate(self.lib, self.gs)

    def test_missing_gnss_cap(self):
        del self.gs[CAP]
        with self.assertRaisesRegex(ValueError, "10 global matches"):
            evaluate(self.lib, self.gs)

    def test_different_code(self):
        self.lib[TDK]["code"] = "C1"
        with self.assertRaisesRegex(ValueError, "identity"):
            evaluate(self.lib, self.gs)


if __name__ == "__main__":
    unittest.main()
