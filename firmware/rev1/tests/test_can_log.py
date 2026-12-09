#!/usr/bin/env python3
"""Exercise the GC1 CLI against the logger's real C++ record encoder."""
import csv
import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

REV1 = Path(__file__).resolve().parents[1]
CLI = REV1 / "tools/read_can_log.py"

ENCODER = r"""
#include "can_record.h"
#include <cstdio>

int main() {
  const recording::Frame frames[] = {
    {0x0102030405060708ULL, 0xfffffffe, 0x7ff, 2, false, false, {0, 0xff, 0x77}},
    {222, 0xffffffff, 0x1fffffff, 8, true, false, {0,1,2,3,4,5,6,7}},
    {333, 0, 0x123456, 7, true, true, {0x77}},
    {444, 3, 0, 0, false, false, {}},
  };
  for (const auto& frame : frames) {
    auto bytes = recording::encode(frame);
    if (std::fwrite(bytes.data(), 1, bytes.size(), stdout) != bytes.size()) return 1;
  }
}
"""


class CanLogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as build:
            binary = Path(build) / "encoder"
            subprocess.run(["c++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-I", str(REV1 / "cca_telemetry/src/recording"),
                            "-x", "c++", "-", "-o", str(binary)],
                           input=ENCODER.encode(), check=True)
            cls.records = subprocess.check_output([str(binary)])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "session.GC1"
        self.recovered = Path(tmp.name) / "recovered.GC1"

    def read_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), str(self.source), *map(str, args)],
                              capture_output=True, text=True)

    def test_encoder_byte_order_csv_rtr_and_sequence_wrap(self):
        self.assertEqual(len(self.records), 128)
        body = bytes.fromhex("47433102 feffffff 0807060504030201 ff070000 00ff000000000000")
        self.assertEqual(self.records[:32], body + struct.pack("<I", zlib.crc32(body)))
        self.source.write_bytes(self.records)
        proc = self.read_cli("--recover", self.recovered)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(list(csv.reader(io.StringIO(proc.stdout))), [
            ["sequence", "received_us", "can_id", "extended", "remote", "dlc", "data_hex"],
            ["4294967294", str(0x0102030405060708), "0x7FF", "0", "0", "2", "00ff"],
            ["4294967295", "222", "0x1FFFFFFF", "1", "0", "8", "0001020304050607"],
            ["0", "333", "0x123456", "1", "1", "7", ""],
            ["3", "444", "0x0", "0", "0", "0", ""],
        ])
        self.assertEqual(proc.stderr.splitlines(), ["byte 96: sequence gap (expected 1, got 3)"])
        self.assertEqual(self.recovered.read_bytes(), self.records)

    def test_bad_middle_crc_stops_at_prefix(self):
        damaged = bytearray(self.records)
        damaged[52] ^= 1
        self.source.write_bytes(damaged)
        proc = self.read_cli("--recover", self.recovered)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("byte 32: CRC mismatch", proc.stderr)
        self.assertEqual(len(proc.stdout.splitlines()), 2)
        self.assertEqual(self.recovered.read_bytes(), self.records[:32])
        self.assertEqual(self.source.read_bytes(), damaged)

    def test_torn_tail(self):
        self.source.write_bytes(self.records[:-1])
        proc = self.read_cli("--recover", self.recovered)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("byte 96: short record (31 of 32 bytes)", proc.stderr)
        self.assertEqual(self.recovered.read_bytes(), self.records[:96])

    def test_structural_errors_with_valid_crc(self):
        for index, byte, reason in [(0, 0, "magic"), (3, 9, "DLC"), (19, 0x20, "reserved"),
                                    (17, 8, "identifier"), (27, 1, "unused payload")]:
            with self.subTest(index=index):
                body = bytearray(self.records[:28])
                body[index] = byte
                self.source.write_bytes(body + struct.pack("<I", zlib.crc32(body)))
                proc = self.read_cli()
                self.assertEqual(proc.returncode, 1)
                self.assertIn(reason, proc.stderr)
                self.assertEqual(len(proc.stdout.splitlines()), 1)

    def test_empty_log(self):
        self.source.write_bytes(b"")
        proc = self.read_cli("--recover", self.recovered)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(len(proc.stdout.splitlines()), 1)
        self.assertEqual(self.recovered.read_bytes(), b"")

    def test_input_error_and_recovery_never_overwrites(self):
        self.assertEqual(self.read_cli("--recover", self.recovered).returncode, 2)
        self.assertFalse(self.recovered.exists())
        self.source.write_bytes(self.records)
        self.assertEqual(self.read_cli("--recover", self.source).returncode, 2)
        self.assertEqual(self.source.read_bytes(), self.records)
        self.recovered.write_bytes(b"existing")
        self.assertEqual(self.read_cli("--recover", self.recovered).returncode, 2)
        self.assertEqual(self.recovered.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
