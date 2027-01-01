#pragma once
#include <cstdint>
namespace bench {
void begin();
void step(uint64_t nowUs);
void monitor(uint64_t nowUs, uint8_t (&lap)[28]);
void oilFault(bool enabled);
void gpsLoss(bool enabled);
bool connected();
struct RadioStatus {
    bool link, gps, can, filtered, oilAllowed, rpmAllowed;
    uint32_t sessions, sent, failed;
    unsigned rpm, psi10;
};
RadioStatus radioStatus(uint64_t nowUs);
}  // namespace bench
