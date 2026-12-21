// Published Gen2 example payloads and synthetic failure/boundary cases.
#include "../cca_telemetry/pidmaps/gr86_2022.h"
#include <array>
#include <cassert>

int main() {
  const auto* profile = &pidmaps::GR86_2022;
  const uint64_t start = UINT64_C(0xffffffff);
  uint64_t now = start;
  auto observe = [&](uint32_t id, const auto& bytes, bool enabled=true, bool extended=false, bool rtr=false) {
    pidmaps::observeVehicleFrame(profile, enabled, id, extended, rtr, bytes.data(), bytes.size(), now);
  };
  auto sample = [&](uint16_t id, uint8_t validity, int32_t expected, uint32_t age) {
    uint8_t record[12]{};
    wired::sample(id, now, record);
    assert(record[2] == validity && rev1_get_i32(record+4) == expected && rev1_get_u32(record+8) == age);
  };
  const std::array<uint8_t,8> parkedRpm{0x5d,0x0b,0xc9,0x82,0x00,0x00,0x00,0xc7};
  const std::array<uint8_t,8> movingRpm{0x10,0x0d,0xfa,0x06,0x00,0x00,0x00,0xc3};
  observe(0x40, parkedRpm, false);
  observe(0x40, parkedRpm, true, true);
  observe(0x40, parkedRpm, true, false, true);
  observe(0x118, parkedRpm);
  sample(REV1_CH_RPM, REV1_UNAVAILABLE, 0, REV1_AGE_UNKNOWN);
  observe(0x40, parkedRpm);
  sample(REV1_CH_RPM, REV1_VALID, 713, 0);
  observe(0x40, movingRpm);
  now += 100000;
  sample(REV1_CH_RPM, REV1_VALID, 1786, 100000);
  ++now;
  sample(REV1_CH_RPM, REV1_STALE, 1786, 100001);
  const std::array<uint8_t,8> left{0x90,0x0d,0x13,0xfa,0x3f,0,0,0};
  const std::array<uint8_t,8> right{0x28,0x0c,0xdd,0x06,0,0,0,0};
  observe(0x138, right);
  sample(REV1_CH_STEERING, REV1_VALID, -17570, 0);
  observe(0x138, left);
  sample(REV1_CH_STEERING, REV1_VALID, 15170, 0);
  const std::array<uint8_t,8> parkedBrake{0x72,0x5a,0x00,0xe0,0x08,0x00,0xda,0x1c};
  observe(0x139, parkedBrake);
  sample(REV1_CH_BRAKE_RAW, REV1_VALID, 0, 0);
  const std::array<uint8_t,6> braking{0,0,0,0,0,173};
  observe(0x139, braking);
  sample(REV1_CH_BRAKE_RAW, REV1_VALID, 173, 0);
  assert(!wired::supported(REV1_CH_BRAKE_PRESSURE));
  const std::array<uint8_t,5> temps{0,0,0,140,30};
  observe(0x345, temps);
  sample(REV1_CH_OIL_TEMP, REV1_VALID, 10000, 0);
  sample(REV1_CH_COOLANT_TEMP, REV1_VALID, -1000, 0);
  const std::array<uint8_t,4> oneTemp{0,0,0,40};
  observe(0x345, oneTemp);
  sample(REV1_CH_OIL_TEMP, REV1_VALID, 0, 0);
  sample(REV1_CH_COOLANT_TEMP, REV1_UNAVAILABLE, 0, 0);
  const std::array<uint8_t,1> shortRpm{0};
  observe(0x40, shortRpm);
  sample(REV1_CH_RPM, REV1_UNAVAILABLE, 0, 0);
  now += 500001;
  sample(REV1_CH_OIL_TEMP, REV1_STALE, 0, 500001);
  wired::update(REV1_CH_OIL_PRESSURE, 123456, now);
  wired::invalidateVehicle();
  sample(REV1_CH_BRAKE_RAW, REV1_UNAVAILABLE, 0, REV1_AGE_UNKNOWN);
  sample(REV1_CH_OIL_TEMP, REV1_UNAVAILABLE, 0, REV1_AGE_UNKNOWN);
  sample(REV1_CH_OIL_PRESSURE, REV1_VALID, 123456, 0);
}
