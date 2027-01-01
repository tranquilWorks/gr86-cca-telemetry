#pragma once
#include <Arduino.h>
#include <cstdio>
#include <cstring>
#include "bench_wire.h"

namespace route_io {
// Owned by the controls task. Back-to-back HWCDC writes can splice a
// diagnostic into a USB SIM reply. Send one block per pass, with complete
// protocol records first. Never hold up the physical UART for diagnostics.
class RouteUsb {
    uint8_t data[2048]{};
    size_t frames = 0, text = 0;
    static constexpr size_t split = 1024;
public:
    bool enabled = false;
    int availableForWrite() const { return int(split - frames); }
    void write(const uint8_t* p, size_t n) {
        if (n > split - frames) return;
        memcpy(data + frames, p, n);
        frames += n;
    }
    template<class... Args>
    void report(const char* format, Args... args) {
        if (!enabled) { Serial.printf(format, args...); return; }
        const size_t free = sizeof(data) - split - text;
        int n = snprintf(reinterpret_cast<char*>(data + split + text), free, format, args...);
        if (n > 0 && size_t(n) < free) text += size_t(n);
    }
    void drain() {
        if (!frames && !text) return;
        const int room = Serial.availableForWrite();
        if (room >= int(frames + text)) {
            memmove(data + frames, data + split, text);
            frames += text;
        }
        if (frames && room >= int(frames)) Serial.write(data, frames);
        frames = text = 0;
    }
};
inline RouteUsb usbOutput;
}  // namespace route_io
