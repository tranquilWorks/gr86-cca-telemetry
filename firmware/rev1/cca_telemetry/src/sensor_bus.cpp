#include "sensor_bus.h"
#include "board.h"
#include <Wire.h>

namespace sensor_bus {
bool ready(uint32_t nowUs) {
  static bool initialized = false, attempted = false;
  static uint32_t lastAttempt = 0;
  if (!initialized && (!attempted || nowUs - lastAttempt >= 100000)) {
    attempted = true;
    lastAttempt = nowUs;
    initialized = Wire.begin(board::sda, board::scl, 400000);
    if (initialized) Wire.setTimeOut(2);
  }
  return initialized;
}
}
