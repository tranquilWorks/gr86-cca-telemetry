#pragma once
#include "rev1_wire.h"
#include <cstddef>
#include <cstdint>

namespace wired {
struct FrameView {
  uint8_t type;
  uint16_t flags;
  uint32_t sequence;
  uint64_t timeUs;
  const uint8_t* payload;
  uint16_t length;
};

struct Packet {
  uint8_t bytes[REV1_MAX_WIRE_FRAME]{};
  size_t length = 0;
};

bool encode(Packet& out, const FrameView& frame);

class Decoder {
 public:
  // The view is valid until the next byte is fed.
  bool feed(uint8_t byte, FrameView& out);
  void reset() { size_ = 0; discard_ = false; }
  uint32_t errors() const { return errors_; }
 private:
  uint8_t data_[REV1_MAX_ENCODED_FRAME]{};
  size_t size_ = 0;
  bool discard_ = false;
  uint32_t errors_ = 0;
};
}
