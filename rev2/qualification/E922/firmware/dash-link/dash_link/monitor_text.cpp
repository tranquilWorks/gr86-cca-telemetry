#include "phone_monitor.h"
#include <cstdio>

namespace phone_monitor {
const char* phaseName(Phase phase) {
    switch (phase) {
    case Phase::radioError: return "RADIO ERROR";
    case Phase::waitingPhone: return "WAITING FOR PHONE";
    case Phase::waitingSubscription: return "ENABLE MONITOR";
    case Phase::configuring: return "ADDING CHANNELS";
    case Phase::active: return "MONITOR";
    case Phase::noChannels: return "NO CHANNELS";
    case Phase::reconnect: return "RECONNECTING";
    }
    return "UNKNOWN";
}

namespace {
constexpr size_t valueSize = 20;
void lapTime(char (&out)[valueSize], const dashlink::Reading& r, uint64_t now, bool signedDelta) {
    if (!r.fresh(now, freshMs)) { std::strcpy(out, "--"); return; }
    const auto ms = static_cast<unsigned long>(r.value < 0 ? -int64_t(r.value) : r.value);
    if (signedDelta)
        std::snprintf(out, valueSize, "%c%lu.%03lu", r.value < 0 ? '-' : '+', ms/1000, ms%1000);
    else
        std::snprintf(out, valueSize, "%lu:%02lu.%03lu", ms/60000, (ms/1000)%60, ms%1000);
}
void number(char (&out)[valueSize], const dashlink::Reading& r, uint64_t now, double scale, int places) {
    if (r.fresh(now, freshMs)) std::snprintf(out, valueSize, "%.*f", places, r.value * scale);
    else std::strcpy(out, "--");
}
}
void RpmPanel::select(Snapshot& frame, uint64_t now) {
    auto& latest = frame.field[rpm];
    const auto& prior = frame.priorRpm;
    // A 24 ms phone cadence can alias 40 ms RPM against a 30 ms
    // draw. Pick an unseen intermediate value only during its first
    // draw interval. A withdrawal, timeout or burst cannot build a queue.
    if (frame.phase == Phase::active && shown.fresh(now,101) &&
        latest.fresh(now,30) && prior.fresh(now,30) &&
        shown.at < prior.at && prior.at < latest.at &&
        shown.value != prior.value) latest = prior;
    shown = latest;
}
void format(const Snapshot& v, uint64_t now, Lines& lines, PressureSource source) {
    char a[valueSize], b[valueSize];
    constexpr auto size = sizeof(lines[0]);
    std::snprintf(lines[0], size, "RACECHRONO / %s", phaseName(v.phase));
    number(a, v.field[lap], now, 1, 0);
    const bool haveLap = v.field[lap].fresh(now, freshMs);
    const dashlink::Reading unavailable{};
    lapTime(b, haveLap ? v.field[current] : unavailable, now, false);
    std::snprintf(lines[1], size, "LAP %.10s   %.13s", a, b);
    lapTime(a, v.field[previous], now, false);
    std::snprintf(lines[2], size, "LAST      %s", a);
    lapTime(a, v.field[best], now, false);
    std::snprintf(lines[3], size, "BEST      %s", a);
    lapTime(a, haveLap ? v.field[delta] : unavailable, now, true);
    std::snprintf(lines[4], size, "DELTA     %s", a);
    // Monitor supplies no upstream timestamps. Bound local residence at
    // the draw decision and never use the longer lap timeout for sensors.
    const auto live = [&](Field id, unsigned age) {
        return v.field[id].fresh(now,age) ? v.field[id] : unavailable;
    };
    number(a, live(speed,501), now, 0.02236936292, 1);   // cm/s to mph
    if (source == PressureSource::timedWire) {
        // Route has already checked observation age, boot and sequence.
        number(b, live(pressure,41), now, 1.0 / 68.94757293, 1);
        std::snprintf(lines[5], size, "MPH %.9s   OIL PSI %.8s", a, b);
    } else {
        std::snprintf(lines[5], size, "MPH %.9s   OIL VIA WIRE", a);
    }
    number(a, live(rpm,101), now, 1, 0);
    std::snprintf(lines[6], size, "RPM       %s", a);
    std::snprintf(lines[7], size, "TWO FINGERS FOR HYBRID");
}
}  // namespace phone_monitor
