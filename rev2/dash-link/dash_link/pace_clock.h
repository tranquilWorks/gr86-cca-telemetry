#pragma once
#include "pace.h"

namespace pace {
// The display can spend elapsed milliseconds already confirmed by the source.
// This never pushes the stopwatch past the newest received time. It does not
// touch the acquisition clock, delta, completed laps, validity, or sensor data.
struct CurrentClock {
    int64_t lap=0, raw=0, shown=0;
    uint64_t lastFrame=0, changed=0;
    uint32_t session=0;
    Mode mode{};
    bool active=false, usb=false;

    View present(View v, uint64_t now) {
        if (!v.current.available() || !v.lap.available() || v.demo) {
            active=false;
            return v;
        }
        const int64_t sample=v.current.value;
        const bool local=v.mode==Mode::wired;
        const int64_t limit=local ? 200 : 360;
        // Snap to corrections, transitions and resumes instead of playing a backlog.
        if (!active || mode!=v.mode || session!=v.session || usb!=v.usb ||
            lap!=v.lap.value || now<lastFrame || now-lastFrame>400 ||
            sample<raw || sample-raw>600 || (sample!=raw && now-changed>600)) {
            active=true;
            mode=v.mode;
            usb=v.usb;
            session=v.session;
            lap=v.lap.value;
            shown=raw=sample;
            changed=lastFrame=now;
            return v;
        }
        if (sample!=raw) {
            raw=sample;
            changed=now;
        }
        const int64_t elapsed=now-lastFrame;
        lastFrame=now;
        if (shown<raw) {
            // Track the wall clock. Gently adjust consumption as the reserve
            // fills/drains. A silent or repeated sample always stops at raw.
            const int64_t reserve=raw-shown+int64_t(now-changed);
            const int64_t target=local ? 110 : 190;
            const int64_t correction=elapsed/12;
            shown+=elapsed+(reserve>target+40 ? correction : reserve<target-40 ? -correction : 0);
            if (shown>raw) shown=raw;
            if (shown<raw-limit) shown=raw-limit;
        }
        v.current.value=shown;
        return v;
    }
};
} // namespace pace
