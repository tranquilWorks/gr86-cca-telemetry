#pragma once
#include "analog_scan.h"

namespace analog {
void begin();
Input service();  // InputCount means no completed conversion.
// Call after consuming a completed sample. Never consumes a pending result.
bool armNext();
// Metered station only, with the sensor eFuse physically inhibited.
// These readings are never eligible for data logging or broadcast.
bool setFixture(bool);
bool fixtureActive();
const Scan& calibrationSamples();
void discardSignalInputs();
const Scan& latest();
uint32_t failures();
uint32_t crcFailures();
uint32_t configurationFailures();
}
