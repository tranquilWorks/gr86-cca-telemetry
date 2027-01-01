#include <Arduino.h>
#include <Preferences.h>
#include <esp_timer.h>
#include <atomic>
#include "board_io.h"
#include "route_usb.h"
#include "bench_wire.h"

namespace {
using namespace dashlink;
Preferences prefs;
Mode mode = Mode::phone;
bool screenReady = false, prefsReady = false;
ModeGesture gesture;
struct Record {
    uint64_t at;
    uint32_t session;
    uint16_t characteristic;
    uint8_t size;
    uint8_t bytes[20];
};
QueueHandle_t records = nullptr;
std::atomic<bool> tracing{false};
std::atomic<uint32_t> traceLost{0};

const char* modeName(Mode value) {
    switch (value) {
    case Mode::phone: return "PHONE";
    case Mode::direct: return "DASH";
    case Mode::monitor: return "MONITOR";
    case Mode::hybrid: return "HYBRID";
    case Mode::wired: return "WIRED";
    }
    return "PHONE";
}

void setMode(Mode next) {
    if (next == mode) return;
    if (!prefsReady || prefs.putUChar("mode", uint8_t(next)) != 1) {
        Serial.println("ERROR could not save mode");
        return;
    }
    Serial.printf("MODE %s\n", modeName(next));
    // Reboot only this display. Each mode owns its UART/radio and framebuffer.
    ESP.restart();
}

bench::Console console;
unsigned peakRx = 0, touchErrors = 0;
bool touchReady = false;

void command(const char* line) {
    if ((!strcmp(line,"PACE SNAP") || !strncmp(line,"PACE PIX ",9)) &&
        (mode==Mode::monitor || mode==Mode::hybrid || mode==Mode::wired)) {
        panel::screenshot(line);
        return;
    }
    if (!strcmp(line,"PACE STATUS") && (mode==Mode::monitor || mode==Mode::hybrid || mode==Mode::wired)) {
        panel::paceStatus();
        return;
    }
    if (!strcmp(line,"RC STATUS") && (mode == Mode::monitor || mode == Mode::hybrid)) {
        const auto s = phone_monitor::snapshot();
        const auto now = nowMs();
        unsigned fresh = 0;
        long v[phone_monitor::count]{};
        for (unsigned i=0; i<phone_monitor::count; ++i) {
            if (!s.field[i].fresh(now,phone_monitor::freshMs)) continue;
            fresh |= 1u << i;
            v[i] = s.field[i].value;
        }
        route_io::usbOutput.report("RCD ms=%llu mode=%s session=%u phase=%u enabled=%02x rejected=%02x writes=%u fresh=%02x error=%u,%u,%u values=%ld,%ld,%ld,%ld,%ld,%ld,%ld,%ld\n",
                      (unsigned long long)now,modeName(mode),unsigned(s.session),unsigned(s.phase),
                      s.enabled,s.rejected,unsigned(s.writes),fresh,s.exceptionId,s.exceptionType,
                      s.exceptionPosition,v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7]);
        return;
    }
    if (!strcmp(line,"STATUS")) {
        route_io::usbOutput.report("DASH mode=%s panel=%u prefs=%u touch=%u touchErrors=%u peakRx=%u uptime=%llu\n",modeName(mode),unsigned(screenReady),
                      unsigned(prefsReady),unsigned(touchReady),touchErrors,peakRx,
                      (unsigned long long)nowMs());
        return;
    }
    if (!strcmp(line, "DASH")) setMode(Mode::direct);
    else if (!strcmp(line, "PHONE")) setMode(Mode::phone);
    else if (!strcmp(line, "MONITOR")) setMode(Mode::monitor);
    else if (!strcmp(line, "HYBRID")) setMode(Mode::hybrid);
    else if (!strcmp(line, "WIRED")) setMode(Mode::wired);
    else if ((mode == Mode::hybrid || mode == Mode::wired) &&
             (!strcmp(line,"MARK") || !strcmp(line,"CLEAR") || !strncmp(line,"BENCH ",6) || !strncmp(line,"BUS ",4)))
        route_io::command(line);
    else if (!strcmp(line, "FORGET") && mode == Mode::phone && prefsReady) {
        const bool ok = !prefs.isKey("peer") || prefs.remove("peer");
        Serial.println(ok ? "PEER CLEARED" : "ERROR could not clear peer");
    } else if (!strcmp(line, "TRACE ON") && mode == Mode::direct && records) {
        tracing = true;
        Serial.print("TRACE ON\n");
    } else if (!strcmp(line, "TRACE OFF")) {
        tracing = false;
        Serial.print("TRACE OFF\n");
    } else Serial.println("MONITOR | HYBRID | WIRED | MARK | CLEAR | DASH | PHONE | FORGET (phone mode) | TRACE ON/OFF (dash mode)");
}


// Keep each controls pass to one USB write. Back-to-back small writes can
// drop fragments of a status row or splice two trace records on native CDC.
void directLog(const Snapshot& s, uint64_t now, bool status) {
    constexpr size_t limit = 16;
    char out[limit * 80 + 320];
    size_t used = 0;
    Record r;
    for (unsigned i = 0; records && i < limit && xQueueReceive(records, &r, 0) == pdTRUE; ++i) {
        char hex[41];
        for (unsigned j = 0; j < r.size; ++j) snprintf(hex + 2*j, 3, "%02x", r.bytes[j]);
        hex[2*r.size] = 0;
        used += snprintf(out+used,sizeof(out)-used,"RX %lu %llu %04x %s\n",
                         (unsigned long)r.session,(unsigned long long)r.at,r.characteristic,hex);
    }
    const auto dropped = traceLost.exchange(0);
    if (dropped) used += snprintf(out+used,sizeof(out)-used,"TRACE GAP %lu\n",(unsigned long)dropped);
    if (status) {
        auto reading = [now](char (&text)[24],const Reading& r,unsigned age,double scale) {
            if (r.fresh(now,age)) snprintf(text,sizeof(text),"%.2f",r.value*scale);
            else strcpy(text,"--");
        };
        char psi[24],mph[24],rpm[24],oil[24],coolant[24];
        reading(psi,s.values.psiTenths,Telemetry::oilMs,.1);
        reading(mph,s.values.speedCentiKmh,Telemetry::gpsMs,Telemetry::mph(1));
        reading(rpm,s.values.rpm,Telemetry::rpmMs,1);
        reading(oil,s.values.oilC,Telemetry::tempMs,1);
        reading(coolant,s.values.coolantC,Telemetry::tempMs,1);
        snprintf(out+used,sizeof(out)-used,
                 "STATUS %s session=%lu can=%u gps=%u psi=%s gps_mph=%s rpm=%s oil_C=%s coolant_C=%s oil_flags=%02x lap_ms=--\n",
                 phaseName(s.phase),(unsigned long)s.sessions,s.values.canPackets,s.values.gpsPackets,
                 psi,mph,rpm,oil,coolant,s.values.oilFlags);
    }
    if (used || status) Serial.printf("%s",out);
}

void controls(void*) {
    uint64_t lastDraw = 0, lastStatus = 0;
    uint32_t lastRefresh=0;
    for (;;) {
        const uint64_t now = nowMs();
        const int points = panel::touchReport();
        touchReady = points != -2;
        if (!touchReady) { ++touchErrors; gesture.cancel(); }
        if (points >= 0) {
            const auto action = gesture.report(unsigned(points), now, mode == Mode::wired);
            if (action == Gesture::cycle) {
                if (mode == Mode::monitor) setMode(Mode::hybrid);
                else if (mode == Mode::hybrid) setMode(Mode::wired);
                else setMode(Mode::monitor);
            }
            if (action == Gesture::tap) route_io::mark(false);
            if (action == Gesture::clear && mode == Mode::wired) route_io::clear();
            if (action == Gesture::hold)
                setMode(mode == Mode::monitor ? Mode::phone : Mode::monitor);
            if (action == Gesture::doubleTap)
                setMode(mode == Mode::phone ? Mode::direct : Mode::phone);
        }
        const unsigned queued = Serial.available();
        if (queued > peakRx) peakRx = queued;
        console.read(Serial,command);
        if (queued > 1024) console.read(Serial,command);
        if (mode == Mode::hybrid) phone_monitor::service();
        if ((mode == Mode::hybrid || mode == Mode::wired) && now - lastDraw >= 20) {
            const bool log = now - lastStatus >= 1000;
            route_io::draw(now,screenReady,log);
            lastDraw = now;
            if (log) lastStatus = now;
        }
        // Poll the LCD counter without blocking touch, BLE or USB. The timeout
        // keeps diagnostics alive if panel initialization or scanout fails.
        const uint32_t refresh=panel::refreshCount();
        if (mode == Mode::monitor && (refresh!=lastRefresh || now-lastDraw>=40)) {
            lastRefresh=refresh;
            const auto s = phone_monitor::snapshot();
            phone_monitor::Lines rows;
            const auto decision=nowMs();
            phone_monitor::format(s,decision,rows);
            if (screenReady) panel::showPace(pace::phoneView(s,decision,mode),rows);
            if (now - lastStatus >= 1000) {
                Serial.printf("MONITOR enabled=%02x rejected=%02x | %s | %s | %s | %s | %s | %s | %s\n",
                              s.enabled,s.rejected,rows[0],rows[1],rows[2],rows[3],rows[4],rows[5],rows[6]);
                lastStatus = now;
            }
            lastDraw = now;
        }
        if (mode == Mode::direct) {
            const Snapshot s = snapshot();
            const bool log = now - lastStatus >= 1000;
            directLog(s,nowMs(),log);
            if (log) lastStatus = now;
            if (screenReady && now - lastDraw >= 80) { panel::show(s); lastDraw = now; }
        }
        panel::captureStep();
        route_io::usbOutput.drain();
        vTaskDelay(pdMS_TO_TICKS((mode==Mode::wired || mode==Mode::hybrid || mode==Mode::monitor) ? 4 : 15));
    }
}
}  // namespace

namespace dashlink {
uint64_t nowMs() { return esp_timer_get_time() / 1000; }
bool savePeer(const Peer& peer) {
    const bool ok = prefsReady && prefs.putBytes("peer", &peer, sizeof(peer)) == sizeof(peer);
    if (!ok) Serial.println("ERROR peer remembered only for this boot");
    return ok;
}
void tracePacket(uint32_t session, uint64_t at, uint16_t ch, const uint8_t* bytes, size_t size) {
    if (!tracing || !records) return;
    if (size > 20) { ++traceLost; return; }
    Record r{at, session, ch, uint8_t(size), {}};
    memcpy(r.bytes, bytes, size);
    if (xQueueSend(records, &r, 0) != pdTRUE) ++traceLost;
}
}  // namespace dashlink

void setup() {
    Serial.setRxBufferSize(4096);
    Serial.setTxBufferSize(2048);
    Serial.begin(115200);
    prefsReady = prefs.begin("gr86-dash", false);
    const uint8_t stored = prefsReady ? prefs.getUChar("mode", prefs.getBool("direct", false) ? 1 : 0) : 0;
    mode = stored <= uint8_t(Mode::wired) ? Mode(stored) : Mode::phone;
    Serial.printf("BOOT %s\n", modeName(mode));
    if (mode == Mode::phone) wiredSetup();
    panel::beginTouch();
    if (mode != Mode::phone) {
        screenReady = panel::beginScreen();
        if (!screenReady) Serial.println("ERROR RGB panel unavailable");
    }
    if (mode == Mode::monitor || mode == Mode::hybrid) phone_monitor::begin(mode == Mode::hybrid);
    if (mode == Mode::hybrid || mode == Mode::wired) route_io::begin(mode,prefsReady);
    if (mode == Mode::direct) {
        records = xQueueCreate(96, sizeof(Record));
        dashlink::Peer peer{};
        const bool known = prefs.getBytesLength("peer") == sizeof(peer) &&
                           prefs.getBytes("peer", &peer, sizeof(peer)) == sizeof(peer);
        dashlink::beginRadio(known ? &peer : nullptr);
    }
    if (xTaskCreatePinnedToCore(controls, "link-controls", 10240, nullptr, 1, nullptr, 0) != pdPASS)
        Serial.println("ERROR controls task unavailable");
}
void loop() {
    if (mode == Mode::phone) { wiredLoop(); return; }
    if (mode == Mode::hybrid || mode == Mode::wired) { route_io::service(); return; }
    if (mode == Mode::monitor) phone_monitor::service();
    else dashlink::serviceRadio();
    delay(5);
}
