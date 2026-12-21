#include "board.h"
#include "oil_model.h"
#include "nvs_cfg.h"
#include <Arduino.h>
#include <Preferences.h>
#include <cstddef>
namespace oil {
namespace {
uint32_t checksum(const Calibration& c) {
  uint32_t crc = 0xFFFFFFFFu;
  const auto* bytes = reinterpret_cast<const uint8_t*>(&c);
  for (size_t i = 0; i < offsetof(Calibration, crc); ++i) {
    crc ^= bytes[i];
    for (int bit = 0; bit < 8; ++bit)
      crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
  }
  return crc ^ 0xFFFFFFFFu;
}
}
bool load(Calibration& c) {
  Preferences p;
  if (!p.begin(board::settingsNamespace, true)) return false;
  Calibration loaded{};
  const size_t count = p.getBytes("oil_model", &loaded, sizeof(loaded));
  p.end();
  if (count != sizeof(loaded) || !identityMatches(loaded, ESP.getEfuseMac()) ||
      loaded.crc != checksum(loaded))
    return false;
  c = loaded;
  return true;
}
bool save(Calibration& active, Calibration candidate) {
  candidate.version = kVersion;
  candidate.reserved = active.reserved + 1u; // persistent write revision, covered by CRC
  candidate.deviceId = ESP.getEfuseMac();
  if (!candidate.deviceId) return false;
  candidate.crc = checksum(candidate);
  Preferences p;
  if (!p.begin(board::settingsNamespace, false)) return false;
  ScopedNvsWrite guard;
  const bool ok = p.putBytes("oil_model", &candidate, sizeof(candidate)) == sizeof(candidate);
  p.end();
  if (ok) active = candidate;
  return ok;
}
} // namespace oil
