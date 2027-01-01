#pragma once
#include "phone_monitor.h"
namespace dashlink { struct Route; }

namespace pace {
using dashlink::Mode;
enum class Source : uint8_t { none, phone, bus, timer, fixture };
enum class Quality : uint8_t { missing, ok, stale, fault, uncalibrated, low };
struct Value {
    int64_t value = 0;  // RPM, Pa, centi-C, percent or milliseconds
    Source source = Source::none;
    Quality quality = Quality::missing;
    uint64_t ageUs = 0;
    bool available() const { return quality==Quality::ok || quality==Quality::low; }
};
struct View {
    Mode mode = Mode::monitor;
    bool usb = false, online = false, fix = false, line = false, advisory = false;
    bool loss = false, demo = false;
    phone_monitor::Phase phone = phone_monitor::Phase::waitingPhone;
    uint8_t rejected = 0;
    uint32_t session = 0;
    const char* notice = nullptr;
    Value rpm, oil, oilTemp, coolant, intake, fuel, lap, current, previous, best, delta;
};
View phoneView(const phone_monitor::Snapshot& s, uint64_t now, Mode mode);
View busView(const dashlink::Route& r, const phone_monitor::Snapshot& phone, uint64_t now,
             Mode mode, bool usb, const char* notice);
struct Card {
    int32_t number = 0;
    Quality quality = Quality::missing;
    unsigned fill = 0;
};
struct Display {
    char clock[5][24]{}; // lap, current, previous, best, delta
    char rpm[24]{}, state[32]{}, left[48]{}, right[36]{};
    Mode mode{};
    Card card[5]{};
    int8_t sign = 0;
    unsigned bars = 0;
    bool ready = false;
};
Display format(const View& v);
using Submit = bool (*)(int,int,int,int,const uint16_t*);
// Full scratch at startup. Subsequent tiles never exceed this many pixels.
constexpr unsigned tilePixels=334*102;
struct Renderer {
    Display last{};
    bool initialized = false;
    unsigned failures = 0, clipped = 0;
    void draw(const Display& d, uint16_t* scratch, Submit submit);
};
} // namespace pace
