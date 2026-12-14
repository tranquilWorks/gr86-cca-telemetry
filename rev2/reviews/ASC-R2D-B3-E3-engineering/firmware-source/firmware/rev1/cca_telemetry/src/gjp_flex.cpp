#include "gjp_flex.h"
#include <initializer_list>
#include "protocol/live.h"
#include "recording/can2_record.h"

namespace gjp {
namespace {
// GJP_IO_BOX_GEN2_OBD2_3_3_4, Gen2 passive logging port.
constexpr uint64_t timeoutUs = 1000000; // Logger policy, measured from the mapped controller SOF timestamp.
constexpr uint8_t contaminated = 1u << 1, temperatureError = 1u << 2;
constexpr uint8_t disconnected = 1u << 3, supplyError = (1u << 6) | (1u << 7);
bool active = false;
uint64_t lastUs = 0, lastLossReportUs = 0;
uint8_t faults = 0, lastPercent = 0, lastTemperatureByte = 0;
bool pairUsable = false;
}

bool selected() { return active; }

void select(bool enabled, uint64_t nowUs) {
  active = enabled;
  pairUsable = false;
  lastUs = nowUs;
  lastLossReportUs = 0;
  faults = 0;
  for (unsigned id : {REV1_CH_ETHANOL, REV1_CH_FUEL_TEMP, REV1_CH_ETHANOL_FAULTS})
    wired::update(id, 0, 0, REV1_UNAVAILABLE);
}

bool accepts(const recording::Can2Frame& frame) {
  return active && frame.id == packetId && !frame.flags && frame.dlc == 8 && frame.size == 8;
}

void observe(const recording::Can2Frame& frame, uint64_t sampleUs) {
  if (sampleUs < lastUs) return;
  const uint8_t percent = frame.data[0], status = frame.data[7];
  const bool sharedFault = status & (contaminated | disconnected | supplyError);
  const bool badPercent = percent > 100;
  faults = 0;
  if (badPercent) faults |= REV1_FLEX_FAULT_INVALID_SIGNAL;
  if (sharedFault || (status & temperatureError)) faults |= REV1_FLEX_FAULT_DEVICE_REPORTED;
  if (status & disconnected) faults |= REV1_FLEX_FAULT_SIGNAL_LOST;
  lastUs = sampleUs;
  lastPercent = percent;
  lastTemperatureByte = frame.data[1];
  pairUsable = !sharedFault && !badPercent && !(status & temperatureError);
  lastLossReportUs = 0;
  wired::update(REV1_CH_ETHANOL, percent * 100, sampleUs,
                sharedFault || badPercent ? REV1_SENSOR_FAULT : REV1_VALID);
  wired::update(REV1_CH_FUEL_TEMP, (static_cast<int>(frame.data[1]) - 40) * 100, sampleUs,
                sharedFault || (status & temperatureError) ? REV1_SENSOR_FAULT : REV1_VALID);
  wired::update(REV1_CH_ETHANOL_FAULTS, faults, sampleUs);
}

PhoneUpdate pollPhone(uint64_t nowUs, bool connected, uint64_t sessionStartUs) {
  static bool wasActive = false, wasGood = false;
  static uint64_t previousUs = 0;
  const bool good = connected && active && pairUsable && lastUs >= sessionStartUs &&
                    nowUs >= lastUs && nowUs - lastUs <= timeoutUs;
  const PhoneUpdate update{active != wasActive || (wasGood && !good),
                           good && (!wasGood || lastUs != previousUs),
                           {lastPercent, lastTemperatureByte}};
  wasActive = active;
  wasGood = good;
  previousUs = lastUs;
  return update;
}

void service(uint64_t nowUs) {
  if (!active || nowUs < lastUs || nowUs - lastUs <= timeoutUs) return;
  if (lastLossReportUs && nowUs - lastLossReportUs < timeoutUs) return;
  wired::update(REV1_CH_ETHANOL_FAULTS, faults | REV1_FLEX_FAULT_SIGNAL_LOST, nowUs);
  lastLossReportUs = nowUs;
}
}
