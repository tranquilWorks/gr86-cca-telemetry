#pragma once
#include <cstddef>
#include <cstdint>

namespace racechrono {
// Callbacks enqueue events; only the acquisition loop mutates this state.
class Monitor {
 public:
  void subscribe(bool enabled);
  size_t next(uint64_t nowUs, uint8_t (&packet)[20]);
  void indication(bool delivered, uint64_t nowUs);
  void result(const uint8_t* payload, size_t len, uint64_t nowUs);
  void values(const uint8_t* payload, size_t len, uint64_t nowUs);
  void snapshot(bool connected, uint64_t nowUs, uint8_t (&payload)[28]) const;
  uint8_t configuredMask() const { return enabled_; }
  uint32_t rejectedEquations() const { return rejected_; }
 private:
  enum class Stage { Off, Clear, Add, Result, Run, Halt };
  void advanceField(uint64_t nowUs, bool accepted);
  void resolve(uint64_t nowUs);
  Stage stage_ = Stage::Off;
  bool pending_ = false, final_ = false, refreshing_ = false, haveRefresh_ = false;
  unsigned field_ = 0, fragment_ = 0, retries_ = 0;
  int response_ = -1;
  uint8_t enabled_ = 0, received_ = 0, valid_ = 0;
  uint32_t rejected_ = 0;
  uint64_t sent_ = 0, due_ = 0, complete_ = 0;
  void commit();
  uint8_t stagedValid_ = 0;
  bool conflict_ = false;
  int32_t staged_[5]{};
  uint64_t receipts_[5]{};
  int32_t fields_[5]{};
  uint64_t fieldReceiptUs_[5]{};
};
}
