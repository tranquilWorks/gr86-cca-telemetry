#pragma once
#include "link.h"

namespace phone_monitor {
enum Field { lap, current, delta, previous, best, speed, pressure, rpm, count };
enum class Phase { radioError, waitingPhone, waitingSubscription, configuring, active, noChannels, reconnect };
struct Snapshot {
    Phase phase = Phase::radioError;
    uint8_t enabled = 0;
    uint8_t rejected = 0;
    dashlink::Reading field[count]{};
    uint32_t session = 0, writes = 0;
    uint8_t exceptionId = 0;
    uint16_t exceptionType = 0, exceptionPosition = 0;
};
// Ages refer to phone writes. The Monitor API carries no acquisition timestamps.
constexpr unsigned freshMs = 2500;
const char* phaseName(Phase phase);
using Lines = char[8][34];
void format(const Snapshot& data, uint64_t now, Lines& lines);
void begin(bool lapsOnly = false);
void service();
Snapshot snapshot();
}  // namespace phone_monitor
