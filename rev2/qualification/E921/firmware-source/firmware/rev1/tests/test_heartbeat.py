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

    def test_complete_fragment_latency_is_charged(self):
        for state,ages in (
                (2,(1750,450,64249)),(4,(1751,450,64249)),
                (4,(1750,451,64249)),(4,(1750,450,64250))):
            h=StorageHeartbeat()
            sync,progress,free=ages
            data=struct.pack('<4B7I3x',1,2,1,0,sync,33,1,780,free,4,progress)
            for i in [1,0,4,2,3]:
                h.accept(0x778+i,bytes([1])+data[i*7:i*7+7],0 if i==1 else .75)
            beat=h.latest(.75)
            self.assertEqual(beat['state'],state)
            self.assertEqual(beat['dropped'],33)
            self.assertEqual(beat['sync_age_ms'],sync+750)
            self.assertEqual(beat['progress_age_ms'],progress+750)
            self.assertEqual(beat['free_age_ms'],free+750)
            self.assertIsNone(h.latest(2))

    def test_invalid_clock_cannot_restore_stale_status(self):
        data=struct.pack('<4B7I3x',1,2,1,0,0,10,1,780,0,4,0)
        for invalid in [1.25,0,-1,True,None,float('inf'),float('nan')]:
            h=StorageHeartbeat()
            def send(seq,part,t):
                h.accept(0x778+part,bytes([seq])+data[part*7:part*7+7],t)
            for part in range(5):send(255,part,1.5)
            self.assertEqual(h.latest(1.5)['state'],2)
            self.assertIsNone(h.latest(invalid))
            for part in range(5):send(255,part,1.5)
            self.assertIsNone(h.latest(1.5))
            for part in range(5):send(0,part,1.6)
            self.assertEqual(h.latest(1.6)['dropped'],10)
            send(1,0,1.7)
            send(1,1,invalid)
            for part in range(5):send(1,part,1.8)
            self.assertIsNone(h.latest(1.8))

    def test_sub_millisecond_rounds_up_and_saturates(self):
        h=StorageHeartbeat()
        data=struct.pack('<4B7I3x',1,2,1,0,2500,0,1,780,0xffffffff,4,1200)
        for i in range(5):
            h.accept(0x778+i,bytes([1])+data[i*7:i*7+7],0)
        beat=h.latest(.0001)
        self.assertEqual(beat['sync_age_ms'],2501)
        self.assertEqual(beat['progress_age_ms'],1201)
        self.assertEqual(beat['free_age_ms'],0xffffffff)
        self.assertEqual(beat['state'],4)
