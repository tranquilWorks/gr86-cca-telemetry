#pragma once
#include <cstdint>

namespace flex_input {
struct Edge {
  uint64_t timeUs;
  uint32_t ordinal,priorUs;
  uint16_t generation,droppedBefore;
  bool level;
};

struct StoppedLoss {
  uint64_t lastObservedUs;
  uint32_t nextOrdinal, count;
  uint16_t generation;
};

// The caller serializes push/pop. Timestamp every observed GPIO edge, including
// those lost to a full queue, so the next measured interval has a defined source.
class EdgeQueue {
 public:
  void arm() {
    head_=size_=0;
    droppedBefore_=0;
    ordinal_=0;
    havePrior_=false;
    ++generation_;
  }
  __attribute__((always_inline)) inline void push(uint64_t timeUs,bool level) {
    const uint64_t interval=timeUs-prior_;
    const uint32_t width=havePrior_ && interval<UINT32_MAX ? uint32_t(interval) : UINT32_MAX;
    prior_=timeUs;
    havePrior_=true;
    const uint32_t ordinal=ordinal_++;
    if (size_==capacity) {
      if (droppedBefore_ != UINT32_MAX) ++droppedBefore_;
      ++drops_;
      return;
    }
    const auto missed = static_cast<uint16_t>(droppedBefore_ > UINT16_MAX ? UINT16_MAX : droppedBefore_);
    items_[(head_+size_)%capacity]={timeUs,ordinal,width,generation_,missed,level};
    droppedBefore_=0;
    ++size_;
  }
  bool pop(Edge& out) {
    if (!size_) return false;
    out=items_[head_];
    head_=(head_+1)%capacity;
    --size_;
    return true;
  }
  // Call after detaching the ISR. Older queued edges must be recorded first.
  bool takeStoppedLoss(StoppedLoss& out) {
    if (size_ || !droppedBefore_) return false;
    out = {prior_, ordinal_, droppedBefore_, generation_};
    droppedBefore_ = 0;
    return true;
  }
  uint32_t dropped() const { return drops_; }
  uint32_t observed() const { return ordinal_; }
  uint8_t pending() const { return size_; }
 private:
  static constexpr uint8_t capacity=64;
  Edge items_[capacity]{};
  uint64_t prior_=0;
  uint32_t ordinal_=0,drops_=0,droppedBefore_=0;
  uint16_t generation_=0;
  uint8_t head_=0,size_=0;
  bool havePrior_=false;
};
}
