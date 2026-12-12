"""Synthetic scope, decoded bus and CRC-chained on-card fixtures for the crank station."""
import csv
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

import crank_capture as crank
from read_can_log import record_checksum


def csv_file(path, rows):
    with path.open('w',newline='') as stream:
        out=csv.DictWriter(stream,fieldnames=rows[0])
        out.writeheader()
        out.writerows(rows)


class Crank(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        card=self.root/'card'
        before=self.root/'before'
        card.mkdir()
        before.mkdir()
        self.saved=before/'00000001.GR1'
        self.closed=card/self.saved.name
        self.active=card/'00000002.GR1'
        self.new=card/'00000003.GR1'
        self.trace=self.root/'scope.csv'
        self.bus=self.root/'bus.csv'
        self.config=self.root/'spec.json'
        self.s=json.loads((crank.ROOT/'protocol/crank-settings.example.json').read_text())
        self.s.update(serial='HOST-FIXTURE',scope='synthetic',probes='synthetic',card_id='test',
                      loom_id='synthetic',capture_id='host-only',max_gap_s=.001,pre_payload='11'*8,post_payload='22'*8)
        self.pre=self.s['pre_payload']
        self.post=self.s['post_payload']
        self.frame(self.saved,1000,[(5000,'00'*8)])
        self.closed.write_bytes(self.saved.read_bytes())
        self.frame(self.active,1000,[(50000,self.pre)])
        self.motion=[(10000,'00'*8),(145000,self.post),(195000,'12'*8),(240000,'23'*8),
                     (300000,'34'*8),(350000,'45'*8),(420000,'56'*8),(480000,'67'*8)]
        self.frame(self.new,5000,self.motion)
        self.markers=[dict(time_s=.05,can_id='0x5a5',payload_hex=self.pre),
                      dict(time_s=.85,can_id='0x5a5',payload_hex=self.post)]
        self.rows=[]
        for i in range(1201):
            t=i/1000
            if i<100 or i>=410:
                battery=12
            elif i<=110:
                battery=12-.55*(i-100)
            elif i<400:
                battery=6.5
            else:
                battery=6.5+.55*(i-400)
            on=i<105 or i>=408
            cpu=i<106 or i>=705
            amps=.5 if on else .004
            row=dict.fromkeys(crank.CHANNELS+crank.EXTRA,0.)
            row.update(time_s=t,battery_plus_V=battery-.1*amps,battery_return_V=-.1*amps,
                       fuse_in_V=battery-.25*amps,ignition_V=12,u121_en_V=3.3*on,pg_V=3.3*on,
                       rail3v3_V=3.3*on,sd_power_V=3.3*on,tp122_V=5.*on,u202_reset_V=3.3*cpu,
                       esp_en_V=3.3*cpu,input_A=amps,load_A=.99*on,u121_vin_V=battery-1)
            self.rows.append(row)

    def frame(self,path,header,records,gap=0,segment=None):
        def sign(data,chain=None):
            return data+struct.pack('<I',record_checksum(data,chain))
        source=self.s['source_id'][:16]
        def head(seed):
            return sign(struct.pack('<3sBIQIII',b'GH2',1,seed,header,int(source[8:],16),int(source[:8],16),2<<16|6))
        seed=19
        raw=head(seed)
        for seq,(stamp,data) in enumerate(records):
            if segment==seq:
                path.write_bytes(raw)
                path=path.with_suffix('.001')
                raw=head(seed)
            payload=struct.pack('<3sBIQI8s',b'GC1',8,seq+(gap if seq>=1 else 0),stamp,0x5a5,bytes.fromhex(data))
            rec=sign(payload,seed)
            seed=struct.unpack_from('<I',rec,28)[0]
            raw+=rec
        path.write_bytes(raw)

    def analyze(self, same=False):
        self.config.write_text(json.dumps(self.s))
        csv_file(self.trace,self.rows)
        csv_file(self.bus,self.markers)
        return crank.analyze(self.config,self.trace,self.bus,self.saved,self.closed,self.active,self.active if same else self.new)

    def test_clean_boot_and_torn_tail(self):
        with self.active.open('ab') as out:
            out.write(b'part')
        report=self.analyze()
        self.assertEqual(report['interrupted']['observed_torn_tail_bytes'],4)
        self.assertEqual(len(report['electrical']['edges_s']['esp_en_V']),2)
        self.assertAlmostEqual(report['first_valid_after_stable_s'],.305)
        self.assertAlmostEqual(report['sustained_after_stable_s'],.595)
        self.assertEqual(report['electrical']['measured_ranges']['reset_input_A'],[.004,.5])
        self.assertGreater(report['recording_current_ranges']['sustained_logging_input_A'][0],0)

    def test_continuing_recording_and_rollover(self):
        for row in self.rows:
            row.update(pg_V=3.3,u121_en_V=3.3,u202_reset_V=3.3,esp_en_V=3.3,rail3v3_V=3.3,
                       sd_power_V=3.3,tp122_V=5,load_A=.99)
        self.frame(self.active,1000,[(50000,self.pre),(415000,'00'*8),(850000,self.post),
                                   (900000,'12'*8),(955000,'23'*8),(1010000,'34'*8),(1080000,'45'*8),(1150000,'56'*8)],segment=3)
        self.assertTrue(self.analyze(same=True)['continued'])

    def test_wrong_stimulus_and_raw_rails(self):
        for key,index,value,msg in [('battery_return_V',200,-1,'battery'),('ignition_V',200,0,'ignition'),
                                    ('load_A',800,.85,'output load'),('fuse_in_V',800,11,'harness'),
                                    ('rail3v3_V',910,1.9,'rail3v3'),('sd_power_V',910,2.9,'sd_power'),
                                    ('u202_reset_V',910,0,'reset'),('sd_cd_n_V',700,3.3,'contact')]:
            with self.subTest(key=key):
                old=self.rows[index][key]
                self.rows[index][key]=value
                with self.assertRaisesRegex(ValueError,msg):
                    self.analyze()
                self.rows[index][key]=old

    def test_cycling_while_processor_held(self):
        self.rows[125]['u121_en_V']=3.3
        with self.assertRaisesRegex(ValueError,'transitions'):
            self.analyze()

    def test_changed_prior_or_wrong_interrupted_family(self):
        self.closed.write_bytes(b'x')
        with self.assertRaisesRegex(ValueError,'closed recording changed'):
            self.analyze()
        self.closed.write_bytes(self.saved.read_bytes())
        self.frame(self.active,1000,[(50000,'ee'*8)])
        with self.assertRaisesRegex(ValueError,'pre-crank'):
            self.analyze()

    def test_no_new_session_or_no_seated_recovery(self):
        with self.assertRaisesRegex(ValueError,'new recording'):
            self.analyze(same=True)
        self.new.unlink()
        with self.assertRaisesRegex(ValueError,'Missing GR1'):
            self.analyze()

    def test_supervisor_too_early(self):
        for row in self.rows[600:705]:
            row['u202_reset_V']=3.3
        for row in self.rows[575:600]:
            row['u202_reset_V']=3.3
        with self.assertRaisesRegex(ValueError,'release timing'):
            self.analyze()

    def test_interior_corruption(self):
        self.frame(self.active,1000,[(50000,self.pre),(60000,'21'*8),(70000,'43'*8)])
        data=bytearray(self.active.read_bytes())
        data[-33]^=1
        self.active.write_bytes(data)
        with self.assertRaisesRegex(ValueError,'precedes end'):
            self.analyze()

    def test_witness_only_one_followup_or_long_gap(self):
        for after,msg in [(self.motion[:2],'sustained'),(self.motion[:3],'sustained'),(self.motion[:5],'stopped before'),
                          (self.motion[:2]+[(380000,'33'*8),(450000,'44'*8)],'Gap')]:
            with self.subTest(msg=msg):
                self.frame(self.new,5000,after)
                with self.assertRaisesRegex(ValueError,msg):
                    self.analyze()

    def test_sequence_gap_duplicate_scope_frame_and_early_header(self):
        self.frame(self.new,5000,self.motion,gap=1)
        with self.assertRaisesRegex(ValueError,'sequence gap'):
            self.analyze()
        self.frame(self.new,5000,self.motion)
        self.markers.append(self.markers[-1])
        with self.assertRaisesRegex(ValueError,'scope witness'):
            self.analyze()
        self.markers.pop()
        self.frame(self.new,0,[(210000,self.post),(280000,'33'*8)])
        with self.assertRaisesRegex(ValueError,'header outside'):
            self.analyze()


if __name__=='__main__':
    unittest.main(verbosity=2)
