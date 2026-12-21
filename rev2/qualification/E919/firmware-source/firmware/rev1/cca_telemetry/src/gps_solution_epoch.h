#pragma once
#include "gps_nmea.h"

namespace gps {
constexpr uint32_t kRmcFreshUs = 500000;
enum class EpochResult : uint8_t { Missing, First, Advanced, Duplicate, Backward, Reacquired };

// Separate solution time from serial reception time. The RMC parser validates
// dates in 2000..2099. Keep the accepted epoch across automatic baud probes so a
// stuck receiver cannot repeatedly renew an old solution by being reprobed.
class SolutionEpoch {
 public:
  EpochResult observe(const RmcData& rmc, uint64_t arrivalUs, bool ggaNoFix = false) {
    if (!rmc.has_time) return EpochResult::Missing;
    if (!rmc.has_date) {
      // A second talker can withdraw the current solution without a date.
      // Never advance the clock, infer a day or renew the receipt timestamp.
      const uint32_t tod = ((rmc.hour * 60 + rmc.minute) * 60 + rmc.second) * 1000 + rmc.millis;
      if (!rmc.valid && fresh(arrivalUs) && lastEpoch_ % 86400000u == tod)
        return EpochResult::Duplicate;
      return EpochResult::Missing;
    }
    const uint32_t years = static_cast<uint32_t>(rmc.year - 2000);
    const uint16_t precedingMonthDays[] = {0,31,59,90,120,151,181,212,243,273,304,334};
    const uint32_t days = 365u * years + (years + 3u) / 4u +
        precedingMonthDays[rmc.month - 1] + (rmc.day - 1) +
        ((rmc.year % 4 == 0 && rmc.month > 2) ? 1u : 0u);
    const uint64_t epoch = uint64_t(days) * 86400000u +
        uint32_t(rmc.hour) * 3600000u + uint32_t(rmc.minute) * 60000u +
        uint32_t(rmc.second) * 1000u + uint32_t(rmc.millis);
    if (haveEpoch_ && epoch == lastEpoch_) return EpochResult::Duplicate;
    const bool positioned = rmc.valid && !ggaNoFix;
    EpochResult result = haveEpoch_ ? EpochResult::Advanced : EpochResult::First;
    if (haveEpoch_ && epoch < lastEpoch_) {
      // A void clock can jump forward before a usable position arrives. The
      // corrected date may precede that clock, but must advance the last fix.
      if (!positioned || (lastPositionEpoch_ != UINT64_MAX && epoch <= lastPositionEpoch_))
        return EpochResult::Backward;
      result = EpochResult::Reacquired;
    }
    if (positioned) lastPositionEpoch_ = epoch;
    haveEpoch_ = true;
    lastEpoch_ = epoch;
    arrivalUs_ = arrivalUs;
    return result;
  }

  bool fresh(uint64_t nowUs) const {
    return haveEpoch_ && nowUs >= arrivalUs_ && nowUs - arrivalUs_ <= kRmcFreshUs;
  }
  uint64_t arrivalUs() const { return arrivalUs_; }

 private:
  uint64_t arrivalUs_ = 0;
  bool haveEpoch_ = false;
  uint64_t lastEpoch_ = 0;
  uint64_t lastPositionEpoch_ = UINT64_MAX;
};
// Cadence describes the electrical input. A recent, accepted RMC supplies
// separate UTC evidence. Neither measurement establishes the PPS-to-UTC phase.
class PpsCadence {
 public:
  void observe(uint64_t edgeUs, uint32_t intervalUs, uint32_t pending) {
    edgeUs_ = edgeUs;
    if (pending == 1 && intervalUs >= 900000 && intervalUs <= 1100000) {
      if (goodIntervals_ < 3) ++goodIntervals_;
    } else {
      goodIntervals_ = 0;
    }
  }
  bool plausible(uint64_t nowUs) const {
    return goodIntervals_ >= 3 && nowUs >= edgeUs_ && nowUs - edgeUs_ <= 2500000;
  }
  uint64_t edgeUs() const { return edgeUs_; }

 private:
  uint64_t edgeUs_ = 0;
  uint8_t goodIntervals_ = 0;
};

// GGA has a time of day but no date. Keep its observation timestamp across
// duplicates, including repeated sentences after a serial reprobe.
class GgaEpoch {
 public:
  bool observe(const GgaData& next, uint64_t arrivalUs) {
    constexpr uint32_t dayMs = 86400000;
    if (next.utc_ms >= dayMs) return false;
    // GGA has no date. A UART read can drain several GGA sentences before the
    // corresponding RMCs. Keep retractions independently of positive quality age.
    if (!next.fix_quality) {
      auto* slot = &noFix_[0];
      for (auto& entry : noFix_) {
        if (entry.utc == next.utc_ms) {
          slot = &entry;
          break;
        }
        if (entry.utc == kMissingUtcMs ||
            (slot->utc != kMissingUtcMs && entry.receiptUs < slot->receiptUs)) slot = &entry;
      }
      *slot = {arrivalUs, next.utc_ms};
    }
    if (sample_.utc_ms != kMissingUtcMs) {
      const uint32_t forward = (next.utc_ms + dayMs - sample_.utc_ms) % dayMs;
      if (forward == 0) {
        if (sample_.fix_quality && !next.fix_quality) {
          sample_ = GgaData{};
          sample_.utc_ms = next.utc_ms;
          return true;
        }
        return false;
      }
      if (arrivalUs < arrivalUs_ ||
          (forward >= dayMs / 2 && arrivalUs - arrivalUs_ < uint64_t(dayMs) * 500))
        return false;
    }
    sample_ = next;
    arrivalUs_ = arrivalUs;
    return true;
  }

  bool matches(uint32_t rmcUtc, uint64_t nowUs) const {
    return sample_.utc_ms != kMissingUtcMs && sample_.utc_ms == rmcUtc &&
           nowUs >= arrivalUs_ && nowUs - arrivalUs_ <= 500000;
  }
  bool reportsNoFix(uint32_t rmcUtc, uint64_t nowUs) const {
    if (rmcUtc == kMissingUtcMs) return false;
    for (const auto& entry : noFix_) {
      if (entry.utc == rmcUtc && nowUs >= entry.receiptUs &&
          nowUs - entry.receiptUs <= kRmcFreshUs) return true;
    }
    return false;
  }

  const GgaData& sample() const { return sample_; }
  uint64_t arrivalUs() const { return arrivalUs_; }

 private:
  GgaData sample_{};
  struct NoFix {
    uint64_t receiptUs = 0;
    uint32_t utc = kMissingUtcMs;
  };
  // At the 10 Hz target at most six distinct solutions span the 500 ms window.
  NoFix noFix_[8]{};
  uint64_t arrivalUs_ = 0;
};
}  // namespace gps
