#pragma once

#include <cmath>
#include <cstdint>

namespace analog {
enum Input { Oil, Aux1, Aux2, Aux3, Reference, Supply, InputCount };

// TI ADS112C04 tables 19–21. Mux codes 8..13 select AIN0..3 relative
// to AVSS, REFP/4 and AVDD/4 respectively. Always bypass the PGA.
constexpr uint8_t reg0(Input input) { return ((8u + input) << 4) | 1u; }
// 2000 SPS turbo, single-shot, gain 1. Diagnostics use internal 2.048 V.
constexpr uint8_t reg1(Input input) { return input >= Reference ? 0xd0 : 0xd2; }
constexpr float monitorVolts(int16_t code) { return code * (4.0f * 2.048f / 32768); }

struct Sample {
  uint32_t startUs = 0;
  int16_t code = 0;
  bool present = false;
  bool fresh(uint32_t now, uint32_t maxAge) const {
    return present && now - startUs <= maxAge;
  }
};

struct Scan {
  Sample inputs[InputCount]{};
  void clear() { *this = Scan{}; }
  void discardSignalInputs() {
    for (unsigned i = Oil; i <= Aux3; ++i) inputs[i].present = false;
  }

  bool monitorsReady(uint32_t now) const {
    if (!inputs[Reference].fresh(now, 25000) || !inputs[Supply].fresh(now, 25000))
      return false;
    float avdd = monitorVolts(inputs[Supply].code);
    float ref = monitorVolts(inputs[Reference].code);
    // The circuit specifies a nominal 5 V analog rail. At less than
    // 4.75 V the reviewed amplifier output headroom no longer applies.
    return avdd >= 4.75f && avdd <= 5.25f && ref >= 0.75f && ref <= avdd;
  }

  // Raw voltages at ADC pins, before connector-domain calibration.
  float adcVolts(Input input, uint32_t now) const {
    if (!monitorsReady(now)) return NAN;
    const float ref = monitorVolts(inputs[Reference].code);
    if (input == Reference) return ref;
    if (input == Supply) return monitorVolts(inputs[Supply].code);
    const Sample& sample = inputs[input];
    if (!sample.fresh(now, input == Oil ? 10000 : 25000) ||
        sample.code < 0 || sample.code == INT16_MAX) return NAN;
    return sample.code * (ref / 32768.0f);
  }
};
}
