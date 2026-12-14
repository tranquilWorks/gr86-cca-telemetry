import unittest,shutil,csv,tempfile
from pathlib import Path
from gate import *
class Test(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  self.base=Path(t.name)/'return';shutil.copytree('forms',self.base)
  self.p=self.base/'proof';self.p.write_text('synthetic test only')
 def test_hold(self):
  r=check(self.base)
  self.assertEqual([r[k]['incomplete'] for k in ['article','orientation','material','approvals']],[35,321,138,6])
 def test_power_blocks_completed_forms(self):
  from unittest.mock import patch
  mock=dict(score(),failed=1,status='FAIL')
  with patch('gate.valid',return_value=True),patch('gate.score',return_value=mock),patch('gate.json.loads',side_effect=[json.loads(Path('service/control-identity.json').read_text()),mock]):
   r=check(self.base)
  self.assertEqual(sum(r[k]["incomplete"]for k in ("article","orientation","material","approvals")),0)
  self.assertEqual((r["power"]["failed"],r["status"]),(1,"HOLD"))
 def test_duplication(self):
  p=self.base/'article.csv'
  p.write_text(p.read_text().replace('FA35,','FA34,'))
  with self.assertRaises(ValueError):check(self.base)
 def test_changed_setup(self):
  p=self.base/'article.csv'
  p.write_text(p.read_text().replace('4.90','4.00'))
  with self.assertRaises(ValueError):check(self.base)
 def test_material(self):
  r=rows(self.base/'material.csv')[0]
  r.update(confirmed_mpn=r['mpn'],supplier='fixture',reviewer='fixture',feeder_loss=1,allocated=int(r['net_1'])+1,MOQ=1,unit_USD=2,lead_days=4,expires='2099-01-01',lot_trace='fixture',proof_path='proof',proof_sha256=digest(self.p),disposition='PASS')
  self.assertTrue(valid('material',r,self.base,''))
  for key,value in [('expires','2000-01-01'),('confirmed_mpn','other'),('allocated',r['net_1']),('proof_sha256',''),('unit_USD','NaN')]:
   self.assertFalse(valid('material',dict(r,**{key:value}),self.base,''))
 def test_alignment(self):
  r=rows(self.base/'orientation.csv')[0]
  r.update(reviewer='fixture',cm_library='fixture',cm_zero_deg=0,pick_x_mm=0,pick_y_mm=0,rotation_deg=0,returned_side=r['side'],returned_contact_x_mm=r['contact_x_mm'],returned_contact_y_mm=r['contact_y_mm'],preview_path='proof',preview_sha256=digest(self.p),disposition='PASS')
  self.assertTrue(valid('orientation',r,self.base,''))
  self.assertFalse(valid('orientation',dict(r,returned_side='mirror'),self.base,''))
  self.assertFalse(valid('orientation',dict(r,returned_contact_y_mm='NaN'),self.base,''))
 def test_physical(self):
  r=rows(self.base/'article.csv')[0]
  r.update(board_serial='fixture',loom_revision='fixture',instrument_id='fixture',measured_value_and_units='1 V',operator_date='fixture',witness='fixture',firmware_sha256='known',raw_capture_path='proof',raw_sha256=digest(self.p),disposition='PASS')
  self.assertTrue(valid('article',r,self.base,'known'))
  self.assertFalse(valid('article',r,self.base,'wrong'))
  self.p.write_text('changed')
  self.assertFalse(valid('article',r,self.base,'known'))
if __name__=='__main__':unittest.main(verbosity=2)

