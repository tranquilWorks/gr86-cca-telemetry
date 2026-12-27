#pragma once
#include <cstdint>

namespace status_io {
struct PowerStatus {
  bool valid;
  bool lineGood;
  bool efuseReleased;
};
void service(uint32_t nowMs);
PowerStatus power(uint32_t nowMs);
void setIndicators(bool gps, bool fix, bool canRx, bool ble, bool oilValid, bool system);
}
