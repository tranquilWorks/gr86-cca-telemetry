// The CCA publisher and display server are production code. This phone fixture implements
// the documented profile, supplies scripted lap results and splits values at the 20-byte MTU.
#include "NimBLEDevice.h"
#include "phone_monitor.h"
#include <array>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iomanip>
#include <iostream>

void ccaCan(uint32_t id, const uint8_t*, uint8_t);
void ccaOil(float, uint8_t);
void ccaNmea(const std::string&);
void ccaTick();

namespace {
extern uint64_t stampOil,stampRpm,offerOil,offerRpm;
}

namespace {
using namespace phone_monitor;
uint64_t clockMs = 1000;
std::ofstream trace;
NimBLEConnInfo phone{12}, stranger{42};
auto& server = NimBLEDevice::server;
auto& adv = NimBLEDevice::advertising;
NimBLECharacteristic& config() { return server.service.chars.at(5); }
NimBLECharacteristic& values() { return server.service.chars.at(6); }

void record(const char* from, uint16_t ch, const uint8_t* bytes, size_t n) {
    if (!trace.is_open()) return;
    trace << std::dec << clockMs << ' ' << from << ' ' << std::hex << std::setw(4) << std::setfill('0') << ch << ' ';
    for (size_t i = 0; i < n; ++i) trace << std::setw(2) << unsigned(bytes[i]);
    trace << std::dec << '\n';
}
void phoneWrite(NimBLECharacteristic& ch, const std::vector<uint8_t>& bytes) {
    record("phone>dash",ch.id,bytes.data(),bytes.size());
    ch.write(phone,bytes);
}
void advance(uint64_t ms = 10) { clockMs += ms; service(); }
void connectDisplay() {
    assert(adv.isAdvertising());
    adv.onAir = false;
    server.cb->onConnect(&server, phone);
    assert(snapshot().phase == Phase::waitingSubscription);
}
void subscribe() { config().subscription(phone, 2); assert(snapshot().phase == Phase::configuring); }
std::vector<uint8_t> take() {
    assert(sim::indications.size() == 1 && sim::indications.front().handle == phone.handle);
    const auto p = sim::indications.front().data;
    sim::indications.pop_front();
    record("dash>phone",5,p.data(),p.size());
    return p;
}

constexpr std::array<const char*,8> expected{
    "channel(device(lap),lap_number)", "channel(device(lap),lap_time)*1000.0",
    "channel(device(lap),delta_lap_time)*1000.0", "channel(device(lap),previous_lap_time)*1000.0",
    "channel(device(lap),best_lap_time)*1000.0", "channel(device(gps),speed)*100.0",
    "channel(device(canbus),engine_oil_pressure)*10.0", "channel(device(canbus),rpm)"};

void configure(unsigned reject = 0, bool retry = false) {
    advance();
    assert(take() == std::vector<uint8_t>{0});
    config().status(phone, BLE_HS_EDONE);
    for (unsigned id = 1; id <= expected.size(); ++id) {
        std::string text;
        unsigned seq = 0;
        for (;;) {
            advance();
            const auto p = take();
            assert(p.size() >= 4 && p.size() <= 20 && p[1] == id && p[2] == seq++);
            if (retry && id == 2 && seq == 2) {
                phoneWrite(config(),{1,2});
                config().status(phone,BLE_HS_EDONE);
                text.clear(); seq = 0; retry = false; clockMs += 100;
                continue;
            }
            text.append(p.begin()+3,p.end());
            if (p[0] == 2) {
                assert(p.size() == 20);
                config().status(phone,BLE_HS_EDONE);
                continue;
            }
            assert(p[0] == 3 && text == expected[id-1]);
            const std::vector<uint8_t> reply = reject == id
                ? std::vector<uint8_t>{2,uint8_t(id),0,1,0,0,0,3} : std::vector<uint8_t>{0,uint8_t(id)};
            // Either ordering of the application result and ATT confirmation occurs on real stacks.
            if (id % 2) phoneWrite(config(),reply);
            config().status(phone,BLE_HS_EDONE);
            if (!(id % 2)) phoneWrite(config(),reply);
            break;
        }
    }
    assert(snapshot().phase == Phase::active);
    assert(snapshot().rejected == (reject ? 1u << (reject - 1) : 0));
}

std::array<int32_t,8> channels{4, 12345, -287, 87432, 86210, INT32_MAX, INT32_MAX, INT32_MAX};
unsigned canCount = 0, gpsCount = 0;
void subscribeToCca(uint8_t rpmInterval=40) {
    auto& client = NimBLEDevice::client;
    assert(client.connect({},true,false,false));
    auto* service = client.getService(NimBLEUUID(uint16_t(0x1ff8)));
    assert(service);
    auto* filter = service->getCharacteristic(NimBLEUUID(uint16_t(2)));
    for (const auto& bytes : std::vector<std::vector<uint8_t>>{{0},{2,0,20,0,0,7,0x10},{2,0,rpmInterval,0,0,0,0x40}}) {
        record("phone>cca",2,bytes.data(),bytes.size());
        assert(filter->writeValue(bytes.data(),bytes.size(),true));
    }
    auto can = [&](auto*, uint8_t* p, size_t n, bool notification) {
        assert(notification && n == 12); record("cca>phone",1,p,n); ++canCount;
        const uint32_t pid = p[0] | (uint32_t(p[1])<<8) | (uint32_t(p[2])<<16) | (uint32_t(p[3])<<24);
        if (pid == 0x710) {
            stampOil=offerOil;
            const int word = p[4]*256 + p[5];
            channels[pressure] = !p[6] && word <= 1500 ? int32_t(std::lround(word * 6.894757293)) : INT32_MAX;
        } else if (pid == 0x40) {
            stampRpm=offerRpm;
            channels[rpm] = (p[6] + p[7]*256) & 0x3fff;
        }
    };
    auto gps = [&](auto*, uint8_t* p, size_t n, bool notification) {
        assert(notification && n == 20); record("cca>phone",3,p,n); ++gpsCount;
        const unsigned word = p[14]*256 + p[15];
        const double kmh = (word & 0x7fff) / ((word & 0x8000) ? 10.0 : 100.0);
        channels[speed] = (p[3]>>6) == 1 && word != 0xffff ? int32_t(std::lround(kmh/3.6*100)) : INT32_MAX;
    };
    assert(service->can.subscribe(true,can,true) && service->gps.subscribe(true,gps,true));
}

std::vector<uint8_t> pack(std::initializer_list<Field> fields) {
    std::vector<uint8_t> p;
    for (Field id : fields) {
        const uint32_t v = uint32_t(channels[id]);
        for (uint8_t b : {uint8_t(id+1),uint8_t(v>>24),uint8_t(v>>16),uint8_t(v>>8),uint8_t(v)}) p.push_back(b);
    }
    return p;
}
void forceAll() {
    advance(1000);
    assert(take() == std::vector<uint8_t>{4});
    config().status(phone,BLE_HS_EDONE);
    phoneWrite(values(),pack({current,delta,previous,lap}));
    phoneWrite(values(),pack({best,speed,pressure,rpm}));
}

#include "monitor_cadence.h"
void run(std::ostream* cadence=nullptr,uint8_t rpmInterval=40) {
    begin(); service();
    assert(server.service.id == 0x1ff8 && adv.serviceId == 0x1ff8 && adv.name == "GR86 Dash");
    assert(server.service.chars.size() == 2);
    assert(config().properties == (NIMBLE_PROPERTY::INDICATE | NIMBLE_PROPERTY::WRITE));
    assert(values().properties == NIMBLE_PROPERTY::WRITE_NR);
    subscribeToCca(rpmInterval);
    connectDisplay(); advance(900);
    assert(sim::indications.empty() && !sim::scans);
    config().subscription(stranger,2);
    assert(snapshot().phase == Phase::waitingSubscription);
    subscribe(); configure(0,true);
    const uint8_t moving[] = {0x10,0x0d,0xfa,0x06,0,0,0,0xc3};
    ccaNmea("GPGGA,120000.000,3345.0,N,11200.0,W,1,08,1.2,251.0,M,0,M,,");
    ccaNmea("GPRMC,120000.000,A,3345.0,N,11200.0,W,52.14,1.0,071226,,,A");
    ccaOil(42.3f,0); ccaCan(0x40,moving,8); ccaTick();
    assert(canCount == 2 && gpsCount == 1);
    forceAll();
    const auto view = snapshot();
    assert(view.enabled == 0xff && view.rejected == 0);
    if (cadence) {simulateMonitor(*cadence);return;}
    for (unsigned i = 0; i < count; ++i)
        assert(view.field[i].fresh(clockMs,freshMs) && view.field[i].value == channels[i]);
    Lines lines;
    format(view,clockMs,lines);
    assert(std::string(lines[1]) == "LAP 4   0:12.345");
    assert(std::string(lines[2]) == "LAST      1:27.432" && std::string(lines[3]) == "BEST      1:26.210");
    assert(std::string(lines[4]) == "DELTA     -0.287" && std::string(lines[5]) == "MPH 60.0   OIL VIA WIRE");
    assert(std::string(lines[6]) == "RPM       1786");
    std::cout << "PASS simultaneous CCA/phone/dash links, eight confirmed equations, CCA-sourced 60.0 mph, "
                 "phone pressure hidden, 1786 rpm and scripted lap 4, 0:12.345, delta -0.287\n";
    // 0x0006 is a value-only stream. A forced refresh of a held
    // value cannot restart the local oil timer, even after expiry.
    const uint64_t firstOil = view.field[pressure].at;
    format(view,firstOil+40,lines);
    assert(std::strstr(lines[5],"OIL VIA WIRE"));
    format(view,firstOil+40,lines,PressureSource::timedWire);
    assert(std::strstr(lines[5],"OIL PSI 42.3"));
    format(view,firstOil+41,lines,PressureSource::timedWire);
    assert(std::strstr(lines[5],"OIL PSI --"));
    advance(39);
    phoneWrite(values(),pack({pressure}));
    assert(snapshot().field[pressure].at==firstOil);
    advance(2);
    phoneWrite(values(),pack({pressure,rpm}));
    format(snapshot(),clockMs,lines);
    assert(std::strstr(lines[5],"OIL VIA WIRE"));
    assert(std::string(lines[6])=="RPM       1786");
    ++channels[pressure];
    phoneWrite(values(),pack({pressure}));
    assert(snapshot().field[pressure].at==firstOil); // same 42.3 glyph
    channels[pressure]+=7;
    phoneWrite(values(),pack({pressure}));
    assert(snapshot().field[pressure].at==clockMs);
    phoneWrite(values(),pack({pressure,pressure}));
    assert(!snapshot().field[pressure].available);
    phoneWrite(values(),pack({pressure}));
    assert(!snapshot().field[pressure].available);
    channels[pressure]+=7;
    phoneWrite(values(),pack({pressure}));
    assert(snapshot().field[pressure].available);
    phoneWrite(values(),{7,0,0,0});
    assert(!snapshot().field[pressure].available);
    phoneWrite(values(),pack({pressure}));
    assert(!snapshot().field[pressure].available);
    channels[pressure]+=7;
    phoneWrite(values(),pack({pressure}));
    assert(snapshot().field[pressure].available);
    const auto lastGood=channels[pressure];
    channels[pressure]=INT32_MAX;
    phoneWrite(values(),pack({pressure}));
    channels[pressure]=lastGood;
    phoneWrite(values(),pack({pressure}));
    assert(!snapshot().field[pressure].available);
    // Independent check of glyph equality at the app's full resolution.
    for (int v=0; v<=10343; ++v) {
        auto trial=view;
        trial.field[pressure]={v,clockMs,true};
        format(trial,clockMs,lines);
        assert(std::strstr(lines[5],"OIL VIA WIRE"));
        format(trial,clockMs,lines,PressureSource::timedWire);
        char expectedOil[32];
        const int tenth=int(v/6.894757293+0.5);
        std::snprintf(expectedOil,sizeof(expectedOil),"OIL PSI %d.%d",tenth/10,tenth%10);
        assert(std::string(std::strstr(lines[5],"OIL PSI "))==expectedOil);
    }
    std::cout<<"PASS Monitor oil draw cutoff, cached refresh, conflicting fields and malformed writes\n";

    channels[lap] = 5;
    phoneWrite(values(),pack({lap}));
    assert(!snapshot().field[current].available && !snapshot().field[delta].available);
    channels[current] = 40;
    values().write(stranger,pack({current}));
    phoneWrite(values(),{2,0,0,0});
    assert(!snapshot().field[current].available);
    ccaOil(NAN,0x20); ccaTick(); phoneWrite(values(),pack({pressure}));
    assert(!snapshot().field[pressure].available);
    advance(20); ccaOil(0,0); ccaTick(); phoneWrite(values(),pack({pressure}));
    assert(snapshot().field[pressure].available && snapshot().field[pressure].value == 0);
    format(snapshot(),clockMs + freshMs,lines);
    assert(std::string(lines[1]) == "LAP --   --" && std::string(lines[5]) == "MPH --   OIL VIA WIRE");
    // An active lap stream must never renew missing sensor values. Leave the phone-to-dash link up.
    NimBLEDevice::client.disconnect();
    advance(freshMs);
    assert(take() == std::vector<uint8_t>{4});
    config().status(phone,BLE_HS_EDONE);
    phoneWrite(values(),pack({lap,current,delta}));
    format(snapshot(),clockMs,lines);
    assert(std::string(lines[1]) == "LAP 5   0:00.040" && std::string(lines[4]) == "DELTA     -0.287");
    assert(std::string(lines[5]) == "MPH --   OIL VIA WIRE");
    subscribeToCca();
    channels[lap] = INT32_MAX; phoneWrite(values(),pack({lap,current,delta}));
    format(snapshot(),clockMs,lines);
    assert(std::string(lines[1]) == "LAP --   --" && std::string(lines[4]) == "DELTA     --");
    channels[lap] = 5;
    server.disconnect(phone.handle); advance();
    assert(snapshot().phase == Phase::waitingPhone && !snapshot().field[lap].available && sim::connected);

    ++phone.handle; connectDisplay(); subscribe(); configure(pressure+1);
    forceAll(); assert(snapshot().field[lap].available && !snapshot().field[pressure].available);
    advance(1000); assert(take() == std::vector<uint8_t>{4});
    config().status(stranger,BLE_HS_EDONE);
    advance(5100);
    assert(snapshot().phase == Phase::waitingPhone && !snapshot().enabled && !snapshot().field[rpm].available);
    advance(); ++phone.handle; connectDisplay(); subscribe();
    sim::failIndication = true; advance(); sim::failIndication = false;
    advance(); advance();
    assert(snapshot().phase == Phase::waitingPhone && adv.isAdvertising());
    connectDisplay(); subscribe(); configure(); forceAll();
    assert(sim::connected && !sim::scans && snapshot().field[lap].available);
    std::cout << "PASS stale/sentinel/zero, partial writes, lap rollover, wrong peer, optional rejection, "
                 "missed ATT confirmation, failed send and fresh renegotiation\n";
}
}

namespace dashlink { uint64_t nowMs() { return clockMs; } }
int main(int argc, char** argv) {
    if (argc==3 && (std::string(argv[1])=="--cadence" || std::string(argv[1])=="--fast")) {
        std::ofstream out(argv[2]);
        assert(out);
        run(&out,std::string(argv[1])=="--fast" ? 20 : 40);
        return 0;
    }
    if (argc == 2) { trace.open(argv[1]); assert(trace); }
    run();
}
