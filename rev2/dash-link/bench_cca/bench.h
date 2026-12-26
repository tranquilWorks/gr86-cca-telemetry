#pragma once
#include <cstdint>
namespace bench {
void begin();
void step(uint64_t nowUs);
void monitor(uint64_t nowUs, uint8_t (&lap)[28]);
void oilFault(bool enabled);
void gpsLoss(bool enabled);
bool connected();
}  // namespace bench
