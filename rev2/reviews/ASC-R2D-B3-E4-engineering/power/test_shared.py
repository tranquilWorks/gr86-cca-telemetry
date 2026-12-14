import csv,unittest,json
from pathlib import Path
from fa26 import analyze
from limits import checks
class Shared(unittest.TestCase):
 def test_short_cycle(self):
  for name in ('witness-5','witness-0_625'):
   s=json.loads(Path(name+'.json').read_text())
   with open(name+'.csv') as f:r=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
   self.assertIn('frequency',checks(4.99,5.01,s['min_period_ns'],500,600,25,s['dt_ns'],.5,.5,.5,s['cycles']))
   for high in [9,6]:
    s['sw_thresholds_V']=[3,high]
    with self.subTest(name=name,high=high):
     with self.assertRaisesRegex(ValueError,'frequency'):analyze(r,s)
 def test_margins(self):
  self.assertEqual(checks(4.901,5.099,1011,61,9989,13,5,.5,.5,.5,3),[])
  self.assertEqual(checks(4.90,5.1,1010,60,9990,12.99,5,.5,.5,.5,3),['rail','frequency','on-time','ripple'])
 def test_no_coverage(self):
  self.assertIn('no-CCM',checks(5,5,0,0,0,0,5,1,1,1,0))
if __name__=='__main__':unittest.main(verbosity=2)

