#pragma once
#include "can_record.h"
#include "../board.h"
#include "../analog_scan.h"
#include "../gps_nmea.h"
#include "../edge_queue.h"
#include <cmath>

namespace recording {
// GR1 records retain the 32-byte GC1 geometry. Only the storage worker
// calculates CRC, after the acquisition owner has assigned the sequence.
inline Record event(char kind, uint8_t flags, uint64_t monoUs) {
  Record bytes{};
  bytes[0] = 'G';
  bytes[1] = kind;
  bytes[2] = '1';
  bytes[3] = flags;
  rev1_put_u64(bytes.data() + 8, monoUs);
  return bytes;
}

inline Record flexEdgeRecord(const flex_input::Edge& edge) {
  Record bytes=event('E',edge.level,edge.timeUs);
  rev1_put_u32(bytes.data()+16,edge.ordinal);
  rev1_put_u32(bytes.data()+20,edge.priorUs);
  rev1_put_u16(bytes.data()+24,edge.generation);
  rev1_put_u16(bytes.data()+26,edge.droppedBefore);
  return bytes;
}

inline Record flexStoppedLossRecord(const flex_input::StoppedLoss& loss) {
  Record bytes = event('X', 0, loss.lastObservedUs);
  rev1_put_u32(bytes.data() + 16, loss.nextOrdinal);
  rev1_put_u32(bytes.data() + 20, loss.count);
  rev1_put_u16(bytes.data() + 24, loss.generation);
  return bytes;
}

inline Record headerRecord(uint64_t timeUs, uint64_t sourceId, bool stamped) {
  Record bytes = event('H', stamped, timeUs);
  rev1_put_u64(bytes.data() + 16, sourceId);
  rev1_put_u16(bytes.data() + 24, board::pcbProfile);
  rev1_put_u16(bytes.data() + 26, board::harnessContract);
  return bytes;
}

inline Record adcRecord(analog::Input input, const analog::Sample& sample, bool usable,
                        uint64_t readUs) {
  // A conversion is retrieved or abandoned within 5 ms. Subtraction in the
  // low 32 bits preserves a start just before micros() wrapped.
  const uint32_t age = static_cast<uint32_t>(readUs) - sample.startUs;
  Record bytes = event('A', static_cast<uint8_t>(input), readUs - age);
  rev1_put_u16(bytes.data() + 16, static_cast<uint16_t>(sample.code));
  bytes[18] = usable;
  bytes[19] = analog::reg0(input);
  rev1_put_u32(bytes.data() + 20, age);
  bytes[24] = analog::reg1(input);
  return bytes;
}

inline Record imuRecord(uint64_t readUs, const uint8_t (&word)[7], uint16_t fifoWords,
                        uint16_t generation, bool discontinuity) {
  Record bytes = event('I', discontinuity, readUs);
  for (unsigned i = 0; i < sizeof(word); ++i) bytes[16 + i] = word[i];
  rev1_put_u16(bytes.data() + 24, fifoWords);
  rev1_put_u16(bytes.data() + 26, generation);
  return bytes;
}

// Snapshot at calculation, never consult the live ADC scan at publication.
struct OilInputs {
  uint64_t calculated=0;
  uint32_t revision=0;
  analog::Sample signal{}, reference{};
  float rawPsi=NAN;
  bool initialized=false;
  uint32_t age(const analog::Sample& s, uint64_t at) const {
    if (!calculated || !s.present || at<calculated) return UINT32_MAX;
    uint32_t dt=uint32_t(calculated)-s.startUs;
    if(dt>calculated || at-calculated>=UINT32_MAX-dt) return UINT32_MAX;
    return dt+uint32_t(at-calculated);
  }
  void describe(Record* rows, float alpha) const {
    rows[0]=event('J', initialized, calculated);
    rev1_put_u32(rows[0].data()+16,age(signal,calculated));
    rev1_put_u32(rows[0].data()+20,age(reference,calculated));
    rev1_put_u32(rows[0].data()+24,revision);
    rows[1]=event('W',std::isfinite(rawPsi),calculated);
    rev1_put_u16(rows[1].data()+16,signal.code);
    rev1_put_u16(rows[1].data()+18,reference.code);
    const int32_t raw=std::isfinite(rawPsi)?int32_t(std::round(rawPsi*1000)):INT32_MIN;
    rev1_put_u32(rows[1].data()+20,raw);
    rev1_put_u32(rows[1].data()+24,uint32_t(alpha*1000000+.5f));
  }
};

inline Record oilRecord(uint64_t timeUs, uint8_t faults, uint16_t tenthsPsi,
                        uint32_t sampleAgeUs, uint32_t calibrationCrc) {
  Record bytes = event('O', faults, timeUs);
  rev1_put_u16(bytes.data() + 16, faults ? UINT16_MAX : tenthsPsi);
  rev1_put_u32(bytes.data() + 20, sampleAgeUs);
  rev1_put_u32(bytes.data() + 24, calibrationCrc);
  return bytes;
}

inline Record ppsRecord(uint64_t edgeUs, uint32_t elapsedUs, uint32_t pending,
                        uint32_t edgeCount, bool cadenceGood) {
  Record bytes = event('P', cadenceGood, edgeUs);
  rev1_put_u32(bytes.data() + 16, elapsedUs);
  rev1_put_u32(bytes.data() + 20, pending);
  rev1_put_u32(bytes.data() + 24, edgeCount);
  return bytes;
}

inline Record utcRecord(uint64_t arrivalUs, const gps::RmcData& rmc, uint32_t epoch) {
  Record bytes = event('T', rmc.valid, arrivalUs);
  bytes[2]='2'; // provisional until the matching GZ1 arrives
  const uint32_t date = rmc.year * 10000 + rmc.month * 100 + rmc.day;
  const uint32_t ms = ((rmc.hour * 60 + rmc.minute) * 60 + rmc.second) * 1000 + rmc.millis;
  rev1_put_u32(bytes.data() + 16, date);
  rev1_put_u32(bytes.data() + 20, ms);
  rev1_put_u32(bytes.data() + 24, epoch);
  return bytes;
}

// Retain the original date, time and epoch even if a second talker
// omits fields. Interrupted or lost acknowledgments leave GT2 untrusted.
class PendingFix {
  Record key{};
  bool pending=false;
 public:
  void begin(const Record& utc) { key=utc; pending=utc[3]!=0; }
  bool finish(uint64_t at,bool valid, Record& out){
    if(!pending) return false;
    pending=false;
    out=event('Z',valid,at);
    for(unsigned i=16;i<28;++i) out[i]=key[i];
    return true;
  }
};

// A second talker may retract a previously confirmed fix. Preserve the
// recorded key, including the mount token. A void is terminal for that key.
class ConfirmedFixes {
  struct Entry { Record key{}; uint32_t mount=0; };
  Entry recent[16]{};
  unsigned next=0;
 public:
  void remember(const Record& confirmation, uint32_t mount) {
    recent[next++ % 16]={confirmation,mount};
  }
  bool withdraw(const gps::RmcData& rmc,uint32_t tod,uint64_t now,
                Record& out,uint32_t& mount) {
    const uint32_t date=rmc.year*10000+rmc.month*100+rmc.day;
    for (auto& e:recent) {
      const auto* key=e.key.data();
      const uint64_t t=rev1_get_u64(key+8);
      if (!e.mount || now<t || now-t>500000 || rev1_get_u32(key+20)!=tod ||
          (rmc.has_date && rev1_get_u32(key+16)!=date)) continue;
      out=e.key;
      out[3]=0;
      rev1_put_u64(out.data()+8,now);
      mount=e.mount;
      e.mount=0;
      return true;
    }
    return false;
  }
};

inline Record ggaRecord(uint64_t arrivalUs, const gps::GgaData& gga) {
  Record bytes = event('G', static_cast<uint8_t>(gga.fix_quality), arrivalUs);
  rev1_put_u32(bytes.data() + 16, gga.utc_ms);
  const double mm = gga.altitude_m * 1000.0;
  const bool altitude = gga.fix_quality && gga.has_altitude && std::isfinite(mm) &&
                        mm >= -double(INT32_MAX) && mm <= double(INT32_MAX);
  rev1_put_i32(bytes.data() + 20, altitude ? static_cast<int32_t>(std::llround(mm)) : INT32_MIN);
  bytes[24] = gga.has_sats ? static_cast<uint8_t>(gga.sats) : 0xff;
  rev1_put_u16(bytes.data() + 25, gga.has_hdop ? static_cast<uint16_t>(std::lround(gga.hdop * 100)) : 0xffff);
  return bytes;
}

inline Record positionRecord(uint64_t arrivalUs, const gps::RmcData& rmc, uint32_t epoch) {
  Record bytes = event('L', rmc.valid, arrivalUs);
  rev1_put_i32(bytes.data() + 16, rmc.valid ? static_cast<int32_t>(std::llround(rmc.latitude_deg * 1e7)) : INT32_MIN);
  rev1_put_i32(bytes.data() + 20, rmc.valid ? static_cast<int32_t>(std::llround(rmc.longitude_deg * 1e7)) : INT32_MIN);
  rev1_put_u32(bytes.data() + 24, epoch);
  return bytes;
}

inline Record velocityRecord(uint64_t arrivalUs, const gps::RmcData& rmc, uint32_t epoch) {
  Record bytes = event('V', rmc.valid, arrivalUs);
  // Millimetres/second and millidegrees. UTC-accepted void fixes retain no velocity.
  const double mmps = rmc.speed_kmh / 3.6 * 1000.0;
  const bool speed = rmc.valid && std::isfinite(mmps) && mmps >= 0 && mmps <= INT32_MAX;
  const bool course = rmc.valid && std::isfinite(rmc.course_deg) && rmc.course_deg >= 0 && rmc.course_deg < 360;
  rev1_put_i32(bytes.data() + 16, speed ? static_cast<int32_t>(std::llround(mmps)) : INT32_MIN);
  const int32_t bearing = course ? static_cast<int32_t>(std::llround(rmc.course_deg * 1000.0)) % 360000 : INT32_MIN;
  rev1_put_i32(bytes.data() + 20, bearing);
  rev1_put_u32(bytes.data() + 24, epoch);
  return bytes;
}
}
