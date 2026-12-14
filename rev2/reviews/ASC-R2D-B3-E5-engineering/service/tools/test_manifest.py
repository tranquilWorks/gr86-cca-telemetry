import unittest
import test_crank_capture as fixtures
from card_manifest import bind
class Manifest(unittest.TestCase):
    def setUp(self):
        self.fx=fixtures.Crank()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
    def test_segment_rejection(self):
        for name,content in [('00000005.001',b'bad'),('00000003.002',b'bad'),('00000003.000',b'x'),('00000003.gr1',b'x'),('00000004.GR1',b''),('xx.GR1',b'x')]:
            with self.subTest(name=name):
                p=self.fx.new.parent/name
                p.write_bytes(content)
                with self.assertRaises(ValueError):self.fx.analyze()
                p.unlink()
    def test_short_pretrigger(self):
        self.fx.markers[0]['time_s']=.05
        with self.assertRaisesRegex(ValueError,'lead'):self.fx.analyze()
    def test_trial_digest(self):
        a=self.fx.analyze()
        self.assertEqual(len(a['card_manifest']['after']),3)
        self.assertEqual(a.pop('receipt_sha256'),bind(a))
        self.fx.s['card_id']='second'
        self.assertNotEqual(bind(a),self.fx.analyze()['receipt_sha256'])
    def test_old_recovered_family(self):
        (self.fx.saved.parent/self.fx.new.name).write_bytes(self.fx.new.read_bytes())
        with self.assertRaises(ValueError):self.fx.analyze()
    def test_other_family_token(self):
        extra=self.fx.new.parent/'00000004.GR1'
        self.fx.frame(extra,1000,[(50000,self.fx.pre)])
        (self.fx.saved.parent/extra.name).write_bytes(extra.read_bytes())
        with self.assertRaisesRegex(ValueError,'Witness reused'):self.fx.analyze()

if __name__=='__main__':
    unittest.main(verbosity=2)
