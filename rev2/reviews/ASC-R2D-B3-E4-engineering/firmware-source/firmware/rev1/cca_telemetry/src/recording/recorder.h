#pragma once
#include <Arduino.h>
#include <driver/twai.h>
#include "session_record.h"

namespace oil { struct Calibration; }

namespace recording {
void begin();
// False while the worker is determining the mounted-card state.
bool wireStatus(uint8_t& logging, uint8_t& sd, uint32_t& dropped, uint32_t& freeKiB);
// Return the dequeue timestamp used by both GR1 and live vehicle channels.
uint64_t capture(const twai_message_t& frame);
void capture(Record sample);
void captureCan1Diagnostics(uint64_t observedUs, uint64_t missed, uint64_t overrun,
                            uint64_t restartDiscarded, uint32_t statusReadFailures);
void captureOil(Record sample, const oil::Calibration& calibration, uint32_t revision);
void captureCan2Group(Record* records, unsigned count);
void printStatus(Print& output);
}
