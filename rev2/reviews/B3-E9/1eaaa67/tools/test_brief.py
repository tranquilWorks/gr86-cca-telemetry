"""Exercise the local ranking on the frozen public tables and a missing page."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import brief
import procurement as p
from test_procurement import LOTS, INTAKE, PUBLIC, DAY, read, offer


class TestBrief(unittest.TestCase):
    def test_rank(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            p.compare(LOTS, INTAKE, PUBLIC, None, DAY, d/"base")
            text = brief.brief(d/"base", d/"base")
            self.assertLessEqual(len(text.splitlines()), 10)
            for token in ("$256.67/$220.79", "76/79/81", "$0.00/$0.00", "L121"):
                self.assertIn(token, text)
            rows = read(d/"base/queue.csv")
            self.assertEqual(len(rows), 217)
            self.assertEqual(rows[0]["mpn"], "7443551221")
            self.assertIn("732-2183-1-ND", rows[0]["Global_search_only"])

    def test_missing_and_offers(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            pages = read(PUBLIC)
            p.write(d/"pages", pages[1:])
            p.write(d/"terms", [offer()])
            p.compare(LOTS, INTAKE, d/"pages", d/"terms", DAY, d/"partial")
            text = brief.brief(d/"partial")
            self.assertIn("unknown/unknown", text)
            rows = read(d/"partial/queue.csv")
            missing = next(r for r in rows if r["public_lookup"] == pages[0]["code"])
            self.assertEqual(missing["hint_gap_A"], "")
            self.assertEqual(missing["public_board_USD_pool"], "")
            self.assertTrue(any(r["pool_SKU"] == "synthetic-SKU" for r in rows))


if __name__ == "__main__":
    unittest.main()
