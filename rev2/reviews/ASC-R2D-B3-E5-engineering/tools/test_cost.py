from cost import *
from unittest import TestCase,main
class Cost(TestCase):
 def setUp(self):
  with open('forms/material.csv') as f:self.base=list(csv.DictReader(f))
  self.q=[dict(r,feeder_loss='1',MOQ='1',unit_USD='1',allocated='99999',supplier='synthetic',confirmed_mpn=r['mpn']) for r in self.base]
 def test_budget(self):
  self.assertEqual(estimate(self.q,25,Decimal('10'),23),Decimal(10+sum(int(i['net_25'])+1 for i in self.base))/23)
 def test_shortage(self):
  self.q[0]['allocated']='1'
  with self.assertRaises(ValueError):estimate(self.q,25,Decimal(0),25)
 def test_blank(self):
  with self.assertRaises(ValueError):estimate(self.base,25,Decimal(0),25)
 def test_duplicate(self):
  with self.assertRaises(ValueError):estimate(self.q+[self.q[0]],25,Decimal(0),25)
if __name__=='__main__':main()
