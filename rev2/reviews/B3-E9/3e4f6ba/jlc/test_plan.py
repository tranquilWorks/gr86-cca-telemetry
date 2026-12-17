"""Check both assembly populations and reject departures from the sourcing trial."""
import unittest
import plan


class Trial(unittest.TestCase):
    def setUp(self):
        self.orig = plan.read_csv(plan.E9 / "assembly/BOM.csv")
        self.bom = plan.read_csv(plan.HERE.parent / "BOM-CANDIDATE-HOLD.csv")
        self.inv = {r["mpn"]: r for r in plan.read_csv(plan.HERE / "catalog.csv")}

    def run_trial(self, fallback=False):
        return plan.assemble(self.bom, self.orig, self.inv, fallback)

    def test_populations(self):
        for fallback in (False, True):
            bom, schedule, queue = self.run_trial(fallback)
            idx = plan.expand(bom)
            self.assertEqual(set(plan.expand(self.orig)) - set(idx), {"C407"} if fallback else set())
            self.assertEqual(len(idx), 366 - fallback)
            self.assertEqual(len(schedule) - len(queue), 144)
            self.assertEqual(sum(r["net_25"] for r in queue), 375 - 25 * fallback)
            self.assertEqual({r["status"] for r in schedule}, {"HOLD"})

    def test_third_owner(self):
        self.bom = [b for b in self.bom if b["Designator"] != "F1"]
        with self.assertRaisesRegex(ValueError, "population"):
            self.run_trial(True)

    def test_wrong_code(self):
        self.inv["WSLP0603R0330FEA"]["code"] = "C1"
        with self.assertRaisesRegex(ValueError, "wrong original shunt"):
            self.run_trial()

    def test_too_few(self):
        self.inv["RN73C2A6K34BTDF"]["available"] = "49"
        with self.assertRaisesRegex(ValueError, "refresh plan"):
            self.run_trial()

    def test_missing(self):
        del self.inv["08851.25DR"]
        with self.assertRaisesRegex(ValueError, "missing catalog"):
            self.run_trial()

    def test_mixed_date(self):
        self.inv["08851.25DR"]["screen"] = "2025-01-01"
        with self.assertRaisesRegex(ValueError, "catalog snapshot"):
            self.run_trial()


if __name__ == "__main__":
    unittest.main()
