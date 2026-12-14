"""Synthetic quote tests. No prices from this fixture are supplier data."""
import csv
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from landed import calculate, digest, E6, ROOT, CHARGES, Decimal


class Margin(unittest.TestCase):
    def setUp(self):
        scratch=TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder=Path(scratch.name)
        proof=self.folder/'test.txt'
        proof.write_text('synthetic fixture')
        self.revision=ROOT/'E8'
        costs=dict(proof_path=proof.name,proof_sha256=digest(proof),supplier='test',
                   quoted_on='2026-12-01',expires='2026-12-20')
        pcb=digest(self.revision/'cad/GR86_Rev1.kicad_pcb')
        self.lot=dict(**costs,lot_id='test',pcb=pcb,units=25,good_units=23,
                      price_USD='125',warranty_per_good_USD='5',target_margin_fraction='0.25',
                      charges={k:dict(**costs,USD='20') for k in CHARGES})
        with (E6/'forms/material.csv').open() as stream:
            self.rows=list(csv.DictReader(stream))
        for r in self.rows:
            r.update(**costs,pcb=pcb,disposition='PASS',reviewer='test',lot_trace='test',
                     lead_days=4,feeder_loss=1,MOQ=5,allocated=10000,
                     unit_USD='0.1',confirmed_mpn=r['mpn'])

    def evaluate(self,revision=None):
        (self.folder/'lot.json').write_text(json.dumps(self.lot))
        with (self.folder/'material.csv').open('w',newline='') as f:
            out=csv.DictWriter(f,fieldnames=self.rows[0])
            out.writeheader()
            out.writerows(self.rows)
        return calculate(self.folder,revision or self.revision,date(2026,12,13))

    def test_margin(self):
        amount=sum(int(r['net_25'])+1 for r in self.rows)*Decimal('.1')
        net=120-(amount+20*len(CHARGES))/23
        result=self.evaluate()
        self.assertEqual(result['after_warranty_USD'], net)
        self.assertEqual(result['margin_fraction'],net/125)
        self.assertTrue(result['target_met'])
        self.lot['price_USD']='1'
        self.assertFalse(self.evaluate()['target_met'])

    def test_article(self):
        self.lot.update(units=1,good_units=1)
        self.assertEqual(self.evaluate()['stage'],'article')

    def test_missing_charge(self):
        del self.lot['charges']['owner_parts_and_labor']
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_material_rejections(self):
        original=self.rows[0].copy()
        for key,bad in [('expires','2026-12-12'),('quoted_on','2026-12-15'),
                        ('proof_sha256','00'*32),('confirmed_mpn','replacement'),
                        ('allocated',original['net_25']),('unit_USD','NaN')]:
            self.rows[0]=dict(original,**{key:bad})
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.evaluate()

    def test_other_revision(self):
        with self.assertRaises(ValueError):
            self.evaluate(E6)

    def test_missing_yield(self):
        self.lot['good_units']=0
        with self.assertRaises(ValueError):
            self.evaluate()


if __name__=='__main__':
    unittest.main()

