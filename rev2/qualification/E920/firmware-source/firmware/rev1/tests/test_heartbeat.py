import unittest,sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"protocol"))
from rev1_codec import StorageHeartbeat
class TestStorage(unittest.TestCase):
    def test_filter_loss_wrap_and_expiry(self):
        h=StorageHeartbeat()
        status=struct.pack('<4B7I3x',1,2,1,0,30,100,1,780,5000,4,0)
        def emit(seq,i,t):
            h.accept(0x778+i,bytes([seq])+status[i*7:i*7+7],t)
        for i in [4,2,2,3,0]:emit(255,i,.2)
        self.assertIsNone(h.latest(.21))
        emit(255,1,.3)
        self.assertEqual(h.latest(.4)['state'],2)
        self.assertEqual(h.latest(.4)['dropped'],100)
        self.assertEqual(h.latest(1.6)['state'],4)
        emit(0,1,1.7)
        emit(255,0,1.8)
        self.assertIsNone(h.latest(1.8))
        for i in (0,2,3,4):emit(0,i,2)
        self.assertEqual(h.latest(2)['restart_count'],4)
        self.assertIsNone(h.latest(4))
