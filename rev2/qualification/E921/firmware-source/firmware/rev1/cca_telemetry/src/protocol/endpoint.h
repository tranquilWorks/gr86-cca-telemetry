#pragma once
#include "frame.h"

namespace wired {
// Status is optional while the card is mounting. The Monitor payload comes
// from the BLE client's completed-refresh state on the acquisition loop.
struct State {
  uint64_t bootId;
  uint16_t capabilities;
  const uint8_t* status;
  const uint8_t* monitor;
  const uint8_t* storage=nullptr;
};

class Endpoint {
 public:
  explicit Endpoint(bool display) : display_(display) {}
  void attach();
  bool fileReply(uint64_t now,const uint8_t* data,size_t n,Packet& out) {
    return !display_ && n && frame(0x32,REV1_FLAG_RESPONSE,now,data,n,out);
  }
  bool replyPending() const { return replyType_ != 0; }
  void command(const FrameView& request, const State& state);
  bool next(uint64_t nowUs, const State& state, Packet& out);
  bool poll(uint32_t requestId, uint64_t nowUs, Packet& out);
  uint32_t drops() const { return drops_; }
  void dropped() { ++drops_; lastOil_=0; }
 private:
  uint16_t subscribe(const uint8_t* body, uint16_t size);
  uint16_t page(const uint8_t* body, uint16_t size);
  bool frame(uint8_t type, uint16_t flags, uint64_t nowUs, const uint8_t* payload, uint16_t length, Packet& out);
  uint64_t lastOil_=0;
  uint8_t previous_[REV1_MAX_SUBSCRIPTION_CHANNELS][6]{};
  uint8_t lastStorage_=255;
  uint64_t storageAt_=0;
  bool display_;
  uint32_t sequence_ = 0, drops_ = 0;
  uint64_t helloAt_ = 0, monitorAt_ = 0, samplesAt_ = 0;
  uint16_t period_ = 0, ids_[REV1_MAX_SUBSCRIPTION_CHANNELS]{};
  size_t count_ = 0, cursor_ = 0;
  uint8_t replyType_ = 0, reply_[REV1_MAX_PAYLOAD]{};
  uint16_t replyLength_ = 0;
};
}
