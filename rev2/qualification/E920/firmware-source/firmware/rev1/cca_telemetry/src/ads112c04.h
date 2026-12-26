#pragma once
#include "analog_scan.h"

namespace analog {
void begin();
Input service();  // InputCount means no completed conversion.
// Call after consuming a completed sample. Never consumes a pending result.
bool armNext();
void discardSignalInputs();
const Scan& latest();
uint32_t failures();
uint32_t crcFailures();
uint32_t configurationFailures();
}
