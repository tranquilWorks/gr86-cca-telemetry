#include "oil_model.h"
extern "C" int sample(double raw, double dmm, bool metered) {
    oil::Calibration cal{};
    return metered ? oil::referenceProbe(raw,dmm) : oil::excitationValid(cal,raw/oil::kNominalGain);
}
