"""Verify the mixed recorder's production C++ encodings with the Python reader."""
import contextlib
import io
import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

BASE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "tools"))
import read_session

FIXTURE = r"""
#include "session_record.h"
#include <cstdio>
using namespace recording;
void emit(Record r, uint32_t seq) {
  rev1_put_u32(r.data()+4,seq);
  seal(r);
  std::fwrite(r.data(),r.size(),1,stdout);
}
int main() {
  emit(headerRecord(100,0x1234567887654321ULL,true),0);
  emit(canRecord({120,0,0x123,1,false,false,{0xA5}}),UINT32_MAX-1);
  emit(oilRecord(150,0,0,7,0xdeadbeef),UINT32_MAX);
  emit(oilRecord(200,0x20,150,UINT32_MAX,0),0);
  emit(adcRecord(analog::Aux2,{UINT32_MAX-99,-222,true},false,0x100000000ULL+100),1);
  gps::RmcData pos{};
  pos.valid=true;pos.year=2028;pos.month=2;pos.day=29;pos.hour=23;pos.minute=59;pos.second=59;pos.millis=900;
  pos.latitude_deg=-90;pos.longitude_deg=180;pos.speed_kmh=NAN;pos.course_deg=359.9999;
  emit(utcRecord(300,pos,3),2);
  emit(positionRecord(300,pos,3),3);
  emit(velocityRecord(300,pos,3),4);
  pos.valid=false;
  emit(positionRecord(400,pos,4),5);
  emit(velocityRecord(400,pos,4),6);
  emit(ppsRecord(0x100000000ULL+42,999999,2,10,false),7);
  const uint8_t accel[] = {0x16,0x00,0x80,0xff,0x7f,0xff,0xff};
  const uint8_t gyro[] = {0x08,0x01,0,0x02,0,0x80,0};
  const uint8_t ticks[] = {0x20,0xff,0xff,0xff,0xff,0xa5,0x5a};
  const uint8_t unknown[] = {0xf8,1,2,3,4,5,6};
  emit(imuRecord(1000,accel,1023,65535,true),8);
  emit(imuRecord(1040,gyro,2,65535,false),9);
  emit(imuRecord(1100,ticks,1,0,true),10);
  emit(imuRecord(1300,unknown,1,0,false),11);
  emit(flexEdgeRecord({0x100000000ull+3000,0,UINT32_MAX,3,0,false}),12);
  emit(flexEdgeRecord({0x100000000ull+3400,5,100,3,4,true}),13);
  emit(flexStoppedLossRecord({0x100000000ull+4000,70006,70000,3}),14);
}
"""


class SessionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as temp:
            binary = pathlib.Path(temp) / "fixture"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I",
                            str(BASE / "cca_telemetry/src/recording"), "-x", "c++", "-", "-o",
                            str(binary)], input=FIXTURE, text=True, check=True)
            cls.raw = subprocess.check_output([binary])
        cls.records = [cls.raw[i:i+32] for i in range(0, len(cls.raw), 32)]

    def test_values(self):
        rows = list(map(read_session.decode, self.records))
        self.assertEqual(len(rows), 18)
        self.assertEqual((rows[17]["kind"], rows[17]["mono_us"], rows[17]["next_edge_ordinal"],
                          rows[17]["trailing_queue_drops_at_least"], rows[17]["generation"]),
                         ("flex_gpio_stopped_loss", (1 << 32) + 4000, 70006, 70000, 3))
        self.assertIsNone(rows[15]["previous_edge_us"])
        self.assertFalse(rows[15]["gpio_level"])
        self.assertEqual((rows[16]["edge_ordinal"],rows[16]["previous_edge_us"],rows[16]["generation"],
                          rows[16]["prior_queue_drops_at_least"],rows[16]["gpio_level"]), (5,100,3,4,True))
        self.assertEqual(rows[0]["source_id"], "1234567887654321")
        self.assertEqual(rows[1]["data_hex"], "a5")
        self.assertEqual(rows[2]["psi"], 0)
        self.assertIsNone(rows[3]["psi"])
        self.assertIsNone(rows[3]["adc_age_us"])
        self.assertEqual((rows[4]["mono_us"], rows[4]["start_to_read_us"]), (2**32-100, 200))
        self.assertEqual((rows[4]["code"], rows[4]["input"], rows[4]["usable"]), (-222, "aux2", False))
        self.assertEqual((rows[5]["date"], rows[5]["utc_ms_of_day"]), ("2028-02-29", 86399900))
        self.assertEqual((rows[6]["latitude_deg"], rows[6]["longitude_deg"]), (-90, 180))
        self.assertIsNone(rows[7]["speed_m_s"])
        self.assertEqual(rows[7]["course_deg"], 0)
        self.assertIsNone(rows[8]["latitude_deg"])
        self.assertIsNone(rows[9]["course_deg"])
        self.assertEqual((rows[10]["edges_since_service"], rows[10]["edge_count"]), (2, 10))

    def test_recording_identifies_asc_h3_board(self):
        header = read_session.decode(self.records[0])
        self.assertEqual((header["board_profile"], header["harness_contract"]), (5, 2))

    def test_imu_axes_timestamp_and_unknown_tags(self):
        accel, gyro, ticks, unknown = [read_session.decode(x) for x in self.records[11:15]]
        self.assertEqual(accel["axes_counts"], (-32768, 32767, -1))
        self.assertEqual(accel["tag_counter"], 3)
        self.assertAlmostEqual(accel["axes_mg"][0], -3997.696)
        self.assertEqual((accel["fifo_words"], accel["stream_generation"], accel["discontinuity"]),
                         (1023, 65535, True))
        self.assertEqual(gyro["axes_mdps"], [17.5, 35, 2240])
        self.assertEqual((ticks["sensor_ticks_25us"], ticks["stream_generation"]), (0xffffffff, 0))
        self.assertEqual((unknown["sensor"], unknown["payload_hex"]), ("other", "010203040506"))

    def test_every_partial_and_crc_fault(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for n in range(len(self.raw)):
                prefix = io.BytesIO()
                rc = read_session.read(io.BytesIO(self.raw[:n]), prefix, io.StringIO())
                self.assertEqual(rc, int(n % 32 != 0))
                self.assertEqual(prefix.getvalue(), self.raw[:n//32*32])
            for i in range(len(self.raw)):
                raw = bytearray(self.raw)
                raw[i] ^= 1
                prefix = io.BytesIO()
                self.assertEqual(read_session.read(io.BytesIO(raw), prefix, io.StringIO()), 1)
                self.assertEqual(prefix.getvalue(), self.raw[:i//32*32])

    def test_semantics_with_valid_crc(self):
        for idx, offset, value in [(0,4,1),(2,17,255),(4,3,7),(4,18,3),(4,19,0),
                                   (5,19,255),(8,16,1),(9,16,1),(10,20,0),(11,23,1),(12,24,0),(14,3,2)]:
            raw = bytearray(self.records[idx])
            raw[offset] = value
            struct.pack_into("<I", raw, 28, zlib.crc32(raw[:28]))
            with self.assertRaises(ValueError, msg=(idx, offset)):
                read_session.decode(raw)

    def test_cli_and_sequence_wrap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "fixture.GR1"
            prefix = path.with_suffix(".prefix")
            path.write_bytes(self.raw)
            cmd = [sys.executable, str(BASE / "tools/read_session.py"), str(path), "--recover", str(prefix)]
            clean = subprocess.run(cmd, capture_output=True, check=True)
            self.assertFalse(clean.stderr)
            self.assertEqual(len([json.loads(l) for l in clean.stdout.splitlines()]), len(self.records))
            self.assertEqual(prefix.read_bytes(), self.raw)
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            path.write_bytes(self.raw[:64] + self.raw[96:])
            result = subprocess.run(cmd[:-2], capture_output=True, check=True)
            self.assertIn(b"sequence gap", result.stderr)
            path.write_bytes(self.records[4])
            self.assertEqual(subprocess.run(cmd[:-2], capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
