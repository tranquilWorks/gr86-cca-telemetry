"""Exercise the base-profile serial traveler with synthetic decoded SD records."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from service import FW, verify_record
class BaseProfile(unittest.TestCase):
    def setUp(self):
        self.identity=json.loads((FW/'build-identity.json').read_text())
        self.challenge='0102030405060708'
        self.rows=[dict(kind='header',source_id=self.identity['source_id'][:16],board_profile=6,harness_contract=2),
                   dict(kind='oil_calibration',device_bound=True,ready=True,calibration_crc32=33),
                   dict(kind='oil',psi=35,fault_bits=0,calibration_crc32=33),dict(kind='can1',can_id=0x5a5,data_hex=self.challenge),
                   dict(kind='gga',fix_quality=1),dict(kind='pps'),dict(kind='imu_fifo',fifo_words=8)]
    def verify(self):
        with patch('service.command',return_value='\n'.join(json.dumps(r) for r in self.rows)):
            return verify_record(Path('fixture.GR1'),self.identity,self.challenge)
    def test_base(self):
        self.assertEqual(self.verify()['header']['board_profile'],6)
    def test_predecessor(self):
        self.rows[0]['board_profile']=5
        with self.assertRaisesRegex(ValueError,'profile'):self.verify()
    def test_stale_can_capture(self):
        self.rows[3]['data_hex']='ffffffffffffffff'
        with self.assertRaisesRegex(ValueError,'challenge'):self.verify()
if __name__=='__main__':unittest.main()
