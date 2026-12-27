#include <Arduino.h>
#include <Preferences.h>
#include <esp_timer.h>
#include <atomic>
#include "board_io.h"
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

void command(const char* line) {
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
        Serial.println("TRACE ON");
    } else if (!strcmp(line, "TRACE OFF")) {
        tracing = false;
        Serial.println("TRACE OFF");
    } else Serial.println("MONITOR | HYBRID | WIRED | MARK | CLEAR | DASH | PHONE | FORGET (phone mode) | TRACE ON/OFF (dash mode)");
}

bench::Console console;

void drainTrace() {
    Record r;
    for (unsigned i = 0; records && i < 32 && xQueueReceive(records, &r, 0) == pdTRUE; ++i) {
        char hex[41];
        for (unsigned j = 0; j < r.size; ++j) snprintf(hex + 2*j, 3, "%02x", r.bytes[j]);
        hex[2*r.size] = 0;
        Serial.printf("RX %lu %llu %04x %s\n", (unsigned long)r.session, r.at, r.characteristic, hex);
    }
    const auto dropped = traceLost.exchange(0);
    if (dropped) Serial.printf("TRACE GAP %lu\n", (unsigned long)dropped);
}

void printReading(const char* name, const Reading& r, uint64_t now, unsigned age, double scale) {
    Serial.print(name);
    if (r.fresh(now, age)) Serial.print(r.value * scale, 2);
    else Serial.print("--");
}

void controls(void*) {
    uint64_t lastDraw = 0, lastStatus = 0;
    phone_monitor::RpmPanel rpmPanel;
    for (;;) {
        const uint64_t now = nowMs();
        const int points = panel::touchReport();
        if (points == -2) gesture.cancel();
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
        console.read(Serial,command);
        if (mode == Mode::hybrid) phone_monitor::service();
        if ((mode == Mode::hybrid || mode == Mode::wired) && now - lastDraw >= 30) {
            const bool log = now - lastStatus >= 1000;
            route_io::draw(now,screenReady,log);
            lastDraw = now;
            if (log) lastStatus = now;
        }
        if (mode == Mode::monitor && now - lastDraw >= 30) {
            auto s = phone_monitor::snapshot();
            const auto decision = nowMs();
            rpmPanel.select(s, decision);
            phone_monitor::Lines rows;
            phone_monitor::format(s, decision, rows);
            if (screenReady) panel::showMonitor(rows);
            if (now - lastStatus >= 1000) {
                Serial.printf("MONITOR enabled=%02x rejected=%02x", s.enabled, s.rejected);
                for (unsigned i = 0; i < 7; ++i) Serial.printf(" | %s", rows[i]);
                Serial.println("");
                lastStatus = now;
            }
            lastDraw = now;
        }
        if (mode == Mode::direct) {
            drainTrace();
            const Snapshot s = snapshot();
            if (screenReady && now - lastDraw >= 80) { panel::show(s); lastDraw = now; }
            if (now - lastStatus >= 1000) {
                Serial.printf("STATUS %s session=%lu can=%u gps=%u", phaseName(s.phase),
                              (unsigned long)s.sessions, s.values.canPackets, s.values.gpsPackets);
                printReading(" psi=", s.values.psiTenths, now, Telemetry::oilMs, .1);
                printReading(" gps_mph=", s.values.speedCentiKmh, now, Telemetry::gpsMs, Telemetry::mph(1));
                printReading(" rpm=", s.values.rpm, now, Telemetry::rpmMs, 1);
                printReading(" oil_C=", s.values.oilC, now, Telemetry::tempMs, 1);
                printReading(" coolant_C=", s.values.coolantC, now, Telemetry::tempMs, 1);
                Serial.printf(" oil_flags=%02x lap_ms=--\n", s.values.oilFlags);
                lastStatus = now;
            }
        }
        // Charge drawing and input work against the period. Sleeping a
        // fixed extra 15 ms after a full render extended the oil lifetime.
        const uint64_t used = nowMs() - lastDraw;
        const bool routed = mode == Mode::hybrid || mode == Mode::wired || mode == Mode::monitor;
        const unsigned pause = !routed || used < 15 ? 15 : used < 30 ? unsigned(30-used) : 1;
        vTaskDelay(pdMS_TO_TICKS(pause));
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
