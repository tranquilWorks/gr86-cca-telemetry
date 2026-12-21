#pragma once
#include <cstdint>

// Both I2C devices are serviced by the acquisition loop.
namespace sensor_bus {
bool ready(uint32_t nowUs);
}
