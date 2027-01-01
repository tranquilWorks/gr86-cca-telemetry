#include <Arduino.h>
#ifdef ARDUINO_ARCH_ESP32
#include <driver/gpio.h>
#endif
#include <Preferences.h>
#include <mutex>
#include "board_io.h"
#include "route_usb.h"
#include "bench_wire.h"
#include "routes.h"

namespace route_io {
namespace {
using namespace dashlink;
std::mutex lock;
Route route;
unsigned malformed = 0, latePoll = 0, lateBatch = 0, lateOther = 0, lastType = 0;
wired::Decoder decoder;
Mode mode;
Preferences storage;
bool ready = false, relay = false;
uint64_t timeout = 0, noticeUntil = 0;
const char* notice = nullptr;
constexpr char gateKey[] = "start-v1";

void status(const char* text) {
    notice = text;
    noticeUntil = nowMs()+2500;
    usbOutput.report("%s\n",text);
}

// The USB simulation has a separate volatile gate. Restoring the car always
// reloads the physical start line and drops all samples and timing history.
void selectBus(bool usb) {
    Gate gate{};
    const bool restore = !usb && ready && storage.getBytesLength(gateKey) == sizeof(gate) &&
                         storage.getBytes(gateKey,&gate,sizeof(gate)) == sizeof(gate);
    std::lock_guard<std::mutex> guard(lock);
    route = {};
    decoder.reset();
    relay = usb;
    notice = nullptr;
    if (restore) route.timer.restore(gate);
}
}  // namespace

void begin(Mode selected, bool prefsReady) {
    mode = selected;
    usbOutput.enabled = true;
    ready = prefsReady && mode == Mode::wired && storage.begin("gr86-laps",false);
    selectBus(false);
#ifdef ARDUINO_ARCH_ESP32
    Serial1.setRxBufferSize(1024);
#endif
    Serial1.begin(REV1_RS485_BAUD,SERIAL_8N1,43,44);
#ifdef ARDUINO_ARCH_ESP32
    // Drain the 128-byte FIFO before the default 120-byte interrupt.
    // At 250 kbaud this leaves 3.84 ms of hardware headroom instead of 320 us.
    Serial1.setRxFIFOFull(32);
    // GPIO43 boots as U0TXD. Routing UART1 RX through the GPIO matrix can
    // leave that native output selected. Release it for the BOX receiver.
    gpio_config_t rxPad{};
    rxPad.pin_bit_mask = 1ULL << 43;
    rxPad.mode = GPIO_MODE_INPUT;
    rxPad.pull_up_en = GPIO_PULLUP_DISABLE;
    rxPad.pull_down_en = GPIO_PULLDOWN_DISABLE;
    rxPad.intr_type = GPIO_INTR_DISABLE;
    if (gpio_config(&rxPad) != ESP_OK) Serial.println("ERROR RS485 RX GPIO43");
#endif
}

void mark(bool replace) {
    if (mode != Mode::wired) return;
    LapTimer next;
    {
        std::lock_guard<std::mutex> guard(lock);
        next = route.timer;
    }
    if (next.marked() && !replace) { status("LINE SET / HOLD TWO TO CLEAR"); return; }
    if (!next.mark(nowMs())) { status("NEED MOVING GPS FIX"); return; }
    if (!relay && (!ready || storage.putBytes(gateKey,&next.gate(),sizeof(Gate)) != sizeof(Gate))) {
        status("LINE SAVE FAILED");
        return;
    }
    {
        std::lock_guard<std::mutex> guard(lock);
        route.timer.applySavedMark(next,nowMs());
    }
    status(relay ? "USB SIM LINE SET" : "START LINE SAVED");
}

void clear() {
    if (mode != Mode::wired) return;
    if (!relay && (!ready || (storage.isKey(gateKey) && !storage.remove(gateKey)))) {
        status("CLEAR FAILED");
        return;
    }
    {
        std::lock_guard<std::mutex> guard(lock);
        route.timer.clear();
    }
    status("LINE CLEARED");
}

void command(const char* line) {
    if (!strcmp(line,"BENCH STATUS")) {
        Route view;
        {
            std::lock_guard<std::mutex> guard(lock);
            view = route;
        }
        unsigned invalid, polls, samples, other, type;
        {
            std::lock_guard<std::mutex> guard(lock);
            invalid=malformed; polls=latePoll; samples=lateBatch; other=lateOther; type=lastType;
        }
        usbOutput.report("UART invalid=%u latePoll=%u lateBatch=%u lateOther=%u type=%u\n",
                         invalid,polls,samples,other,type);
        const auto& t = view.timer;
        usbOutput.report("LINK usb=%u rx=%u bad=%u gaps=%u loss=%u cause=%s arrival=%llu source=%llu lap=%u last=%lu best=%lu delta=%ld\n",
                      unsigned(relay),view.frames,view.errors,view.gaps,t.interrupted,t.lastLoss,
                      (unsigned long long)t.maxArrivalMs,(unsigned long long)t.maxSourceUs,
                      t.lap(),(unsigned long)t.lastMs(),(unsigned long)t.bestMs(),(long)t.deltaMs());
        return;
    }
    if (!strcmp(line,"MARK")) { mark(true); return; }
    if (!strcmp(line,"CLEAR")) { clear(); return; }
    if (!strcmp(line,"BENCH ON")) {
        // A delayed keepalive may be processed before draw() notices expiry.
        if (!relay || nowMs() >= timeout) selectBus(true);
        timeout = nowMs()+3000;
        return;
    }
    if (!strcmp(line,"BENCH OFF")) {
        if (relay) selectBus(false);
        return;
    }
    if (!relay || nowMs() >= timeout) return;
    if (!strcmp(line,"BENCH MARK")) { mark(true); return; }
    uint8_t bytes[bench::maxBytes];
    const auto size = bench::decode(line,bytes);
    wired::Packet reply;
    bool send = false;
    {
        std::lock_guard<std::mutex> guard(lock);
        wired::FrameView msg{};
        decoder.reset();
        for (size_t i = 0; i < size; ++i)
            if (decoder.feed(bytes[i],msg)) send = route.frame(msg,nowMs(),reply,0);
        if (!size || !msg.payload) route.error();
    }
    if (send) bench::send(usbOutput,reply);
}

// Only the Arduino loop owns the half-duplex UART. Leave drawing, BLE setup,
// serial diagnostics and flash writes on the separate controls task.
void service() {
    static uint32_t previous = micros();
    static bool skip = false, delayed = false;
    const uint32_t start = micros(), elapsed = start - previous;
    previous = start;
    if (elapsed > 1500 && Serial1.available()) delayed = true;
    for (unsigned i = 0; i < REV1_MAX_WIRE_FRAME && Serial1.available(); ++i) {
        const int byte = Serial1.read();
        if (byte < 0) break;
        std::lock_guard<std::mutex> guard(lock);
        if (relay) { skip = true; continue; }
        wired::FrameView msg{};
        const bool decoded = decoder.feed(uint8_t(byte),msg);
        if (byte != 0) continue;
        if (skip || !decoded) {
            if (!decoded) ++malformed;
            route.error();
        } else if (delayed) {
            if (msg.type == REV1_COMMAND) ++latePoll;
            else if (msg.type == REV1_SAMPLE_BATCH) ++lateBatch;
            else { ++lateOther; lastType=msg.type; }
            route.discardLate(msg,nowMs());
        } else {
            wired::Packet response;
            if (route.frame(msg,nowMs(),response,micros()-start+elapsed)) {
                delayMicroseconds(240);
                if (!Serial1.available() && micros()-start+response.length*40+400 < rev1_get_u32(msg.payload+8)) {
                    Serial1.write(response.bytes,response.length);
                    Serial1.flush();
                }
            }
        }
        skip = delayed = false;
    }
}

void draw(uint64_t now, bool screenReady, bool log) {
    if (relay && now >= timeout) selectBus(false);
    Route view;
    {
        std::lock_guard<std::mutex> guard(lock);
        // Advance the issued, opt-in oil debounce on persistent state.
        const uint32_t at=uint32_t(nowMs());
        if (!route.wire.pressureVisible(at)) route.wire.pressureBlocked=true;
        route.wire.pressureAlarm(at);
        view = route;
    }
    const auto phone = mode == Mode::hybrid ? phone_monitor::snapshot() : phone_monitor::Snapshot{};
    phone_monitor::Lines rows;
    const auto decision=nowMs();
    const auto* message=now < noticeUntil ? notice : nullptr;
    view.format(mode,decision,phone,relay,message,rows);
    if (screenReady) panel::showPace(pace::busView(view,phone,decision,mode,relay,message),rows);
    if (log) {
        usbOutput.report("%s | %s | %s | %s | %s | %s | %s | %s | enabled=%02x rejected=%02x\n",
                      rows[0],rows[1],rows[2],rows[3],rows[4],rows[5],rows[6],rows[7],phone.enabled,phone.rejected);
    }
}
}  // namespace route_io
