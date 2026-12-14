#include "live.h"
#include <initializer_list>
#include <algorithm>
#include <cmath>

namespace wired {
namespace {
constexpr Channel channels[] = {
    {1, REV1_UNIT_RPM, 0, REV1_SOURCE_OEM_CAN, "rpm", 100000},
    {2, REV1_UNIT_PASCAL, 0, REV1_SOURCE_ADC, "oil_pressure", 250000},
    {3, REV1_UNIT_CELSIUS, -2, REV1_SOURCE_OEM_CAN, "oil_temp", 500000},
    {4, REV1_UNIT_CELSIUS, -2, REV1_SOURCE_OEM_CAN, "coolant_temp", 500000},
    {7, REV1_UNIT_DEGREE, -2, REV1_SOURCE_OEM_CAN, "steering", 150000},
    {9, REV1_UNIT_METRE_PER_SECOND,-3,REV1_SOURCE_GNSS,"gps_speed", gps::kRmcFreshUs},
    {10, REV1_UNIT_PERCENT,-2,REV1_SOURCE_FLEX,"ethanol",1000000},
    {12, REV1_UNIT_DEGREE,-7,REV1_SOURCE_GNSS,"latitude", gps::kRmcFreshUs},
    {13, REV1_UNIT_DEGREE,-7,REV1_SOURCE_GNSS,"longitude", gps::kRmcFreshUs},
    {14, REV1_UNIT_METRE,-3,REV1_SOURCE_GNSS,"altitude", 1500000},
    {15, REV1_UNIT_DIMENSIONLESS,-2,REV1_SOURCE_GNSS,"hdop", 1500000},
    {16, REV1_UNIT_COUNT,0,REV1_SOURCE_GNSS,"satellites", 1500000},
    {17, REV1_UNIT_VOLT,-3,REV1_SOURCE_ADC,"oil_sensor_v", 25000},
    {18, REV1_UNIT_METRE_PER_SECOND_SQUARED,-3,REV1_SOURCE_IMU,"accel_x", 100000},
    {19, REV1_UNIT_METRE_PER_SECOND_SQUARED,-3,REV1_SOURCE_IMU,"accel_y", 100000},
    {20, REV1_UNIT_METRE_PER_SECOND_SQUARED,-3,REV1_SOURCE_IMU,"accel_z", 100000},
    {21, REV1_UNIT_RADIAN_PER_SECOND,-6,REV1_SOURCE_IMU,"gyro_x", 100000},
    {22, REV1_UNIT_RADIAN_PER_SECOND,-6,REV1_SOURCE_IMU,"gyro_y", 100000},
    {23, REV1_UNIT_RADIAN_PER_SECOND,-6,REV1_SOURCE_IMU,"gyro_z", 100000},
    {24, REV1_UNIT_VOLT,-3,REV1_SOURCE_ADC,"aux1_v", 25000},
    {25, REV1_UNIT_VOLT,-3,REV1_SOURCE_ADC,"aux2_v", 25000},
    {26, REV1_UNIT_VOLT,-3,REV1_SOURCE_ADC,"aux3_v", 25000},
    {27, REV1_UNIT_VOLT,-3,REV1_SOURCE_ADC,"sensor_exc_v", 25000},
    {28, REV1_UNIT_CELSIUS,-2,REV1_SOURCE_FLEX,"fuel_temp",1000000},
    {29, REV1_UNIT_BITMASK,0,REV1_SOURCE_FLEX,"ethanol_faults",0},
    {30, REV1_UNIT_COUNT,0,REV1_SOURCE_GNSS,"gnss_fix_qual", 1500000},
    {31, REV1_UNIT_SECOND,0,REV1_SOURCE_SYSTEM,"uptime", 0},
    {32, REV1_UNIT_COUNT, 0, REV1_SOURCE_OEM_CAN, "brake_raw", 150000}
};
constexpr size_t count = sizeof(channels) / sizeof(channels[0]);
struct Measurement {
  uint64_t at = 0;
  int32_t value = 0;
  uint8_t state = REV1_UNAVAILABLE, quality = 0;
};
Measurement latest[33]{};
}

const Channel* catalog(size_t& n) { n = count; return channels; }
bool supported(uint16_t id) {
  for (auto& ch : channels) if (ch.id == id) return true;
  return false;
}

void update(uint16_t id, double value, uint64_t at, uint8_t state, uint8_t quality) {
  if (!id || id >= 33) return;
  if (state == REV1_VALID && (!std::isfinite(value) || value < INT32_MIN || value > INT32_MAX))
    state = REV1_UNAVAILABLE;
  latest[id] = {at, state == REV1_VALID ? static_cast<int32_t>(std::llround(value)) : 0, state, quality};
}

void withdrawRmc(uint64_t observationUs) {
  for (auto id : {REV1_CH_LATITUDE, REV1_CH_LONGITUDE, REV1_CH_GPS_SPEED})
    update(id, 0, observationUs, REV1_UNAVAILABLE);
}

void updateRmc(const gps::RmcData& rmc, gps::EpochResult epoch, uint64_t arrivalUs, bool ggaNoFix) {
  const bool usable = rmc.valid && !ggaNoFix;
  if (epoch == gps::EpochResult::Duplicate && usable) return;
  const bool advanced = epoch == gps::EpochResult::First || epoch == gps::EpochResult::Advanced ||
                        epoch == gps::EpochResult::Reacquired;
  if (!advanced || !usable) {
    withdrawRmc(arrivalUs);
    return;
  }
  update(REV1_CH_LATITUDE, rmc.has_latitude ? rmc.latitude_deg * 1e7 : NAN, arrivalUs);
  update(REV1_CH_LONGITUDE, rmc.has_longitude ? rmc.longitude_deg * 1e7 : NAN, arrivalUs);
  update(REV1_CH_GPS_SPEED, rmc.speed_kmh * (1000.0 / 3.6), arrivalUs);
}

void invalidateVehicle() {
  for (auto& ch : channels)
    if (ch.source == REV1_SOURCE_OEM_CAN) latest[ch.id] = {};
}

void invalidateAnalog() {
  for (auto& ch : channels) {
    if (ch.source == REV1_SOURCE_ADC) latest[ch.id] = {0,0,REV1_SENSOR_FAULT,0};
  }
}

void sample(uint16_t id, uint64_t nowUs, uint8_t* out) {
  rev1_put_u16(out,id);
  Measurement m{};
  for (auto& ch : channels) {
    if (ch.id != id) continue;
    m = latest[id];
    if (id == REV1_CH_UPTIME) m = {nowUs,static_cast<int32_t>(nowUs / 1000000),REV1_VALID,0};
    if (m.at && nowUs >= m.at && m.state == REV1_VALID && ch.staleUs && nowUs - m.at > ch.staleUs)
      m.state = REV1_STALE;
    break;
  }
  const bool known = m.at <= nowUs && nowUs-m.at < REV1_AGE_UNKNOWN && (m.at || id == REV1_CH_UPTIME);
  if (!known && m.state == REV1_VALID) m.state = REV1_UNAVAILABLE;
  out[2] = m.state; out[3] = m.quality;
  rev1_put_i32(out+4, m.value);
  rev1_put_u32(out+8, known ? static_cast<uint32_t>(nowUs-m.at) :
                REV1_AGE_UNKNOWN);
}
}
