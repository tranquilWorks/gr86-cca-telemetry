#pragma once

#include <cmath>
#include <cstdint>
#include "gps_nmea.h"

namespace racechrono {
inline uint8_t satelliteBits(bool known, int count) {
  return known && count >= 0 && count <= 62 ? static_cast<uint8_t>(count) : 0x3F;
}

// RaceChrono uses the high bit to select the coarse scale.
inline uint16_t altitudeWord(double meters) {
  if (!std::isfinite(meters) || meters < -500.0 || meters > 32266.0)
    return 0xFFFF;
  const long fine = std::lround((meters + 500.0) * 10.0);
  if (fine <= 0x7FFF) return static_cast<uint16_t>(fine);
  const long coarse = std::lround(meters + 500.0);
  if (coarse >= 0x7FFF) return 0xFFFF; // Reserved invalid encoding.
  return static_cast<uint16_t>(coarse) | 0x8000;
}

inline void writeGgaFields(uint8_t (&packet)[20], bool validFix, const gps::GgaData* gga) {
  packet[3] = (validFix ? 0x40 : 0) | satelliteBits(gga && gga->has_sats, gga ? gga->sats : 0);
  const uint16_t altitude = validFix && gga && gga->has_altitude ? altitudeWord(gga->altitude_m) : 0xFFFF;
  packet[12] = altitude >> 8;
  packet[13] = static_cast<uint8_t>(altitude);
  packet[18] = gga && gga->has_hdop && gga->hdop <= 25.4
      ? static_cast<uint8_t>(std::lround(gga->hdop * 10)) : 0xFF;
}

inline uint16_t speedWord(double kmh) {
  if (!std::isfinite(kmh) || kmh < 0.0 || kmh > 3276.6) return 0xFFFF;
  const long fine = std::lround(kmh * 100.0);
  if (fine <= 0x7FFF) return static_cast<uint16_t>(fine);
  const long coarse = std::lround(kmh * 10.0);
  if (coarse >= 0x7FFF) return 0xFFFF;
  return static_cast<uint16_t>(coarse) | 0x8000;
}

inline uint16_t bearingWord(double degrees) {
  if (!std::isfinite(degrees) || degrees < 0.0 || degrees >= 360.0)
    return 0xFFFF;
  return static_cast<uint16_t>(std::lround(degrees * 100.0) % 36000);
}
}  // namespace racechrono
