"""Exercise timing summaries on CRC-sealed GR1 records through the normal reader."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

BASE = Path(__file__).resolve().parents[1]


def record(tag, flags, seq, timestamp, a, b, c):
    payload = struct.pack("<3sBIQIII", tag, flags, seq, timestamp, a, b, c)
    return payload + struct.pack("<I", zlib.crc32(payload))


class Timing(unittest.TestCase):
    def test_conditioned_pulse_cycles_across_segments(self):
        header = record(b"GH1", 0, 0, 500, 0, 0, 0x10001)
        start = (1 << 32) - 500
        def edge(seq, delta, ordinal, level, interval, generation, lost=0):
            return record(b"GE1", level, seq, start + delta, ordinal, interval, generation | (lost << 16))
        with tempfile.TemporaryDirectory() as folder:
            first = Path(folder) / "00000000.GR1"
            second = first.with_suffix(".001")
            first.write_bytes(header + edge(1, 0, 0xfffffffe, 1, 0xffffffff, 0xffff) +
                              edge(2, 1000, 0xffffffff, 0, 1000, 0xffff))
            second.write_bytes(header + b"".join((
                edge(3, 5000, 0, 1, 4000, 0xffff),
                edge(4, 7000, 1, 0, 2000, 0xffff),
                edge(5, 10000, 2, 1, 3000, 0xffff),
                edge(6, 11000, 0, 1, 0xffffffff, 0),
                edge(7, 11100, 1, 0, 199, 0),  # Stored width disagrees with the two timestamps.
                edge(8, 11500, 2, 1, 400, 0),
                edge(9, 11600, 3, 0, 100, 0),
                edge(10, 12500, 4, 1, 900, 0),
                edge(11, 13700, 7, 0, 200, 0, 2),
                edge(12, 13800, 8, 0, 100, 0),  # Repeated GPIO level.
                edge(14, 15000, 10, 1, 500, 0),  # A recorded edge is missing.
            )) + b"x")
            proc = subprocess.run([sys.executable, BASE / "tools/read_session.py", first, "--family", "--timing"],
                                  capture_output=True)
            self.assertEqual(proc.returncode, 1)
            summary = json.loads(proc.stdout)
            self.assertFalse(summary["complete_visible_prefix"])
            self.assertEqual(summary["sequence_gap_events"], 1)
            flex = summary["flex_gpio"]
            self.assertEqual((flex["edges"], flex["observed_generation_runs"]), (13, 2))
            self.assertEqual((flex["reported_queue_drops_at_least"], flex["discontinuous_edge_pairs"]), (2, 4))
            periods = flex["rising_period"]
            self.assertEqual((periods["count"], periods["min_us"], periods["max_us"]), (3, 1000, 5000))
            self.assertAlmostEqual(periods["mean_rate_hz"], 3e6 / 11000)
            self.assertEqual((flex["high_pulse"]["min_us"], flex["low_pulse"]["max_us"]), (100, 4000))
            self.assertAlmostEqual(flex["duty_high_percent"], 3100 / 11000 * 100)

    def test_stopped_loss_is_counted_once_without_creating_an_edge(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "00000001.GR1"
            path.write_bytes(b"".join([
                record(b"GH1", 0, 0, 100, 0, 0, 0x10001),
                record(b"GE1", 1, 8, 200, 5, 50, 4 | 2 << 16),
                record(b"GX1", 0, 9, 900, 70006, 70000, 4),
                record(b"GE1", 0, 10, 3100, 0, 0xffffffff, 5),
            ]))
            cmd = [sys.executable, BASE / "tools/read_session.py", path, "--timing"]
            result = subprocess.run(cmd, check=True, capture_output=True)
            flex = json.loads(result.stdout)["flex_gpio"]
            self.assertEqual((flex["edges"], flex["rising_period"]["count"], flex["observed_generation_runs"]), (2, 0, 2))
            self.assertEqual((flex["stopped_loss_reports"], flex["trailing_queue_drops_at_least"],
                              flex["reported_queue_drops_at_least"]), (1, 70000, 70002))
            for flags, count, generation in [(1, 3, 4), (0, 0, 4), (0, 3, 0x10004)]:
                with path.open("ab") as stream:
                    stream.write(record(b"GX1", flags, 11, 3200, 3, count, generation))
                self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
                path.write_bytes(path.read_bytes()[:-32])

    def test_midnight_gaps_and_verified_prefix(self):
        t = (1 << 32) - 50000
        records = [
            record(b"GH1", 0, 0, t - 1000, 0, 0, 0x10001),
            record(b"GT1", 1, 5, t, 20261231, 86399900, 0xffffffff),
            record(b"GP1", 1, 6, t + 5, 1000001, 1, 0xffffffff),
            record(b"GT1", 1, 7, t + 100003, 20270101, 0, 0),
            record(b"GT1", 0, 8, t + 200002, 20270101, 0, 1),
            record(b"GT1", 1, 10, t + 400000, 20270101, 300, 3),
            record(b"GP1", 1, 11, t + 2000000, 999999, 2, 1),
            record(b"GP1", 0, 12, t + 5000000, 0, 1, 5),
        ]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "TIMING.GR1"
            for extra in (b"", b"x"):
                file.write_bytes(b"".join(records) + extra)
                result = subprocess.run([sys.executable, str(BASE / "tools/read_session.py"), str(file), "--timing"],
                                        capture_output=True)
                self.assertEqual(result.returncode, int(bool(extra)), result.stderr)
                data = json.loads(result.stdout)
                self.assertEqual(data["complete_visible_prefix"], not extra)
                self.assertEqual(data["sequence_gap_events"], 1)
                self.assertIsNone(data["flex_gpio"]["duty_high_percent"])
                self.assertIsNone(data["flex_gpio"]["rising_period"]["mean_rate_hz"])
                rmc = data["rmc"]
                self.assertEqual((rmc["records"], rmc["valid_fix_epochs"], rmc["epoch_discontinuities"]), (4, 3, 1))
                self.assertEqual((rmc["duplicate_utc"], rmc["exact_100ms_intervals"]), (1, 1))
                self.assertEqual(rmc["solution_intervals"]["mean_rate_hz"], 10)
                self.assertEqual(rmc["parser_arrival_intervals"]["count"], 2)
                pps = data["pps"]
                self.assertEqual((pps["counter_discontinuities"], pps["additional_edges_coalesced"]), (1, 1))
                self.assertEqual(pps["latest_measured_intervals"]["mean_us"], 1000000)


if __name__ == "__main__":
    unittest.main()
