"""Verify optional Gen2 IO Box annotations after complete raw CAN2 frame assembly."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from test_timing_report import BASE, record


def can2_frame(seq, flags, ident, payload):
    if len(payload) != 8:
        raise ValueError("test uses the eight-byte logging frame")
    start = record(b"GF1", flags, seq, seq, ident, 27, 3 | (8 << 16) | (1 << 24))
    a, b = struct.unpack("<II", payload)
    return start + record(b"GD1", 0, seq + 1, seq, a, b, 0)


class GjpInterpretation(unittest.TestCase):
    def test_cli_profile_and_verified_family(self):
        header = record(b"GH1", 0, 0, 9, 0, 0, 0x10001)
        payload = bytes([85, 18, 0, 0, 0, 0, 0, 0])
        with tempfile.TemporaryDirectory() as name:
            first = Path(name)/"12345678.GR1"
            second = first.with_suffix(".001")
            first.write_bytes(header + can2_frame(1, 0, 1802, payload)
                              + record(b"GC1", 8, 3, 3, 1802, 0, 0))
            second.write_bytes(header + can2_frame(4, 1, 1802, payload)
                               + can2_frame(6, 4, 1802, payload) + can2_frame(8, 0, 1803, payload)
                               + can2_frame(10, 0, 1802, bytes([101,255,0,0,0,0,0,4]))
                               + can2_frame(12, 0, 1802, bytes([0,0,0,0,0,0,0,8])))
            cmd = [sys.executable, BASE/"tools/read_session.py", first, "--family"]
            key = "gjp_gen2_obd2_3_3_4"
            plain = [json.loads(s) for s in subprocess.check_output(cmd).splitlines()]
            self.assertFalse(any(key in row for row in plain))
            recovered = Path(name)/"prefix.bin"
            annotated = [json.loads(s) for s in subprocess.check_output(
                cmd + ["--gjp-gen2-334", "--recover", recovered]).splitlines()]
            expected = [(85,-22,0,0),(None,None,6,4),(None,None,5,8)]
            values = [row.pop(key) for row in annotated if key in row]
            self.assertEqual(annotated, plain)
            self.assertEqual([(v["ethanol_percent"],v["fuel_temperature_C"],v["normalized_faults"],
                               v["vendor_status_byte"]) for v in values], expected)
            data = second.read_bytes()
            self.assertEqual(recovered.read_bytes(), first.read_bytes() + data[32:])
            second.write_bytes(data[:-1])
            cut = subprocess.run(cmd + ["--gjp-gen2-334"], capture_output=True)
            self.assertEqual(cut.returncode, 1)
            self.assertEqual(sum(key in json.loads(s) for s in cut.stdout.splitlines()), 2)
