"""Run the commissioning report on complete, segmented and interrupted recordings."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_timing_report import BASE, record


def can(seq, stamp, ident, dlc=8):
    return record(b"GC1", dlc, seq, stamp, ident, 0, 0)


class AscCoverage(unittest.TestCase):
    def test_family_health_lengths_and_prefix(self):
        header = record(b"GH1", 0, 0, 0, 0, 0, 0x10001)
        with tempfile.TemporaryDirectory() as name:
            first = Path(name)/"12345678.GR1"
            second = first.with_suffix(".001")
            first.write_bytes(header + can(1, 100, 0x040, 3) + can(2, 200, 0x040, 4))
            data = b"".join((header, can(3, 300, 0x040), can(5, 800, 0x040),
                             can(6, 830, 0x345, 4), can(7, 840, 0x345, 5),
                             can(8, 850, 0x4000013a), can(9, 860, 0x80000138),
                             record(b"GY1", 0, 10, 900, 1, 0, 0),
                             can(11, 1200, 0x040), can(12, 1200, 0x040),
                             record(b"GF1", 0, 13, 1300, 0x13a, 0, 0)))
            for tail in (b"", b"G"):
                second.write_bytes(data + tail)
                result = subprocess.run([sys.executable, BASE/"tools/read_session.py", first,
                                         "--asc", "--family"], capture_output=True)
                self.assertEqual(result.returncode, int(bool(tail)), result.stderr)
                got = json.loads(result.stdout)
                self.assertEqual(got["complete_visible_prefix"], not tail)
                self.assertEqual(got["header"]["board_profile"], 1)
                self.assertEqual((got["can1_frames"], got["remote_frames"], got["extended_frames"]), (10,1,1))
                self.assertEqual(got["last_reported_boot_counters"], {"rx_missed": 1})
                self.assertEqual(got["sequence_gap_events"], 1)
                self.assertEqual(got["wheel_speed_0x13a_data_frames"], 0)
                rpm = got["standard_data"]["0x040"]
                self.assertEqual(rpm["nonincreasing_arrivals"], 1)
                self.assertEqual(rpm["uninterrupted_arrivals"]["count"], 2)
                self.assertEqual(rpm["uninterrupted_arrivals"]["mean_rate_hz"], 10000)
                fields = got["gen2_wired_inputs"]
                self.assertEqual((fields["rpm"]["usable_length_frames"],fields["rpm"]["short_frames"]), (5,1))
                self.assertEqual(fields["steering"]["usable_length_frames"], 0)
                self.assertEqual(fields["oil_temperature"]["usable_length_frames"], 2)
                self.assertEqual(fields["coolant_temperature"]["usable_length_frames"], 1)

    def test_legacy_and_absent_identifier(self):
        with tempfile.TemporaryDirectory() as name:
            legacy = Path(name)/"capture.GC1"
            legacy.write_bytes(can(0xffffffff, 100, 0x13a) + can(0, 150, 0x13a))
            got = json.loads(subprocess.check_output([sys.executable, BASE/"tools/read_session.py", legacy, "--asc"]))
            self.assertIsNone(got["header"])
            self.assertEqual(got["sequence_gap_events"], 0)
            self.assertEqual(got["wheel_speed_0x13a_data_frames"], 2)
            self.assertEqual(got["gen2_wired_inputs"]["rpm"]["usable_length_frames"], 0)
