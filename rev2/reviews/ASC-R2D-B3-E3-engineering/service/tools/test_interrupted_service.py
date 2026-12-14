"""Exercise the service entry point with the issued images and an in-memory ROM fixture."""
import binascii
from contextlib import ExitStack
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import service as s


class FlashFixture(unittest.TestCase):
    mac = '02:00:00:00:00:01'
    serial = 'test-H2-0001'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fw = (s.FW / 'cca_telemetry.ino.merged.bin').read_bytes()
        self.app = (s.FW / 'cca_telemetry.ino.bin').read_bytes()
        table = (s.FW / 'cca_telemetry.ino.partitions.bin').read_bytes()
        self.parts = s.partitions(table)
        self.args = SimpleNamespace(station=self.root / 'station.json', travelers=self.root, serial=self.serial,
                                    mode='field', port='testport', esptool='mock-rom', resume_from=None)
        self.station = dict(operator='host', fixture='memory', meter='synthetic', usb_port='usb', isolated_can1='test',
                            serials={self.serial: dict(board='GR86 R2D B3-E3', module='ESP32-S3-WROOM-1-N8R2',
                                                       harness='H2', lot='host', mac=self.mac)})
        self.args.station.write_text(json.dumps(self.station))
        self.flash = bytearray(self.fw)
        self.cut = None
        self.calls = []
        self.rom_mac = self.mac
        self.cal = ['bound', 'matches', 'ready', 'ADC 0.1/0.2V -> connector 0.3/0.4V E=0.005V'] 
        self.cal.append(self.cal[-1])
        self.open_flash(0)

    def open_flash(self, slot):
        self.flash[:] = self.fw
        off, size, *_ = self.parts['nvs']
        self.flash[off:off+size] = bytes(i % 251 for i in range(size))
        off, size, *_ = self.parts['otadata']
        self.flash[off:off+size] = b'\xff' * size
        seq = struct.pack('<I', slot+1)
        self.flash[off:off+32] = struct.pack('<I20sII',slot+1,b'\xff'*20,2,binascii.crc32(seq,0xffffffff))
        start = self.parts[f'app{slot}'][0]
        self.flash[start:start+len(self.app)] = b'\xe9' + b'\x7f'*(len(self.app)-1)
        return start

    def command(self, argv, timeout=300):
        if argv[0] != 'mock-rom':
            return '{"type":"status"}'
        self.assertEqual(argv[1:9], ['--chip','esp32s3','--port','testport','--baud',
                                    str(self.station.get('flash_baud',115200)),'--after','no-reset'])
        op = argv[9]
        if op == 'read-mac': return self.rom_mac
        if op == 'flash-id': return 'Detected flash size: 8MB'
        start = int(str(argv[10]),0)
        path = Path(argv[-1])
        count = int(argv[11]) if op=='read-flash' else path.stat().st_size
        self.calls.append((op, count, timeout))
        if op == 'read-flash':
            path.write_bytes(self.flash[start:start+count])
            return ''
        self.assertEqual(op,'write-flash')
        data = path.read_bytes()
        aligned = (count+4095)&~4095
        self.flash[start:start+aligned] = b'\xff'*aligned
        if self.cut is not None:
            self.flash[start:start+self.cut] = data[:self.cut]
            raise OSError('fixture power cut')
        self.flash[start:start+count] = data
        return ''

    def test_reject_wrong_board(self):
        for mark in ('GR86 R2D BASE-2','GR86 R2D BASE-3','GR86 R2D B3-E2',''):
            self.station['serials'][self.serial]['board']=mark
            self.args.station.write_text(json.dumps(self.station))
            with self.assertRaisesRegex(ValueError,'Unexpected physical traveler'): s.run_locked(self.args,{})

    def run_service(self,travel):
        dataset = dict(adc_V=[.1,.2],connector_V=[.3,.4],max_error_V=.005)
        fake_record = {'calibration': {'signal':dataset,'excitation':dataset}}
        with ExitStack() as stack:
            for target,kw in [('command',dict(side_effect=self.command)),('calibration',dict(return_value=self.cal)),
                              ('calibrate',dict(side_effect=getattr(self,'calibrate_effect',None))),('measured',dict(return_value=5.)),('send_challenge',{}),
                              ('verify_record',dict(return_value=fake_record))]:
                stack.enter_context(patch.object(s,target,**kw))
            stack.enter_context(patch('builtins.input',side_effect=lambda msg: self.serial if 'Scan' in msg else 'test.GR1'))
            stack.enter_context(patch('sys.stdout',new_callable=io.StringIO))
            s.service(self.args,travel)

    def test_field_interruption(self):
        for slot in (0,1):
            for n in (0,16387,len(self.app)-1):
                with self.subTest(slot=slot, programmed=n):
                    start=self.open_flash(slot)
                    before=bytes(self.flash)
                    self.args.resume_from=None
                    self.cut=n
                    first={}
                    with self.assertRaisesRegex(OSError,'power cut'): self.run_service(first)
                    receipt=Path(first['recovery_receipt'])
                    self.assertEqual(receipt.stat().st_mode & 0o777,0o600)
                    self.assertFalse(first['transfers'][-1]['completed'])
                    self.args.resume_from=receipt
                    self.cut=None
                    recovered={}
                    self.run_service(recovered)
                    self.assertEqual(recovered['write_offset'],start)
                    self.assertEqual(self.flash[start:start+len(self.app)],self.app)
                    self.assertEqual(s.untouched_digest(self.flash,start,len(self.app)),s.untouched_digest(before,start,len(self.app)))
                    self.assertEqual(recovered['nvs_before_sha256'],recovered['nvs_after_sha256'])
                    self.assertEqual(recovered['cal_before'],recovered['cal_after'])

    def test_reject_changed_identity_and_memory(self):
        self.cut=0
        first={}
        with self.assertRaises(OSError): self.run_service(first)
        self.cut=None
        self.args.resume_from=Path(first['recovery_receipt'])
        for changed in ('rom','unaffected','nvs','serial'):
            with self.subTest(changed=changed):
                before = bytes(self.flash)
                record = self.args.resume_from.read_bytes()
                if changed=='rom': self.rom_mac='02:00:00:00:00:EF'
                elif changed=='serial':
                    r=json.loads(record);r['serial']='another-unit';self.args.resume_from.write_text(json.dumps(r))
                else:
                    pos=self.parts['nvs'][0] if changed=='nvs' else len(self.flash)-1
                    self.flash[pos]^=1
                writes=sum(op=='write-flash' for op,_,_ in self.calls)
                with self.assertRaises(ValueError): self.run_service({})
                self.assertEqual(writes,sum(op=='write-flash' for op,_,_ in self.calls))
                self.flash[:]=before
                self.args.resume_from.write_bytes(record)
                self.rom_mac=self.mac

    def test_blank_and_field_transfer_deadlines(self):
        for baud in (115200,460800):
            self.args.travelers=self.root/str(baud)
            for mode in ('blank','field'):
                with self.subTest(baud=baud,mode=mode):
                    self.station['flash_baud']=baud
                    self.args.station.write_text(json.dumps(self.station))
                    self.args.mode=mode
                    self.open_flash(0)
                    if mode=='blank': self.flash[:]=b'\xff'*s.FLASH_SIZE
                    self.calls.clear()
                    travel={}
                    self.run_service(travel)
                    sizes=[s.FLASH_SIZE, s.FLASH_SIZE if mode=='blank' else len(self.app), s.FLASH_SIZE]
                    self.assertEqual([r['bytes'] for r in travel['transfers']],sizes)
                    self.assertEqual([r['operation'] for r in travel['transfers']],['read-flash','write-flash','read-flash'])
                    for record,(op,count,timeout) in zip(travel['transfers'],self.calls):
                        self.assertTrue(record['completed'])
                        self.assertEqual(record['baud'],baud)
                        self.assertEqual(record['deadline_s'],timeout)
                        self.assertGreater(timeout,count*10/baud)
                        self.assertGreaterEqual(record['elapsed_s'],0)

if __name__=='__main__': unittest.main(verbosity=2)
