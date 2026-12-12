import hashlib
import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
import input_capture as c

class InputCapture(unittest.TestCase):
    def setUp(self):
        self.spec=dict(serial='test',scope='simulated',probes='synthetic',temperature_C=25,load=.99,approach='falling',
                       capture_id='unit-test',pcb_sha256='0'*64,approach_s=.01,hold_s=.03,restore_s=.09,ready_s=.12,max_gap_s=.001,
                       rail_uncertainty_V=.005,en_decision_V=1.45,hold_state='off',source_id='1'*64,scope_marker_s=.123,capture_end_s=.14,can_sync_payload='55'*8)
        self.rows=[]
        for i in range(146):
            r=dict.fromkeys(c.CHANNELS,0.0); r['time_s']=i/1000
            on=i<16 or i>=97
            for key in ('pg_V','esp_en_V','u121_en_V'):r[key]=3.3*on
            r['tp122_V']=5.*on;r['fuse_in_V']=8.1;r['fuse_out_V']=8.05
            self.rows.append(r)
    def test_clean(self):
        r=c.reduce_trace(self.rows,self.spec)
        self.assertAlmostEqual(r['hold_drop_V']['F101'],.05)
    def test_chatter(self):
        self.rows[48]['u121_en_V']=3.
        with self.assertRaisesRegex(ValueError,'transition'):c.reduce_trace(self.rows,self.spec)
    def test_scope_gap(self):
        with self.assertRaisesRegex(ValueError,'gap'):c.reduce_trace(self.rows[:90]+self.rows[97:],self.spec)
    def test_uncertain_rail(self):
        self.rows[128]['tp122_V']=4.901
        with self.assertRaisesRegex(ValueError,'rail'):c.reduce_trace(self.rows,self.spec)
    def test_record_digests_and_challenge(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/'before';b=p/'after';a.mkdir();b.mkdir()
            x=a/'F.GR1';y=b/'F.GR1';z=b/'R.GR1'
            for f in (x,y,z):f.write_bytes(b'synthetic')
            r=[dict(kind='header',board_profile=6,harness_contract=2,source_id='1'*16),dict(kind='can1',can_id='0x5a5',data_hex='55'*8,mono_us=123)]
            with patch.object(c,'decode',return_value=r):
                self.assertEqual(c.records(x,y,z,self.spec)['marker_log_us'],123)
                self.spec['can_sync_payload']='02'*8
                with self.assertRaisesRegex(ValueError,'marker'):c.records(x,y,z,self.spec)
                y.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'changed'):c.records(x,y,z,self.spec)
if __name__=='__main__':unittest.main(verbosity=2)

