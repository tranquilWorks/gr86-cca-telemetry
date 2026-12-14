#pragma once
#include "rev1_wire.h"
#include "../gps_solution_epoch.h"
#include <cstddef>
#include <cstdint>

namespace wired {
struct Channel {
  uint16_t id;
  uint8_t unit;
  int8_t exponent;
  uint8_t source;
  const char* name;
  uint32_t staleUs;
};
const Channel* catalog(size_t& count);
bool supported(uint16_t id);
void update(uint16_t id, double scaled, uint64_t observationUs, uint8_t validity = REV1_VALID,
            uint8_t quality = 0);
void invalidateAnalog();
void invalidateVehicle();
void withdrawRmc(uint64_t observationUs);
void updateRmc(const gps::RmcData& rmc, gps::EpochResult epoch, uint64_t arrivalUs,
               bool ggaNoFix = false);
void sample(uint16_t id, uint64_t nowUs, uint8_t* out);
}
