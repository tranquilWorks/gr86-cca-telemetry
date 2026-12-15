#include "monitor.h"
#include "protocol/rev1_wire.h"
#include <algorithm>
#include <cstring>
#include <limits>

namespace racechrono {
namespace {
// Monitor IDs 1..5. RaceChrono's time-valued equations return seconds.
constexpr const char* equations[] = {
    "channel(device(lap),lap_number)",
    "channel(device(lap),lap_time)*1000.0",
    "channel(device(lap),delta_lap_time)*1000.0",
    "channel(device(lap),previous_lap_time)*1000.0",
    "channel(device(lap),best_lap_time)*1000.0"
};
constexpr uint64_t refreshPeriod = 1000000, staleUs = 2500000;
}

void Monitor::subscribe(bool enabled) {
  if (enabled && stage_ != Stage::Off) return;
  const uint32_t historicalErrors = rejected_;
  *this = Monitor{};
  rejected_ = historicalErrors;
  if (enabled) stage_ = Stage::Clear;
}

void Monitor::advanceField(uint64_t nowUs, bool accepted) {
  if (accepted) enabled_ |= static_cast<uint8_t>(1u << field_);
  else ++rejected_;
  ++field_;
  retries_ = fragment_ = 0;
  final_ = false;
  response_ = -1;
  due_ = nowUs;
  stage_ = field_ < 5 ? Stage::Add : (enabled_ ? Stage::Run : Stage::Halt);
}

void Monitor::resolve(uint64_t nowUs) {
  if (response_ == 0) advanceField(nowUs, true);
  else if (response_ == 2 || ++retries_ > 2) advanceField(nowUs, false);
  else {
    stage_ = Stage::Add;
    fragment_ = 0;
    final_ = false;
    response_ = -1;
    due_ = nowUs + 100000;
  }
}

size_t Monitor::next(uint64_t nowUs, uint8_t (&packet)[20]) {
  if (stage_ == Stage::Off || stage_ == Stage::Halt) return 0;
  if (pending_) {
    // A late uncorrelated ATT confirmation must never advance a newer command.
    if (nowUs - sent_ > 5000000) { pending_ = false; stage_ = Stage::Halt; }
    return 0;
  }
  if (nowUs < due_) return 0;
  if (stage_ == Stage::Result) {
    resolve(nowUs);  // Application result timed out after ATT acknowledged.
    return 0;
  }
  size_t size = 1;
  if (stage_ == Stage::Clear) packet[0] = 0;
  else if (stage_ == Stage::Add) {
    const char* text = equations[field_] + fragment_ * 17;
    const size_t n = std::min<size_t>(17, std::strlen(text));
    final_ = text[n] == '\0';
    packet[0] = final_ ? 3 : 2;
    packet[1] = field_ + 1;
    packet[2] = fragment_;
    std::memcpy(packet + 3, text, n);
    size = 3 + n;
  } else {
    if (refreshing_ && nowUs - sent_ < 2 * refreshPeriod) return 0;
    if (refreshing_ && received_) valid_ &= ~4u;
    packet[0] = 4;
    refreshing_ = true;
    received_ = 0;
    due_ = nowUs + refreshPeriod;
  }
  sent_ = nowUs;
  pending_ = true;
  return size;
}

void Monitor::indication(bool delivered, uint64_t nowUs) {
  if (!pending_) return;
  pending_ = false;
  if (!delivered) {
    if (stage_ == Stage::Run) {
      if (refreshing_ && received_) valid_ &= ~4u;
      refreshing_ = false;
    }
    due_ = nowUs + 250000;
    return;
  }
  if (stage_ == Stage::Clear) stage_ = Stage::Add;
  else if (stage_ == Stage::Add) {
    if (response_ == 1 || response_ == 2 || (final_ && response_ == 0)) resolve(nowUs);
    else if (final_) { stage_ = Stage::Result; due_ = nowUs + 2000000; }
    else ++fragment_;
  }
}

void Monitor::result(const uint8_t* data, size_t len, uint64_t nowUs) {
  if ((stage_ != Stage::Add && stage_ != Stage::Result) || len < 2 || data[1] != field_ + 1) return;
  if (!((len == 2 && data[0] <= 1) || (len == 8 && data[0] == 2))) return;
  if (data[0] == 0 && !final_) return;
  response_ = data[0];
  if (!pending_) resolve(nowUs);
}

void Monitor::values(const uint8_t* data, size_t len, uint64_t nowUs) {
  if (stage_ != Stage::Run || !len || len > 20 || len % 5) return;
  uint8_t updated = 0;
  for (size_t i = 0; i < len; i += 5) {
    if (!data[i] || data[i] > 5) continue;
    const unsigned field = data[i] - 1;
    const uint8_t bit = 1u << field;
    if (!(enabled_ & bit) || nowUs < fieldReceiptUs_[field]) continue;
    updated |= bit;
    fieldReceiptUs_[field] = nowUs;
    const uint32_t raw = static_cast<uint32_t>(data[i+1]) << 24 |
                         static_cast<uint32_t>(data[i+2]) << 16 |
                         static_cast<uint32_t>(data[i+3]) << 8 | data[i+4];
    const int32_t value = static_cast<int32_t>(raw);
    const bool valid = value != INT32_MAX && value != INT32_MIN && (field == 2 || value >= 0);
    if (field == 0 && refreshing_ && (received_ & 1) && fields_[0] != value) {
      received_ &= ~4u;
      valid_ &= ~4u;
    }
    fields_[field] = valid ? value : 0;
    if (valid) valid_ |= bit; else valid_ &= ~bit;
    if (refreshing_ && nowUs >= sent_) received_ |= bit;
  }
  // A lap number and delta must come from one write or the same complete
  // requested refresh. Never borrow a field from the last lap.
  if (!refreshing_ && (updated & 5) && (updated & 5) != 5) valid_ &= ~4u;
  if (refreshing_ && received_ == enabled_) {
    refreshing_ = false;
    haveRefresh_ = true;
    complete_ = nowUs;
  }
}

void Monitor::snapshot(bool connected, uint64_t nowUs, uint8_t (&payload)[28]) const {
  const bool configured = connected && stage_ == Stage::Run;
  const uint64_t age = configured && haveRefresh_ && nowUs >= complete_ ? nowUs - complete_ : UINT64_MAX;
  const bool responsive = age <= staleUs;
  const uint16_t flags = (connected ? REV1_MONITOR_CONNECTED : 0) |
      (configured ? REV1_MONITOR_CONFIGURED : 0) | (responsive ? REV1_MONITOR_RESPONSIVE : 0);
  rev1_put_u16(payload, flags);
  uint16_t available = 0;
  for (unsigned i = 0; i < 5; ++i) {
    const uint16_t bit = 1u << i;
    const bool partial = refreshing_ && received_ && (i == 0 || i == 2);
    const bool fresh = responsive && !partial && (valid_ & bit) && nowUs >= fieldReceiptUs_[i]
                       && nowUs - fieldReceiptUs_[i] <= staleUs &&
                       (i != 2 || (nowUs - fieldReceiptUs_[i] < 1500000 &&
                         nowUs >= fieldReceiptUs_[0] && nowUs - fieldReceiptUs_[0] < 1500000));
    if (fresh) available |= bit;
    rev1_put_i32(payload + 4 + 4*i, fresh ? fields_[i] : 0);
  }
  rev1_put_u16(payload + 2, available);
  rev1_put_u32(payload + 24, age == UINT64_MAX ? REV1_AGE_UNKNOWN :
      static_cast<uint32_t>(std::min<uint64_t>(age, UINT32_MAX - 1u)));
}
}
