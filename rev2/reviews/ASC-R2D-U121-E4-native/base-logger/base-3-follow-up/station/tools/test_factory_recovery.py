"""Exercise the issued merged image through blank commissioning and power-cut recovery."""
from pathlib import Path
from unittest.mock import patch
import json
import unittest
import test_cal_fixture as calibration_tests
import factory_job
import service
import test_interrupted_service as fixtures


class FactoryRecovery(unittest.TestCase):
    def setUp(self):
        self.board=fixtures.FlashFixture()
        self.board.setUp()
        self.addCleanup(self.board.doCleanups)
        self.board.args.mode="blank"
        self.board.flash[:]=b"\xff"*service.FLASH_SIZE

    def writes(self):
        return sum(op=="write-flash" for op,_,_ in self.board.calls)

    def interrupt(self,count):
        b=self.board;b.cut=count;travel={}
        with self.assertRaisesRegex(OSError,"power cut"):b.run_service(travel)
        receipt=Path(travel["recovery_receipt"])
        self.assertEqual(receipt.stat().st_mode&0o777,0o600)
        self.assertEqual(json.loads(receipt.read_text())["erased_sha256"],factory_job.digest(b"\xff"*service.FLASH_SIZE))
        b.cut=None;b.args.resume_from=receipt
        return receipt

    def test_partial_and_completed_programs(self):
        for count in (0,16387,len(self.board.fw)-1,len(self.board.fw)):
            with self.subTest(bytes_programmed=count):
                self.setUp()
                self.interrupt(count)
                expected=int(bytes(self.board.flash)!=self.board.fw)
                before=self.writes();self.board.run_service({})
                self.assertEqual(self.writes()-before,expected)
                self.assertEqual(bytes(self.board.flash),self.board.fw)
                with self.assertRaisesRegex(ValueError,"commissioned"):self.board.run_service({})
                self.assertEqual(self.writes()-before,expected)

    def test_verified_program_and_partial_calibration(self):
        b=self.board;travel={}
        original=factory_job.FactoryJob.move
        def power_cut(job,stage,**values):
            original(job,stage,**values)
            if stage=="calibration":raise OSError("cut after readback")
        with patch.object(factory_job.FactoryJob,"move",power_cut), self.assertRaisesRegex(OSError,"after readback"):
            b.run_service(travel)
        b.args.resume_from=Path(travel["recovery_receipt"])
        nvs=b.parts["nvs"][0]
        b.flash[nvs:nvs+32]=b"Z"*32
        before=self.writes()
        b.run_service({})
        self.assertEqual(before,self.writes())
        self.assertEqual(b.flash[nvs:nvs+32],b"Z"*32)

    def test_cut_during_calibration(self):
        b=self.board;travel={}
        nvs=b.parts["nvs"][0]
        def cut(port):
            b.flash[nvs:nvs+17]=b"C"*17
            raise OSError("cut while storing calibration")
        b.calibrate_effect=cut
        with self.assertRaisesRegex(OSError,"storing calibration"):b.run_service(travel)
        b.args.resume_from=Path(travel["recovery_receipt"])
        b.calibrate_effect=None
        before=self.writes()
        b.flash[-1]^=1
        with self.assertRaisesRegex(ValueError,"outside calibration"):b.run_service({})
        b.flash[-1]^=1
        b.run_service({})
        self.assertEqual(self.writes(),before)
        self.assertEqual(b.flash[nvs:nvs+17],b"C"*17)

    def test_truncated_flash_read(self):
        receipt=self.interrupt(16387)
        b=self.board
        self.assertTrue(receipt.exists())
        del b.flash[-512:]
        before=self.writes()
        with self.assertRaises(ValueError):b.run_service({})
        self.assertEqual(before,self.writes())

    def test_calibrated_io_retry_does_not_recalibrate_or_write(self):
        b=self.board;travel={};original=factory_job.FactoryJob.move
        def cut(job,stage,**values):
            original(job,stage,**values)
            if stage=="calibrated":raise OSError("cut after calibration")
        with patch.object(factory_job.FactoryJob,"move",cut),self.assertRaises(OSError):
            b.run_service(travel)
        b.args.resume_from=Path(travel["recovery_receipt"]);before=self.writes();b.run_service({})
        self.assertEqual(before,self.writes())

    def test_reject_conflicting_state(self):
        ticket=self.interrupt(16387);b=self.board;before=self.writes()
        old=ticket.read_bytes()
        for change in ("serial","mac","board","merged_sha256","token","stage"):
            with self.subTest(field=change):
                obj=json.loads(old);obj[change]="other";ticket.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):b.run_service({})
                ticket.write_bytes(old)
        clone=ticket.parent/"copy.json";clone.write_bytes(old);b.args.resume_from=clone
        with self.assertRaises(ValueError):b.run_service({})
        b.args.resume_from=ticket
        b.flash[-1]=0
        with self.assertRaisesRegex(ValueError,"disagrees"):b.run_service({})
        b.flash[-1]=255;b.rom_mac="02:00:00:00:00:FE"
        with self.assertRaisesRegex(ValueError,"ROM MAC"):b.run_service({})
        self.assertEqual(self.writes(),before)

    def test_retry_bound_and_concurrent_access(self):
        b=self.board;self.interrupt(16387)
        with factory_job.station_lock(b.root,b.mac),self.assertRaisesRegex(ValueError,"Another"):
            b.run_service({})
        b.cut=16387
        for _ in range(2):
            with self.assertRaises(OSError):b.run_service({})
        with self.assertRaisesRegex(ValueError,"limit"):b.run_service({})
        self.assertEqual(self.writes(),3)

    def test_automated_dock_receipt_survives_later_cut(self):
        hardware=calibration_tests.Calibration()
        hardware.setUp()
        board=self.board
        board.station["cal_fixture"]=hardware.spec
        board.args.station.write_text(json.dumps(board.station))
        travel={}
        finish=factory_job.FactoryJob.move

        def cut(job,stage,**values):
            finish(job,stage,**values)
            if stage=="calibrated":
                raise OSError("cut after dock verification")

        with patch.object(service.cal_fixture,"Instrument",side_effect=hardware.instrument), \
             patch.object(service.cal_fixture.time,"sleep"),patch.object(service,"uart",hardware.uart), \
             patch.object(factory_job.FactoryJob,"move",cut),self.assertRaisesRegex(OSError,"dock verification"):
            board.run_service(travel)
        self.assertGreater(travel["cal_fixture"]["channels"]["EXC"]["measured_span_V"],.100)
        board.args.resume_from=Path(travel["recovery_receipt"])
        resumed={}
        before=self.writes()
        with patch.object(service.cal_fixture,"calibrate",side_effect=AssertionError("unexpected re-calibration")):
            board.run_service(resumed)
        self.assertEqual(resumed["cal_fixture"],travel["cal_fixture"])
        self.assertEqual(resumed["written_bytes"],0)
        self.assertEqual(self.writes(),before)

    def test_protect_commissioned_from_old_state(self):
        b=self.board;self.interrupt(16387)
        path,_=factory_job.paths(b.root,b.mac);old=path.read_bytes()
        b.run_service({});before=self.writes();path.write_bytes(old)
        with self.assertRaisesRegex(ValueError,"commissioned"):b.run_service({})
        self.assertEqual(self.writes(),before)


if __name__=="__main__":unittest.main(verbosity=2)

