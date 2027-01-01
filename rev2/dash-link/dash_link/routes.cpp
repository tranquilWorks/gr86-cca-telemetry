#include "routes.h"
#include <cstdio>

namespace dashlink {
namespace {
bool subscribe(const wired::FrameView& poll, wired::Packet& reply, uint32_t seq,
               uint64_t now, unsigned elapsedUs) {
    constexpr uint16_t ids[] = {REV1_CH_OIL_PRESSURE, REV1_CH_RPM, REV1_CH_OIL_TEMP,
                                REV1_CH_COOLANT_TEMP, REV1_CH_GPS_SPEED, REV1_CH_GNSS_FIX_QUAL,
                                REV1_CH_LATITUDE, REV1_CH_LONGITUDE};
    uint8_t request[12 + sizeof(ids)]{};
    rev1_put_u32(request, rev1_get_u32(poll.payload));
    rev1_put_u16(request+4, REV1_SUBSCRIBE);
    rev1_put_u16(request+6, sizeof(request)-8);
    rev1_put_u16(request+8, 32);
    rev1_put_u16(request+10, sizeof(ids)/sizeof(ids[0]));
    for (unsigned i = 0; i < sizeof(ids)/sizeof(ids[0]); ++i)
        rev1_put_u16(request+12+i*2, ids[i]);
    return wired::encode(reply, {REV1_COMMAND, REV1_FLAG_REQUEST_REPLY, seq, now*1000, request, sizeof(request)}) &&
           reply.length <= rev1_get_u16(poll.payload+12) &&
           uint64_t(elapsedUs)+reply.length*40+600 <= rev1_get_u32(poll.payload+8);
}

// The timestamp in E9.20 live samples is logger observation time, reconstructed
// before Dash adds the serial transit charge. All three RMC fields must match.
bool readFix(const wired::FrameView& frame, Fix& fix) {
    const auto* b = frame.payload;
    if (frame.flags || frame.length < 4 || rev1_get_u16(b+2) ||
        frame.length != 4u + 12u*rev1_get_u16(b)) return false;
    unsigned mask = 0;
    for (unsigned i = 4; i < frame.length; i += 12) {
        const unsigned id = rev1_get_u16(b+i);
        if (id != REV1_CH_LATITUDE && id != REV1_CH_LONGITUDE &&
            id != REV1_CH_GPS_SPEED && id != REV1_CH_GNSS_FIX_QUAL) continue;
        const unsigned bit = 1u << id;
        const auto age = rev1_get_u32(b+i+8);
        if ((mask & bit) || b[i+2] != REV1_VALID || b[i+3] || age >= frame.timeUs) return false;
        const int32_t value = rev1_get_i32(b+i+4);
        if (id == REV1_CH_GNSS_FIX_QUAL) {
            if (age > 1500000 || value <= 0) return false;
        } else {
            const uint64_t epoch = frame.timeUs-age;
            if (age > 400000 || (fix.sourceUs && fix.sourceUs != epoch)) return false;
            fix.sourceUs = epoch;
            if (id == REV1_CH_LATITUDE) fix.latitude = value;
            if (id == REV1_CH_LONGITUDE) fix.longitude = value;
            if (id == REV1_CH_GPS_SPEED) fix.speedMm = value;
        }
        mask |= bit;
    }
    return mask == ((1u << REV1_CH_LATITUDE) | (1u << REV1_CH_LONGITUDE) |
                    (1u << REV1_CH_GPS_SPEED) | (1u << REV1_CH_GNSS_FIX_QUAL));
}
}  // namespace

void Route::error() {
    wire.suppressPressure();
    ++errors;
    timer.loseFix("frame");
}

// Never reply to a delayed poll or refresh a reading from a delayed batch.
// A missed update alone is not GNSS loss. Keep both 400 ms gap checks
// anchored to the last accepted fix, and still cancel on explicit fix loss.
void Route::discardLate(const wired::FrameView& msg, uint64_t now) {
    Fix fix;
    const bool sample = msg.type == REV1_SAMPLE_BATCH && msg.timeUs > lastBatch &&
                        readFix(msg,fix) && fix.sourceUs >= lastEpoch;
    const bool poll = msg.type == REV1_COMMAND && msg.flags == REV1_FLAG_REQUEST_REPLY &&
                      msg.length == 16 && rev1_get_u16(msg.payload+4) == REV1_POLL &&
                      rev1_get_u16(msg.payload+6) == 8;
    if ((!sample && !poll) || !timer.fresh(now)) {
        error();
        return;
    }
    wire.suppressPressure();
    ++errors;
}

bool Route::frame(const wired::FrameView& msg, uint64_t now, wired::Packet& reply, unsigned elapsedUs) {
    if (frames++ && msg.sequence != sequence+1) ++gaps;
    sequence = msg.sequence;
    const auto oldBoot = wire.boot;
    const bool connected = wire.known && uint32_t(now)-wire.lastHello <= 1800;
    const bool send = wire.frame(msg,uint32_t(now),reply,elapsedUs);
    if (!wire.known || !connected || wire.boot != oldBoot) {
        timer.loseFix(wire.boot != oldBoot ? "boot" : "hello");
        lastBatch = lastEpoch = 0;
    }
    if (send && !wire.joined)
        return subscribe(msg,reply,wire.seq-1,now,elapsedUs);
    if (msg.type != REV1_SAMPLE_BATCH || !wire.known || !wire.joined || !connected) return send;
    Fix fix;
    if (msg.timeUs <= lastBatch || !readFix(msg,fix) || fix.sourceUs < lastEpoch) {
        timer.loseFix(msg.timeUs <= lastBatch ? "batch" : "sample");
    } else if (fix.sourceUs != lastEpoch) {
        timer.receive(fix,now);
        lastEpoch = fix.sourceUs;
    }
    if (msg.timeUs > lastBatch) lastBatch = msg.timeUs;
    return send;
}

void Route::format(Mode mode, uint64_t now, const phone_monitor::Snapshot& phone,
                   bool relay, const char* notice, phone_monitor::Lines& rows) const {
    using namespace phone_monitor;
    if (mode == Mode::monitor) { phone_monitor::format(phone,now,rows); return; }
    auto data = mode == Mode::hybrid ? phone : phone_monitor::Snapshot{};
    auto put = [&](Field f, int32_t value, bool available) { data.field[f] = {value,now,available}; };
    const auto t = uint32_t(now);
    const bool joined = wire.known && wire.joined && t-wire.lastHello <= 1800;
    const bool streaming = joined && lastBatch && t-wire.data[2].at <= 250;
    const char* bus = relay ? "USB SIM" : "485";
    const bool located = joined && timer.fresh(now);
    // Hybrid accepts only lap fields from the phone. Never borrow sensor readings
    // from Monitor when the physical link drops or a wired sensor reports a fault.
    const auto& gps = wire.data[REV1_CH_GPS_SPEED];
    const uint64_t gpsAge = uint64_t(t-gps.at)*1000 + gps.age;
    put(speed, gps.value/10, joined && wire.valid(REV1_CH_GPS_SPEED,t) && gpsAge <= 500000 && gps.value >= 0);
    put(pressure, int32_t(std::lround(wire.data[2].value/100.0)),
        joined && wire.pressureVisible(t) && wire.data[2].value >= 0);
    put(rpm, wire.data[1].value, joined && wire.valid(1,t));
    if (mode == Mode::wired) {
        const bool active = located && timer.lap();
        put(lap, timer.lap(), active);
        put(current, timer.currentMs(), active);
        put(previous, timer.lastMs(), timer.lastMs() != 0);
        put(best, timer.bestMs(), timer.bestMs() != 0);
        put(delta, timer.deltaMs(), timer.haveDelta());
    }
    phone_monitor::format(data,now,rows);
    constexpr size_t n = sizeof(rows[0]);
    if (mode == Mode::hybrid) {
        std::snprintf(rows[0],n,"HYBRID %s %s / %.10s",bus,streaming ? "OK" : "WAIT",phaseName(phone.phase));
        std::snprintf(rows[7],n,"TWO FINGERS FOR WIRED");
    } else {
        std::snprintf(rows[0],n,"WIRED %s / %s",bus,!joined ? "WAITING" : !located ? "NO FIX" :
                      !timer.marked() ? "NO LINE" : timer.lap() ? "TIMING" : "ARMED");
        // Completed lap against prior best. Never present this as a live comparison.
        std::memcpy(rows[4],"LAST-BEST ",10);
        if (notice) std::snprintf(rows[7],n,"%s",notice);
        else std::snprintf(rows[7],n,"%s",timer.marked() ? "HOLD TWO TO CLEAR LINE" : "TAP TO ADD START POINT");
    }
    if (joined && !wire.pressureVisible(t)) {
        const auto validity = wire.data[2].validity;
        const char* label = validity == REV1_SENSOR_FAULT ? "OIL FAULT" :
                            validity == REV1_CONFIG_ERROR ? "OIL UNCAL" : "OIL STALE";
        const auto end = std::strlen(rows[6]);
        std::snprintf(rows[6]+end,n-end,"   %s",label);
    }
}
}  // namespace dashlink
