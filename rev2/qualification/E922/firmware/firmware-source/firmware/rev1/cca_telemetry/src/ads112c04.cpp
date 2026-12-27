#include "ads112c04.h"
#include "board.h"
#include "sensor_bus.h"
#include <Arduino.h>
#include <Wire.h>

namespace analog {
namespace {
constexpr uint8_t address = 0x40;   // A0=A1=DGND
// Keep all eight conversions and limit pressure gaps to three slots,
// including the wrap from the last slot to the next pressure sample.
constexpr Input order[] = {Reference, Supply, Oil, Aux1, Aux2, Oil, Aux3, Oil};
Scan scan{}, bench{};
bool fixture = false;
uint32_t fixtureStart = 0;
size_t slot = 0;
enum class State { Retry, Start, Converting };
State state = State::Retry;
uint32_t retryAt = 0, started = 0, errorCount = 0, crcErrors = 0, configErrors = 0;
constexpr uint8_t integrityMode = 0x20;  // REG2 CRC[1:0]=10, counter and current sources off.

constexpr uint32_t maxConversionAgeUs = 5000;
bool railsHealthy() {
  return digitalRead(board::portFaultN) && digitalRead(board::coreRailsGood);
}

bool stationPins(uint32_t now) {
  return digitalRead(board::coreRailsGood) && !digitalRead(board::portFaultN) &&
         now - fixtureStart < 60000000u;
}
bool conversionAllowed(uint32_t now) {
  return fixture ? stationPins(now) : railsHealthy();
}
bool command(uint8_t cmd) {
  Wire.beginTransmission(address);
  Wire.write(cmd);
  return Wire.endTransmission() == 0;
}

bool writeRegister(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(address);
  Wire.write(static_cast<uint8_t>(0x40 | (reg << 2)));
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

// TI SBAS894A sections 8.3.13 and 8.5.5. RREG and RDATA both
// append the MSB-first CRC of the returned bytes. Command/address bytes are excluded.
bool readChecked(uint8_t cmd, uint8_t* data, size_t length) {
  Wire.beginTransmission(address);
  Wire.write(cmd);
  if (Wire.endTransmission(false) != 0 ||
      Wire.requestFrom(address, length + 2) != length + 2) return false;
  uint16_t crc = 0xffff;
  for (size_t n = 0; n < length; ++n) {
    const int byte = Wire.read();
    if (byte < 0) return false;
    data[n] = static_cast<uint8_t>(byte);
    crc ^= static_cast<uint16_t>(byte << 8);
    for (unsigned bit = 0; bit < 8; ++bit)
      crc = static_cast<uint16_t>((crc << 1) ^ ((crc & 0x8000) ? 0x1021 : 0));
  }
  const int hi = Wire.read();
  const int lo = Wire.read();
  if (hi < 0 || lo < 0) return false;
  if (crc == static_cast<uint16_t>((hi << 8) | lo)) return true;
  ++crcErrors;
  return false;
}

void retry(uint32_t now, bool countFailure) {
  scan.clear();
  bench.clear();
  slot = 0;
  state = State::Retry;
  retryAt = now + 100000;
  if (countFailure) ++errorCount;
}
}

bool setFixture(bool on) {
  const uint32_t now = micros();
  if (on && (!digitalRead(board::coreRailsGood) || digitalRead(board::portFaultN))) return false;
  fixture = on;
  fixtureStart = now;
  retry(now, false);
  return true;
}
bool fixtureActive() { return fixture && stationPins(micros()); }
const Scan& calibrationSamples() {
  if (fixture && !fixtureActive()) setFixture(false);
  return fixture ? bench : scan;
}

void begin() {
  fixture = false;
  pinMode(board::portFaultN, INPUT);
  pinMode(board::coreRailsGood, INPUT);
  pinMode(board::adcReady, INPUT);
  retry(micros(), false);  // Allow rails and ADC POR to settle.
}

Input service() {
  const uint32_t now = micros();
  if (!conversionAllowed(now)) {
    fixture = false;
    retry(now, false);
    return InputCount;
  }

  switch (state) {
    case State::Retry:
      if (static_cast<int32_t>(now - retryAt) < 0) return InputCount;
      if (!sensor_bus::ready(now) || !command(0x06) || !writeRegister(2, integrityMode)) {
        retry(now, true);
        return InputCount;
      }
      state = State::Start;
      return InputCount;
    case State::Start: {
      Input input = order[slot];
      if (!writeRegister(0, reg0(input)) || !writeRegister(1, reg1(input)) ||
          !command(0x08)) { retry(now, true); return InputCount; }
      started = micros();
      state = State::Converting;
      return InputCount;
    }
    case State::Converting: {
      if (now - started > maxConversionAgeUs) { retry(now, true); return InputCount; }
      if (digitalRead(board::adcReady)) return InputCount;
      // A shorted DRDY line must not identify an old result as a new
      // sample of the next mux input. DRDY in register 2 clears on RDATA.
      uint8_t status;
      if (!readChecked(0x28, &status, 1)) { retry(now, true); return InputCount; }
      if ((status & 0x7f) != integrityMode) {
        ++configErrors;
        retry(now, true);
        return InputCount;
      }
      if (!(status & 0x80)) return InputCount;
      // WREG acknowledges bytes without a checksum. A valid RDATA CRC can
      // still accompany the wrong input, gain or reference. Check the actual
      // converter configuration before assigning the result to a sensor.
      const Input completed = order[slot];
      uint8_t muxGain, rateReference;
      if (!readChecked(0x20, &muxGain, 1) || !readChecked(0x24, &rateReference, 1)) {
        retry(now, true);
        return InputCount;
      }
      if (muxGain != reg0(completed) || rateReference != reg1(completed)) {
        ++configErrors;
        retry(now, true);
        return InputCount;
      }
      uint8_t data[2];
      if (!readChecked(0x10, data, sizeof(data))) { retry(now, true); return InputCount; }
      // Repeated-start reads can stretch or be preempted. Sample the rail
      // monitors and conversion age again before publishing this result.
      const uint32_t received = micros();
      if (!conversionAllowed(received)) { fixture = false; retry(received, false); return InputCount; }
      if (received - started > maxConversionAgeUs) { retry(received, true); return InputCount; }
      const int16_t code = static_cast<int16_t>((data[0] << 8) | data[1]);
      (fixture ? bench : scan).inputs[completed] = {started, code, true};
      slot = (slot + 1) % (sizeof(order) / sizeof(order[0]));
      state = State::Start;
      return fixture ? InputCount : completed;
    }
  }
  return InputCount;
}

bool armNext() {
  // A completed conversion left the driver in Start. Use the regular
  // command path now, allowing DRDY to settle during other loop work.
  if (fixture || state != State::Start) return false;
  service();
  if (state != State::Converting) return false;
  if (railsHealthy()) return true;
  retry(micros(), false);
  return false;
}

void discardSignalInputs() { scan.discardSignalInputs(); }
const Scan& latest() { return scan; }
uint32_t failures() { return errorCount; }
uint32_t crcFailures() { return crcErrors; }
uint32_t configurationFailures() { return configErrors; }
}
