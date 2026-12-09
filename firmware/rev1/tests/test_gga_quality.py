"""Exercise the production NMEA parser, GGA/RMC join, BLE bytes and SD reader together."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "tools"))
import read_session

PROGRAM = r"""
#include "gps_solution_epoch.h"
#include "racechrono_codec.h"
#include "protocol/live.h"
#include "recording/session_record.h"
#include <cassert>
#include <cstdio>
#include <string>

std::string nmea(const char* body) {
  unsigned checksum = 0;
  for (const char* c=body; *c; ++c) checksum ^= static_cast<unsigned char>(*c);
  char suffix[4];
  std::snprintf(suffix,sizeof(suffix),"*%02X",checksum);
  return std::string("$")+body+suffix;
}

int main() {
  using namespace gps;
  using namespace recording;
  const uint64_t start = UINT32_MAX - 50000ULL;
  uint32_t sequence = 0;
  auto write = [&](Record r) {
    rev1_put_u32(r.data()+4,sequence++);
    seal(r);
    assert(std::fwrite(r.data(),1,r.size(),stdout)==r.size());
  };
  write(headerRecord(start-1,1,true));
  GgaEpoch epochs;
  GgaData gga;
  auto ingest = [&](const char* body,uint64_t at) {
    std::string sentence=nmea(body);
    assert(parseGgaSentence(sentence.data(),gga));
    write(ggaRecord(at,gga));
    return epochs.observe(gga,at);
  };
  assert(ingest("GPGGA,235959.9001,3345.0,N,11200.0,W,1,08,1.23,-12.345,M,0,M,,",start));
  assert(epochs.matches(86399900,start) && !epochs.matches(86399800,start));
  uint8_t packet[20]{};
  racechrono::writeGgaFields(packet,true,&epochs.sample());
  assert(packet[3]==0x48 && ((packet[12]<<8)|packet[13])==4877 && packet[18]==12);
  assert(!ingest("GNGGA,235959.900,3345.0,N,11200.0,W,1,11,1.3,10,M,0,M,,",start+400000));
  assert(!epochs.matches(86399900,start+500001));
  assert(epochs.sample().sats==8);
  assert(ingest("GPGGA,235959.900,,,,,0,00,9.0,,M,,,,",start+600000));
  assert(!epochs.sample().has_altitude && epochs.arrivalUs()==start);
  assert(ingest("GPGGA,000000.000,,,,,0,00,,,M,,,,",start+700000));
  assert(epochs.matches(0,start+700000));
  racechrono::writeGgaFields(packet,false,&epochs.sample());
  assert(packet[3]==0 && packet[12]==255 && packet[13]==255 && packet[18]==255);
  assert(!ingest("GPGGA,235959.950,,,,,1,17,0.8,50,M,,,,",start+710000));
  assert(ingest("GPGGA,000000.100,,,,,1,,30.02,20.25,M,,,,",start+800000));
  racechrono::writeGgaFields(packet,true,&epochs.sample());
  assert(packet[3]==0x7f && packet[18]==255 && epochs.sample().has_hdop);
  assert(!ingest("GPGGA,,,,,,0,,,,M,,,,",start+850000));
  assert(ingest("GNGGA,000000.200,,,,,1,63,0.10,10,M,,,,",start+900000));
  racechrono::writeGgaFields(packet,true,&epochs.sample());
  assert(packet[3]==0x7f && epochs.sample().sats==63);
  racechrono::writeGgaFields(packet,true,nullptr);
  assert(packet[3]==0x7f && packet[18]==255 && packet[12]==255 && packet[13]==255);
  std::string bad=nmea("GPGGA,246199.000,,,,,1,8,1.2,15,M,,,,");
  assert(!parseGgaSentence(bad.data(),gga));
  bad=nmea("GNGGA,120000.x,,,,,0,,,,M,,,,");
  assert(!parseGgaSentence(bad.data(),gga));
  std::string rmc=nmea("GPRMC,000000.10,A,3345.0,N,11200.0,W,0,0,071226,,,A");
  RmcData fix;
  assert(parseRmcSentence(rmc.data(),fix) && fix.valid && fix.millis==100);
  assert(!epochs.matches(fix.millis,start+900000));
  // A syntactically dated, void solution can precede a good receiver date.
  // Replay actual checksummed NMEA through the same parser and epoch tracker.
  std::string cold=nmea("GPRMC,120000.00,V,,,,,,,060180,,,N");
  RmcData provisional;
  assert(parseRmcSentence(cold.data(),provisional) && !provisional.valid && provisional.year==2080);
  SolutionEpoch recovering;
  assert(recovering.observe(provisional,start)==EpochResult::First);
  assert(recovering.observe(fix,start+100000,true)==EpochResult::Backward);
  auto restored = recovering.observe(fix,start+110000);
  assert(restored==EpochResult::Reacquired);
  wired::updateRmc(fix,restored,start+110000);
  uint8_t recoveredLat[12]{};
  wired::sample(REV1_CH_LATITUDE,start+110001,recoveredLat);
  assert(recoveredLat[2]==REV1_VALID && rev1_get_u32(recoveredLat+8)==1);
  assert(recovering.observe(provisional,start+120000)==EpochResult::Advanced);
  assert(recovering.observe(fix,start+130000)==EpochResult::Backward);  // Old positioned epoch.
  RmcData later=fix; ++later.millis;
  assert(recovering.observe(later,start+140000)==EpochResult::Reacquired);
  assert(recovering.observe(later,start+150000)==EpochResult::Duplicate);
  assert(recovering.observe(fix,start+160000)==EpochResult::Backward);
  SolutionEpoch rmcEpoch;
  auto publish = [&](uint64_t at) {
    auto result=rmcEpoch.observe(fix,at);
    wired::updateRmc(fix,result,at);
    return result;
  };
  auto checkWired = [&](uint64_t at,uint8_t expected,uint32_t age) {
    for (uint16_t id : {REV1_CH_LATITUDE,REV1_CH_LONGITUDE,REV1_CH_GPS_SPEED}) {
      uint8_t row[12]{};
      wired::sample(id,at,row);
      assert(row[2]==expected && rev1_get_u32(row+8)==age);
    }
  };
  assert(!rmcEpoch.fresh(start) && publish(start)==EpochResult::First);
  checkWired(start+500000,REV1_VALID,500000);
  assert(publish(start+500001)==EpochResult::Duplicate);
  checkWired(start+500001,REV1_STALE,500001);
  assert(!rmcEpoch.fresh(start+500001));
  assert(!rmcEpoch.fresh(start+(UINT64_C(1)<<32)*1000));  // millis() rollover
  ++fix.millis;
  assert(publish(start+510000)==EpochResult::Advanced);
  fix.valid=false;
  assert(publish(start+510001)==EpochResult::Duplicate);
  checkWired(start+510002,REV1_UNAVAILABLE,1);
  fix.valid=true;
  assert(publish(start+510003)==EpochResult::Duplicate);
  checkWired(start+510004,REV1_UNAVAILABLE,3);
  --fix.millis;
  assert(publish(start+510005)==EpochResult::Backward);
  checkWired(start+510005,REV1_UNAVAILABLE,0);
  fix.millis+=2;
  assert(publish(start+520000)==EpochResult::Advanced);
  checkWired(start+520001,REV1_VALID,1);

  // The receiver may send a void GGA before or after an active RMC at the
  // same UTC. The raw RMC remains active in the file, while live data withdraws.
  GgaEpoch conflicting;
  GgaData voidGga{};
  voidGga.utc_ms = ++fix.millis;
  uint64_t at = start+530000;
  assert(conflicting.observe(voidGga,at));
  assert(conflicting.reportsNoFix(fix.millis,at));
  assert(!conflicting.reportsNoFix(fix.millis+1,at));
  voidGga.utc_ms += 100;
  assert(conflicting.observe(voidGga,at+5000));
  assert(conflicting.reportsNoFix(fix.millis,at+10000));  // Buffered earlier rejection survives.
  auto advanced = rmcEpoch.observe(fix,at+10000);
  assert(advanced==EpochResult::Advanced && fix.valid);
  wired::updateRmc(fix,advanced,at+10000,conflicting.reportsNoFix(fix.millis,at+10000));
  checkWired(at+10001,REV1_UNAVAILABLE,1);
  assert(conflicting.reportsNoFix(fix.millis,at+500000));
  assert(!conflicting.reportsNoFix(fix.millis,at+500001));
  assert(!conflicting.reportsNoFix(fix.millis,at+86400000000ULL));
  ++fix.millis;
  assert(publish(at+100000)==EpochResult::Advanced);
  checkWired(at+100001,REV1_VALID,1);
  voidGga.utc_ms=fix.millis;
  conflicting.observe(voidGga,at+140000);  // A late rejection can precede the latest GGA time.
  assert(conflicting.reportsNoFix(fix.millis,at+140000));
  wired::withdrawRmc(at+140000);
  checkWired(at+140001,REV1_UNAVAILABLE,1);
  assert(publish(at+150000)==EpochResult::Duplicate);
  checkWired(at+150001,REV1_UNAVAILABLE,10001);
  assert(!conflicting.reportsNoFix(fix.millis,at-1));
  racechrono::writeGgaFields(packet,false,&conflicting.sample());
  assert((packet[3]>>6)==0 && packet[12]==0xFF && packet[13]==0xFF);

  PpsCadence pulses;
  uint64_t pulse=start;
  assert(!pulses.plausible(start));
  for (uint32_t count=1;count<=3;++count) {
    pulse+=1000000;
    pulses.observe(pulse,1000000,1);
    assert(pulses.plausible(pulse)==(count==3));
  }
  assert(pulses.plausible(pulse+2500000) && !pulses.plausible(pulse+2500001));
  assert(!pulses.plausible(pulse-1) && !rmcEpoch.fresh(pulse));
  pulses.observe(pulse+2000000,1000000,2);
  assert(!pulses.plausible(pulse+2000000));
  // A date-free receiver can return after more than half a day of silence.
  assert(ingest("GNGGA,230000.000,,,,,2,12,1.5,10,M,,,,",start+50000000000ULL));
}
"""


class GgaQuality(unittest.TestCase):
    def test_from_receiver_to_phone_and_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            binary = root / "gga"
            src = BASE / "cca_telemetry/src"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(src),
                            str(src / "gps_nmea.cpp"), str(src / "protocol/live.cpp"), "-x", "c++", "-", "-o", str(binary)],
                           input=PROGRAM, text=True, check=True)
            card = root / "12345678.GR1"
            card.write_bytes(subprocess.check_output([binary]))
            result = subprocess.run([sys.executable, str(BASE / "tools/read_session.py"),
                                     "--family", str(card)], capture_output=True, text=True, check=True)
            rows = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual(len(rows), 10)
            self.assertEqual((rows[1]["utc_ms_of_day"], rows[1]["hdop"], rows[1]["altitude_m"]),
                             (86399900, 1.23, -12.345))
            self.assertEqual(rows[2]["satellites"], 11)
            self.assertEqual(rows[4]["satellites"], 0)
            self.assertIsNone(rows[4]["altitude_m"])
            self.assertEqual(rows[6]["hdop"], 30.02)
            self.assertIsNone(rows[7]["utc_ms_of_day"])
            self.assertEqual(rows[8]["satellites"], 63)
            self.assertEqual(rows[9]["fix_quality"], 2)

    def test_invalid_payload_stops_recovery(self):
        for flags, utc, alt, sats, reserved in [(9, 0, 0, 8, 0), (1, 86400000, 0, 8, 0),
                                                 (0, 0, 0, 0, 0), (1, 100, 0, 100, 0),
                                                 (1, 100, 0, 8, 1)]:
            with self.subTest(flags=flags, utc=utc, alt=alt, sats=sats, reserved=reserved):
                body = struct.pack("<3sBIQIiBHB", b"GG1", flags, 1, 0, utc, alt, sats, 12, reserved)
                with self.assertRaisesRegex(ValueError, "invalid GGA"):
                    read_session.decode(body + struct.pack("<I", zlib.crc32(body)))


if __name__ == "__main__":
    unittest.main()
