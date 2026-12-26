#pragma once
#include "oil_model.h"

namespace oil {
// Enter a fault immediately. Recovery needs three distinct clean conversions.
// CLI re-reads and repeated loop passes can inspect the same conversion.
class FaultRecovery {
 public:
  Reading apply(Reading raw, uint32_t sampleStartUs) {
    if (raw.flags) {
      heldFlags_ = raw.flags;
      cleanSamples_ = 0;
      // A timing fault can invalidate a previously healthy measurement.
      // Require a conversion taken after the offending sample.
      previousUs_ = sampleStartUs;
    } else if (heldFlags_ && sampleStartUs != previousUs_) {
      previousUs_ = sampleStartUs;
      if (++cleanSamples_ >= 3) {
        heldFlags_ = 0;
        cleanSamples_ = 0;
      }
    }
    if (heldFlags_) {
      raw.flags = heldFlags_;
      raw.psi = NAN;
    }
    return raw;
  }

 private:
  uint8_t heldFlags_ = 0;
  uint8_t cleanSamples_ = 0;
  uint32_t previousUs_ = 0;
};
}
