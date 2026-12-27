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
    dashlink::Reading priorRpm{};
};
// One consumer per panel. Never defer pressure or change the receive clock.
struct RpmPanel {
    dashlink::Reading shown{};
    void select(Snapshot& frame, uint64_t now);
};
// Ages refer to phone writes. The Monitor API carries no acquisition timestamps.
constexpr unsigned freshMs = 2500;
const char* phaseName(Phase phase);
using Lines = char[8][34];
// The phone supplies no pressure acquisition time. Only the validated
// wired route may populate a numeric pressure cell.
enum class PressureSource { phone, timedWire };
void format(const Snapshot& data, uint64_t now, Lines& lines,
            PressureSource source = PressureSource::phone);
void begin(bool lapsOnly = false);
void service();
Snapshot snapshot();
}  // namespace phone_monitor
