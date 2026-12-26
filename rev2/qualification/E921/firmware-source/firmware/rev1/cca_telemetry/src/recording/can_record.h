#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include "../protocol/rev1_wire.h"

namespace recording {
// Only the explicitly encoded bytes are persistent. Queue entries are native.
struct Frame {
  uint64_t receivedUs;
  uint32_t sequence;
  uint32_t identifier;
  uint8_t dlc;
  bool extended;
  bool remote;
  uint8_t data[8];
};

using Record = std::array<uint8_t, 32>;

inline Record canRecord(const Frame& frame) {
  Record bytes{};
  bytes[0] = 'G';
  bytes[1] = 'C';
  bytes[2] = '1';
  bytes[3] = frame.dlc;
  rev1_put_u32(bytes.data() + 4, frame.sequence);
  rev1_put_u64(bytes.data() + 8, frame.receivedUs);
  const uint32_t flags = (frame.extended ? 0x80000000u : 0u) |
                         (frame.remote ? 0x40000000u : 0u);
  rev1_put_u32(bytes.data() + 16, frame.identifier | flags);
  if (!frame.remote && frame.dlc <= sizeof(frame.data))
    memcpy(bytes.data() + 20, frame.data, frame.dlc);
  return bytes;
}

inline void seal(Record& bytes) {
  rev1_put_u32(bytes.data() + 28, rev1_crc32_ieee(bytes.data(), 28));
}

// GH2 keeps each record's 28 payload bytes and appends a CRC over
// LE32(previous checksum) followed by this payload. The first file and
// each continuation declare the incoming state in their standalone header.
inline uint32_t sealChained(Record& record, uint32_t previous) {
  uint8_t message[32];
  rev1_put_u32(message, previous);
  memcpy(message + 4, record.data(), 28);
  const uint32_t crc = rev1_crc32_ieee(message, sizeof(message));
  rev1_put_u32(record.data() + 28, crc);
  return crc;
}

inline Record encode(const Frame& frame) {
  Record bytes = canRecord(frame);
  seal(bytes);
  return bytes;
}
}
