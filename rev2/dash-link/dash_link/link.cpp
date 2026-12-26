#include "link.h"

namespace dashlink {
bool Telemetry::receive(uint16_t characteristic, const uint8_t* data, size_t size, uint64_t now) {
    if (!data) return false;
    if (characteristic == canId) {
        if (size < 4 || size > 12) return false;
        const uint32_t pid = uint32_t(data[0]) | uint32_t(data[1]) << 8 |
                             uint32_t(data[2]) << 16 | uint32_t(data[3]) << 24;
        const uint8_t* payload = data + 4;
        switch (pid) {
        case pressurePid: {
            psiTenths.available = false;
            oilFlags = 0;
            if (size != 12) return false;
            const int word = (payload[0] << 8) | payload[1];
            oilFlags = payload[2];
            psiTenths = {word, now, !oilFlags && word <= 1500};
            break;
        }
        case rpmPid:
            rpm.available = false;
            if (size < 8) return false;
            rpm = {(payload[2] | (payload[3] << 8)) & 0x3fff, now, true};
            break;
        case temperaturesPid:
            oilC.available = coolantC.available = false;
            if (size < 8) return false;
            oilC = {payload[3] - 40, now, true};
            if (size >= 9) coolantC = {payload[4] - 40, now, true};
            break;
        default:
            return false;
        }
        ++canPackets;
        return true;
    }
    if (characteristic != gpsId) return false;
    if (size != 20) { speedCentiKmh.available = false; return false; }
    const uint32_t epoch = uint32_t(data[0]) << 16 | uint32_t(data[1]) << 8 | data[2];
    const unsigned time = epoch & 0x1fffff;  // 2 ms units within the hour.
    const unsigned speed = (data[14] << 8) | data[15];
    const bool fix = (data[3] >> 6) == 1 && speed != 0xffff && time < 1800000;
    ++gpsPackets;
    if (!fix) speedCentiKmh.available = false;
    // Repeated positions, including a corrected copy after loss of fix, cannot
    // move the expiry forward. ATT notifications are ordered within a session.
    if (haveEpoch && ((epoch >> 21) == (gpsEpoch >> 21)) && time <= (gpsEpoch & 0x1fffff))
        return true;
    if (time >= 1800000) return false;
    gpsEpoch = epoch;
    haveEpoch = true;
    if (fix) speedCentiKmh = {int32_t((speed & 0x7fff) * ((speed & 0x8000) ? 10 : 1)), now, true};
    return true;
}

const char* phaseName(Phase phase) {
    switch (phase) {
    case Phase::phone:       return "PHONE";
    case Phase::scanning:    return "SCANNING";
    case Phase::waitingPeer: return "WAITING FOR CCA";
    case Phase::ambiguous:   return "MULTIPLE CANDIDATES";
    case Phase::connecting:  return "CONNECTING";
    case Phase::configuring: return "SUBSCRIBING";
    case Phase::waitingData: return "AWAITING PACKETS";
    case Phase::streaming:   return "RECEIVING";
    case Phase::retry:       return "RETRYING";
    case Phase::radioError:  return "RADIO UNAVAILABLE";
    }
    return "UNKNOWN";
}

Gesture ModeGesture::report(unsigned contacts, uint64_t now, bool markTap) {
    if (contacts > 2) cancel();
    if (blocked) { if (!contacts) blocked = false; return Gesture::none; }
    if (contacts) {
        if (contacts == 2) two = true;
        if (!down) { down = true; pressed = now; }
        return Gesture::none;
    }
    if (!down) return Gesture::none;
    down = false;
    const auto duration = now - pressed;
    if (two) {
        two = first = false;
        if (duration >= 60 && duration <= 650) return Gesture::cycle;
        if (duration >= 2500 && duration <= 5000) return Gesture::clear;
        return Gesture::none;
    }
    if (duration < 35 || duration > 400) {
        first = false;
        return duration >= 1200 && duration <= 3000 ? Gesture::hold : Gesture::none;
    }
    if (markTap) return Gesture::tap;
    const bool pair = first && pressed - released >= 50 && now - released <= 650;
    released = now;
    first = !pair;
    return pair ? Gesture::doubleTap : Gesture::none;
}
}  // namespace dashlink
