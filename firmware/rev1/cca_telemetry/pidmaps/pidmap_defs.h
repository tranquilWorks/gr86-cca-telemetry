#pragma once

#ifndef PIDMAPS_PIDMAP_DEFS_H
#define PIDMAPS_PIDMAP_DEFS_H

#include <stddef.h>
#include <stdint.h>

namespace pidmaps {

struct PidRule {
  uint32_t pid;
  uint8_t divider;
};

struct PidMapDefinition {
  const char *name;
  const PidRule *rules;
  size_t ruleCount;
  bool (*isCanIdWhitelisted)(uint32_t id);
  uint8_t (*policyDividerForId)(uint32_t id);
  void (*updateWired)(uint32_t id, const uint8_t* bytes, size_t length, uint64_t arrivalUs) = nullptr;
};

inline void observeVehicleFrame(const PidMapDefinition* profile, bool enabled, uint32_t id,
                                bool extended, bool rtr, const uint8_t* bytes, size_t length,
                                uint64_t arrivalUs) {
  if (enabled && profile && profile->updateWired && !extended && !rtr && bytes && length <= 8)
    profile->updateWired(id, bytes, length, arrivalUs);
}

}  // namespace pidmaps

#endif  // PIDMAPS_PIDMAP_DEFS_H

