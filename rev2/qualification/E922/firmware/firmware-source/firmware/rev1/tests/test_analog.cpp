#include "../cca_telemetry/src/analog_scan.h"
#include "../cca_telemetry/src/oil_model.h"
#include "../cca_telemetry/src/oil_fault_recovery.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>

int main() {
  using namespace analog;
  int count = 0;
  auto check = [&](bool ok) { assert(ok); ++count; };
  check(reg0(Oil) == 0x81 && reg0(Aux3) == 0xb1);
  check(reg0(Reference) == 0xc1 && reg0(Supply) == 0xd1);
  check(reg1(Reference) == 0xd0 && reg1(Supply) == 0xd0);
  check(reg1(Oil) == 0xd2 && reg1(Aux1) == 0xd2);
  Scan scan{};
  uint32_t started = UINT32_MAX - 1000;
  uint32_t now = started + 2000;
  check(std::isnan(scan.adcVolts(Oil, now)));
  scan.inputs[Reference] = {started, 11905, true}; // 2.97625 V at REFP
  scan.inputs[Supply] = {started, 20000, true};    // 5.000 V at AVDD
  for (auto port : {Oil, Aux1, Aux2, Aux3}) scan.inputs[port] = {started, 16384, true};
  check(scan.monitorsReady(now));
  check(std::fabs(scan.adcVolts(Supply, now) - 5.0f) < 0.0001f);
  check(std::fabs(scan.adcVolts(Oil, now) - 1.488125f) < 0.0001f);
  oil::Calibration c{};
  auto sample = [&]() {
    return oil::evaluate(scan.adcVolts(Oil, now), scan.adcVolts(Reference, now), c);
  };
  check(sample().flags & 0x20); // Uncommissioned
  c.signal = {{0.4024f, 3.6216f}, {0.5f, 4.5f}, 0.005f, 3};
  c.excitation = {{3.86304f, 4.18496f}, {4.8f, 5.2f}, 0.005f, 3};
  check(!oil::ready(c)); // Legacy board constants masquerading as v7.
  c.signal = {{0.5f*oil::kNominalGain, 4.5f*oil::kNominalGain}, {0.5f, 4.5f}, 0.0025f, 3};
  c.excitation = {{11679*.00025f, 12131*.00025f}, {4.905f, 5.095f}, 0.0025f, 3};
  check(oil::ready(c));
  auto badCal=c;
  badCal.signal.maxError=.0041f;
  check(!oil::ready(badCal));
  badCal=c;
  badCal.excitation.raw[1]+=.004f;
  check(!oil::ready(badCal));
  badCal=c;
  badCal.signal.raw[1]+=.040f;
  check(!oil::ready(badCal));
  for (auto version : {5u,6u}) {
    badCal=c;
    badCal.version=version;
    badCal.deviceId=1;
    check(!oil::ready(badCal) && !oil::identityMatches(badCal,1));
  }
  check(sample().flags == 0 && std::fabs(sample().psi - 75.0f) < 0.01f);
  check(!oil::identityMatches(c, 1));
  c.deviceId = 1;
  check(oil::identityMatches(c, 1));
  c.version = 4;
  check(!oil::identityMatches(c, 1));
  c.version = oil::kVersion;
  oil::FaultRecovery recovery{};
  scan.inputs[Reference].code = 8000;
  auto bad = sample();
  check(bad.flags & 0x10);
  check(std::isnan(recovery.apply(bad, started).psi));
  scan.inputs[Reference].code = 11905;
  check(std::isnan(recovery.apply(sample(), started).psi)); // Invalidated conversion.
  check(std::isnan(recovery.apply(sample(), started + 1).psi));
  check(std::isnan(recovery.apply(sample(), started + 1).psi)); // Duplicate.
  check(std::isnan(recovery.apply(sample(), started + 2).psi));
  check(recovery.apply(sample(), started + 3).flags == 0);
  scan.inputs[Supply].code = 18000;
  for (auto port : {Oil, Aux1, Aux2, Aux3}) check(std::isnan(scan.adcVolts(port, now)));
  scan.inputs[Supply].code = 20000;
  check(std::isnan(scan.adcVolts(Oil, started + 10001)));
  check(std::isfinite(scan.adcVolts(Aux1, started + 10001)));
  check(!scan.monitorsReady(started + 25001));
  scan.inputs[Oil].code = INT16_MAX;
  check(std::isnan(scan.adcVolts(Oil, now)));
  scan.inputs[Aux1].code = -10;
  check(std::isnan(scan.adcVolts(Aux1, now)));
  // A recovered rail cannot make a pre-fault conversion usable again.
  scan.discardSignalInputs();
  check(scan.monitorsReady(now));
  for (auto port : {Oil, Aux1, Aux2, Aux3}) check(std::isnan(scan.adcVolts(port, now)));
  scan.inputs[Oil] = {now, 16384, true};
  check(std::isfinite(scan.adcVolts(Oil, now)));
  scan.clear();
  for (auto port : {Oil, Aux1, Aux2, Aux3}) check(std::isnan(scan.adcVolts(port, now)));
  std::printf("%d Rev1 ADC and oil checks passed\n", count);
}
