#pragma once
#include <Arduino.h>
#include <driver/twai.h>
#include "session_record.h"

namespace oil { struct Calibration; }

namespace recording {
void identify(uint64_t device,uint64_t boot,uint8_t reset);
void isolateAtBoot();
void begin();
// Versioned wire snapshot. Only the acquisition task calls these functions.
void storageStatus(uint8_t (&out)[32], uint32_t resets);
bool requestFile(const uint8_t* request, size_t length);
size_t collectFile(uint8_t* response);
// False while the worker is determining the mounted-card state.
bool wireStatus(uint8_t& logging, uint8_t& sd, uint32_t& dropped, uint32_t& freeKiB);
// Return the dequeue timestamp used by both GR1 and live vehicle channels.
uint64_t capture(const twai_message_t& frame);
void capture(Record sample);
uint32_t captureFix(Record (&group)[3]);
void captureDisposition(Record decision, uint32_t mount);
void captureCan1Diagnostics(uint64_t observedUs, uint64_t missed, uint64_t overrun,
                            uint64_t restartDiscarded, uint32_t statusReadFailures);
void captureOil(Record sample, const oil::Calibration& calibration, uint32_t revision, const OilInputs* inputs=nullptr, float alpha=0);
void captureCan2Group(Record* records, unsigned count);
void printStatus(Print& output);
}
