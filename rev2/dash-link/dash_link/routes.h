#pragma once
#include "dash.h"
#include "lap_timer.h"
#include "phone_monitor.h"

namespace dashlink {
struct Route {
    Dash wire;
    LapTimer timer;
    unsigned frames = 0, errors = 0, gaps = 0;
    uint32_t sequence = 0;
    uint64_t lastBatch = 0;
    uint64_t lastEpoch = 0;
    bool frame(const wired::FrameView& frame, uint64_t now, wired::Packet& reply, unsigned elapsedUs);
    void error();
    void discardLate(const wired::FrameView& msg, uint64_t now);
    void format(Mode mode, uint64_t now, const phone_monitor::Snapshot& phone,
                bool relay, const char* notice, phone_monitor::Lines& lines) const;
};
}  // namespace dashlink
