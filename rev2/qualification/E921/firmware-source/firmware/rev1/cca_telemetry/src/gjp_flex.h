#pragma once
#include <cstdint>

namespace recording { struct Can2Frame; }
namespace gjp {
constexpr uint32_t packetId = 1802;
void select(bool enabled, uint64_t nowUs);
bool selected();
bool accepts(const recording::Can2Frame& frame);
void observe(const recording::Can2Frame& frame, uint64_t sampleUs);
void service(uint64_t nowUs);
struct PhoneUpdate {
  bool clearSlot;
  bool publish;
  uint8_t payload[2];
};
PhoneUpdate pollPhone(uint64_t nowUs, bool connected, uint64_t sessionStartUs);
}
