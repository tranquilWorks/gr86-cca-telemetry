#pragma once
#include "session_record.h"
#include "../oil_model.h"
#include <cstring>
#include <limits>

namespace recording {
constexpr unsigned calibrationFragments = 4;
using CalibrationGroup = std::array<Record, 1 + calibrationFragments>;

inline CalibrationGroup calibrationRecords(const oil::Calibration& cal, uint64_t timeUs) {
  static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559, "GR1 uses IEEE binary32");
  CalibrationGroup records{};
  auto& header = records[0];
  const bool bound = cal.deviceId != 0;
  header = event('K', unsigned(bound) | (unsigned(bound && oil::ready(cal)) << 1), timeUs);
  rev1_put_u32(header.data() + 16, cal.crc);
  rev1_put_u32(header.data() + 20, cal.version);
  header[24] = cal.signal.points;
  header[25] = cal.excitation.points;
  header[26] = cal.pressurePoints;
  header[27] = calibrationFragments;
  const float fields[] = {cal.signal.raw[0], cal.signal.raw[1], cal.signal.volts[0],
                          cal.signal.volts[1], cal.signal.maxError, cal.excitation.raw[0],
                          cal.excitation.raw[1], cal.excitation.volts[0], cal.excitation.volts[1],
                          cal.excitation.maxError, cal.ratio0, cal.ratio150};
  static_assert(sizeof(fields) == 12 * calibrationFragments, "GR1 calibration layout");
  for (unsigned i = 0; i < calibrationFragments; ++i) {
    auto& chunk = records[i + 1];
    chunk = event('Q', i, timeUs);
    for (unsigned j = 0; j < 3; ++j) {
      uint32_t bits;
      std::memcpy(&bits, &fields[3*i + j], sizeof(bits));
      rev1_put_u32(chunk.data() + 16 + 4*j, bits);
    }
  }
  return records;
}
}
