#include "frame.h"
#include <cstring>

namespace wired {
namespace {
bool knownType(uint8_t type) {
  return (type >= REV1_HELLO && type <= REV1_MONITOR_LAP) || (type>=0x30 && type<=0x32) || type == REV1_COMMAND || type == REV1_ACK;
}
}
bool encode(Packet& out, const FrameView& frame) {
  out.length = 0;
  if (!knownType(frame.type) || frame.length > REV1_MAX_PAYLOAD || (frame.length && !frame.payload) || (frame.flags & ~3u)) return false;
  uint8_t raw[REV1_MAX_RAW_FRAME];
  rev1_put_u16(raw, REV1_MAGIC); raw[2] = REV1_VERSION; raw[3] = frame.type;
  rev1_put_u16(raw + 4, frame.length); rev1_put_u16(raw + 6, frame.flags);
  rev1_put_u32(raw + 8, frame.sequence); rev1_put_u64(raw + 12, frame.timeUs);
  if (frame.length) std::memcpy(raw + REV1_HEADER_SIZE, frame.payload, frame.length);
  const size_t crcAt = REV1_HEADER_SIZE + frame.length;
  rev1_put_u32(raw + crcAt, rev1_crc32_ieee(raw, crcAt));
  size_t slot = 0, at = 1;
  uint8_t code = 1;
  for (size_t i = 0; i < crcAt + REV1_CRC_SIZE; ++i) {
    if (raw[i] == 0) {
      out.bytes[slot] = code;
      slot = at++;
      code = 1;
    } else {
      out.bytes[at++] = raw[i];
      if (++code == 255) {
        out.bytes[slot] = code;
        slot = at++;
        code = 1;
      }
    }
  }
  out.bytes[slot] = code;
  out.bytes[at++] = 0;
  out.length = at;
  return true;
}

bool Decoder::feed(uint8_t byte, FrameView& out) {
  if (byte) {
    if (!discard_) {
      if (size_ == sizeof(data_)) { discard_ = true; ++errors_; }
      else data_[size_++] = byte;
    }
    return false;
  }
  const size_t n = size_;
  const bool drop = discard_;
  reset();
  if (drop || !n) return false;
  size_t src = 0, dst = 0;
  while (src < n) {
    const uint8_t code = data_[src++];
    const size_t count = code - 1;
    if (count > n - src) { ++errors_; return false; }
    for (size_t i = 0; i < count; ++i) data_[dst++] = data_[src++];
    if (code != 255 && src != n) data_[dst++] = 0;
  }
  if (dst < REV1_HEADER_SIZE + REV1_CRC_SIZE || dst > REV1_MAX_RAW_FRAME ||
      rev1_get_u16(data_) != REV1_MAGIC || data_[2] != REV1_VERSION || !knownType(data_[3]) ||
      (rev1_get_u16(data_ + 6) & ~3u) || rev1_get_u16(data_ + 4) != dst - REV1_HEADER_SIZE - REV1_CRC_SIZE ||
      rev1_get_u32(data_ + dst - 4) != rev1_crc32_ieee(data_, dst - 4)) {
    ++errors_;
    return false;
  }
  out = {data_[3], rev1_get_u16(data_ + 6), rev1_get_u32(data_ + 8), rev1_get_u64(data_ + 12),
         data_ + REV1_HEADER_SIZE, rev1_get_u16(data_ + 4)};
  return true;
}
}
