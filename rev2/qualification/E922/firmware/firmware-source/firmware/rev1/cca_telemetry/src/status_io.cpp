#include "status_io.h"
#include "sensor_bus.h"
#include <Arduino.h>
#include <Wire.h>

namespace status_io {
namespace {
constexpr uint8_t address = 0x38, configuration = 0x60;
uint8_t desired = 0xff, applied = 0xff, levels = 0;
uint32_t lastRead = 0, nextPoll = 0;
bool initialized = false, valid = false, attempted = false;

bool writeRegister(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}
bool readRegister(uint8_t reg, uint8_t& value) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(address, size_t{1}) != 1) return false;
  value = Wire.read();
  return true;
}
}

void setIndicators(bool gps, bool fix, bool canRx, bool ble, bool oilValid, bool system) {
  desired = static_cast<uint8_t>(~(gps | (fix << 1) | (canRx << 2) | (ble << 3) | (oilValid << 4) | (system << 7)));
}
void service(uint32_t nowMs) {
  if (attempted && static_cast<int32_t>(nowMs - nextPoll) < 0) return;
  attempted = true;
  nextPoll = nowMs + 5;
  valid = false;
  if (!sensor_bus::ready(micros())) return;
  uint8_t direction;
  if (!initialized) {
    // Load inactive-high LED levels before making P0..4 and P7 outputs. P5 and P6 remain inputs.
    if (!writeRegister(1, desired) || !writeRegister(3, configuration)) {
      nextPoll = nowMs + 50;
      return;
    }
    applied = desired;
  }
  initialized = readRegister(3, direction) && direction == configuration &&
                readRegister(0, levels) && (applied == desired || writeRegister(1, desired));
  if (initialized) {
    applied = desired;
    valid = true;
    lastRead = nowMs;
  } else {
    nextPoll = nowMs + 50;
  }
}
PowerStatus power(uint32_t nowMs) {
  return {valid && nowMs - lastRead <= 20, bool(levels & 0x20), bool(levels & 0x40)};
}
}
