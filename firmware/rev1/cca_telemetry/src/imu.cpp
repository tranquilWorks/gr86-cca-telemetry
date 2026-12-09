#include "imu.h"
#include "board.h"
#include "recording/recorder.h"
#include "sensor_bus.h"
#include "protocol/live.h"
#include <Arduino.h>
#include <Wire.h>
#include <esp_timer.h>

namespace imu {
namespace {
// LSM6DSOX, DS12814 rev 4. SA0 is grounded in the Rev1 schematic.
constexpr uint8_t address = 0x6a, whoAmI = 0x0f, ctrl3 = 0x12;
constexpr uint8_t fifoControl = 0x0a, fifoStatus = 0x3a, fifoData = 0x78;
struct Setting { uint8_t reg, value; };
constexpr Setting settings[] = {
    {ctrl3, 0x44},  // BDU and address auto-increment.
    {0x10, 0x58},   // XL 208 Hz, ±4 g.
    {0x11, 0x54},   // Gyro 208 Hz, ±500 degrees/s.
    {0x19, 0x20},   // Enable sensor timestamp counter.
    {0x07, 0x02},   // INT1 threshold of two complete FIFO words.
    {0x0d, 0x08},   // FIFO threshold on INT1, active high.
    {0x09, 0x55},   // XL and gyro each batched at 208 Hz.
};
enum class State { Identify, WaitReset, Configure, Settle, Stream };
State state = State::Identify;
uint32_t due = 0, resetStart = 0, lastPoll = 0;
constexpr uint32_t maxMotionSilenceUs = 250000;
uint32_t lastAccelWord = 0, lastGyroWord = 0, streamStalls = 0;
unsigned setting = 0;
uint16_t generation = 0, highWater = 0;
uint32_t words = 0, overruns = 0, busErrors = 0, unexpectedTags = 0;
bool discontinuity = true;
uint64_t fifoLowerBound = 0;

bool read(uint8_t reg, uint8_t* buffer, size_t count) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(address, count) != count) return false;
  for (size_t i = 0; i < count; ++i) {
    const int value = Wire.read();
    if (value < 0) return false;
    buffer[i] = static_cast<uint8_t>(value);
  }
  return true;
}

bool write(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool checkedWrite(uint8_t reg, uint8_t value) {
  uint8_t actual;
  return write(reg, value) && read(reg, &actual, 1) && actual == value;
}

void retry(uint32_t now, bool silent = false) {
  if (silent) ++streamStalls;
  else ++busErrors;
  fifoLowerBound = 0;
  for (uint16_t id=REV1_CH_ACCEL_X; id<=REV1_CH_GYRO_Z; ++id)
    wired::update(id,0,0,REV1_UNAVAILABLE);
  state = State::Identify;
  due = now + 250000;
  discontinuity = true;
}

void drain(uint32_t now) {
  // Poll occasionally even with an open/faulted INT1 connection.
  if (now - lastPoll < 1000 || (!digitalRead(board::imuInt1) && now - lastPoll < 5000)) return;
  // Count silence while the logger actually polls. A paused host may find a
  // healthy backlog, and the first four words need not include both groups.
  if (now - lastPoll >= maxMotionSilenceUs) lastAccelWord = lastGyroWord = now;
  lastPoll = now;
  const uint64_t statusStart = esp_timer_get_time();
  uint8_t status[2];
  if (!read(fifoStatus, status, sizeof(status))) { retry(now); return; }
  uint16_t available = status[0] | (static_cast<uint16_t>(status[1] & 3) << 8);
  if (available > highWater) highWater = available;
  if (status[1] & 0x48) {
    ++overruns;
    fifoLowerBound = 0;
    discontinuity = true;
  }
  // Each transaction fetches exactly one TAG + six data bytes. Keep a bound on
  // bus occupancy so conversion and CAN/GNSS servicing can run between drains.
  for (unsigned i = 0; available && i < 4; ++i, --available) {
    uint8_t word[7];
    if (!read(fifoData, word, sizeof(word))) { retry(now); return; }
    const uint8_t tag = word[0] >> 3;
    if (tag == 1 || tag == 2) {
      if (tag == 1) lastGyroWord = now;
      else lastAccelWord = now;
      // Once all words counted at a previous status read have been consumed,
      // future words entered the FIFO after that observation (unless overrun).
      // Export this conservative FIFO-arrival bound, never a fresh dequeue age.
      for (unsigned axis=0; axis<3; ++axis) {
        const auto raw = static_cast<int16_t>(word[1+axis*2] | uint16_t(word[2+axis*2])<<8);
        const uint16_t id = (tag==1 ? REV1_CH_GYRO_X : REV1_CH_ACCEL_X)+axis;
        const double scaled = tag==1 ? raw*(17.5*1000.0*3.141592653589793/180.0) :
                                       raw*(0.122*9.80665);
        wired::update(id,scaled,fifoLowerBound,fifoLowerBound ? REV1_VALID : REV1_UNAVAILABLE,
                      REV1_QUALITY_ESTIMATED);
      }
    } else if (tag != 4) ++unexpectedTags;
    recording::capture(recording::imuRecord(esp_timer_get_time(), word, available, generation, discontinuity));
    ++words;
    discontinuity = false;
  }
  if (!available) fifoLowerBound = statusStart;
  // FIFO bypass after an independent reset still ACKs every status read.
  // At 208 Hz, 250 ms spans about 52 expected words of each motion type.
  if (now - lastAccelWord >= maxMotionSilenceUs || now - lastGyroWord >= maxMotionSilenceUs)
    retry(now, true);
}
}

void begin() {
  pinMode(board::imuInt1, INPUT);
  due = micros() + 100000;
}

void service() {
  const uint32_t now = micros();
  if (state == State::Stream) { drain(now); return; }
  if (static_cast<int32_t>(now - due) < 0 || !sensor_bus::ready(now)) return;
  uint8_t value;
  switch (state) {
    case State::Identify:
      if (!read(whoAmI, &value, 1) || value != 0x6c || !write(ctrl3, 1)) { retry(now); break; }
      resetStart = now;
      due = now + 1000;
      state = State::WaitReset;
      break;
    case State::WaitReset:
      if (!read(ctrl3, &value, 1) || now - resetStart > 50000) { retry(now); break; }
      if (value & 1) { due = now + 1000; break; }
      setting = 0;
      state = State::Configure;
      break;
    case State::Configure: {
      const auto& s = settings[setting];
      if (!checkedWrite(s.reg, s.value)) { retry(now); break; }
      if (++setting == sizeof(settings) / sizeof(settings[0])) {
        state = State::Settle;
        due = now + 100000;  // FIFO remains in reset-default bypass during startup.
      }
      break;
    }
    case State::Settle:
      if (!checkedWrite(fifoControl, 0x86)) { retry(now); break; }
      ++generation;
      lastAccelWord = lastGyroWord = now;
      discontinuity = true;
      state = State::Stream;  // Continuous mode, timestamp batching at 208/8 Hz.
      break;
    case State::Stream: break;
  }
}

void printStatus(Print& out) {
  out.printf("IMU stream=%u generation=%u words=%lu fifo_high=%u overrun_polls=%lu errors=%lu stalls=%lu other_tags=%lu\n",
             state == State::Stream, generation, static_cast<unsigned long>(words), highWater,
             static_cast<unsigned long>(overruns), static_cast<unsigned long>(busErrors),
             static_cast<unsigned long>(streamStalls), static_cast<unsigned long>(unexpectedTags));
}
}
