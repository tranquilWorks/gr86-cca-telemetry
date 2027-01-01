#include "Arduino.h"
#include "NimBLEDevice.h"
#include "board_io.h"
#include <cassert>
void setup();
void loop();
void ccaOil(float, uint8_t);
void ccaTick();

namespace {
std::string scenario;
bool wired = false, rendering = false;
unsigned ticks = 0, draws = 0, wireCycles = 0;
const NimBLEAdvertisedDevice car{{0,{1,2,3,4,5,6}}}, other{{1,{1,2,3,4,5,6}}};
void feedSerial(std::string s) { for (char c : s) host::input.push_back(c); }
}
void wiredSetup() { wired = true; }
void wiredLoop() { ++wireCycles; }
void panel::beginTouch() {}
uint32_t panel::refreshCount() { return host::clock/26; }
bool panel::beginScreen() { rendering = true; return true; }
void panel::show(const dashlink::Snapshot&) { ++draws; }
void panel::paceStatus() {}
void panel::captureStep() {}
void panel::screenshot(const char*) {}
void panel::showPace(const pace::View& view,const phone_monitor::Lines& rows) {
    assert(view.mode==(scenario.find("hybrid")==0?dashlink::Mode::hybrid:
                       scenario.find("wired")==0?dashlink::Mode::wired:dashlink::Mode::monitor));
    if (scenario == "hybrid" || scenario == "hybrid-usb") assert(!strncmp(rows[0],"HYBRID",6));
    else if (scenario == "wired" || scenario == "wired-usb") assert(!strncmp(rows[0],"WIRED",5));
    else assert(std::string(rows[0]) == "RACECHRONO / WAITING FOR PHONE");
    ++draws;
}
int panel::touchReport() {
    if (scenario == "cold" || scenario == "return") {
        if (ticks == 2 || ticks == 11) return 1;
        if (ticks == 6 || ticks == 15) return 0;
    }
    if (scenario == "hold" || scenario == "leave-monitor") {
        static const auto began=host::clock;
        if (ticks == 2) return 1;
        if (host::clock-began>=1350) return 0;
    }
    if (scenario == "cycle" || scenario == "hybrid" || scenario == "wired") {
        // The same 135 ms two-finger gesture at each mode's controls cadence.
        // Use elapsed time so a faster UI cannot turn a real tap into bounce.
        static const auto start=host::clock;
        const auto ms=host::clock-start;
        if (ms>=210) return 0;
        if (ms>=195) return 1;
        if (ms>=90) return 2;
        if (ms>=75) return 1;
    }
    return -1;
}
void host::tick() {
    ++ticks;
    loop();
    if (scenario == "attach" || scenario == "pinned") {
        if (ticks == 2) feedSerial("TRACE ON\n");
        if (clock > 1100) {
            ccaOil(51.2f,0); ccaTick();
        }
        if (ticks == 115) {
            assert(draws && dashlink::snapshot().values.psiTenths.value == 512 && sim::connected);
            assert(sim::lastPeer.type == 0);
            if (scenario == "attach") throw Stop{};
            feedSerial("phone\n");
        }
    } else if (scenario == "select-hybrid" || scenario == "select-wired") {
        if (ticks == 2) feedSerial(scenario == "select-hybrid" ? "HYBRID\n" : "WIRED\n");
    } else if (scenario == "wired-usb" || scenario == "hybrid-usb") {
        if (ticks == 10) feedSerial("PHONE\n");
    } else if (scenario == "monitor-usb") {
        if (ticks == 5) feedSerial("MONITOR\n");
    } else if (scenario == "monitor-boot" && ticks == 75) {
        assert(draws && NimBLEDevice::advertising.onAir && !sim::scans && !wireCycles);
        throw Stop{};
    } else if (scenario == "phone") {
        if (ticks == 1) feedSerial("FORGET\n");
        if (ticks == 5) { assert(wireCycles && !sim::scans); throw Stop{}; }
    }
    if (ticks > (scenario=="leave-monitor" ? 420u : 140u)) throw std::runtime_error("boot did not reach the expected state");
}
int main(int argc, char** argv) {
    assert(argc == 2);
    scenario = argv[1];
    const bool phone = scenario == "cold" || scenario == "phone" || scenario == "hold" || scenario == "monitor-usb";
    const bool legacy = phone || scenario == "select-hybrid" || scenario == "select-wired";
    const bool hybrid = scenario == "hybrid" || scenario == "hybrid-usb";
    const bool local = scenario == "wired" || scenario == "wired-usb";
    sim::air = scenario == "pinned" ? std::vector<NimBLEAdvertisedDevice>{other,car} :
                                     std::vector<NimBLEAdvertisedDevice>{car};
    setup();
    assert(wired == legacy && rendering != legacy && host::controls);
    assert(Serial1.started == (hybrid || local));
    try { host::controls(nullptr); }
    catch (const host::Restart&) {
        if (hybrid || local) {
            assert(draws && !sim::scans && NimBLEDevice::advertising.onAir == hybrid);
            return 0;
        }
        assert(legacy || scenario == "cycle" || scenario == "cold" || scenario == "pinned" || scenario == "return" ||
               scenario == "hold" || scenario == "leave-monitor" || scenario == "monitor-usb");
        if (phone) assert(!sim::scans && wireCycles);
        return 0;
    }
    catch (const host::Stop&) { return 0; }
    return 1;
}
