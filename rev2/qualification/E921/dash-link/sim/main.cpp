#include "link.h"
#include "NimBLEDevice.h"
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>

void ccaResetFilters();
void ccaCan(uint32_t, const uint8_t*, uint8_t);
void ccaOil(float psi, uint8_t flags);
void ccaNmea(const std::string& body);
void ccaTick();

namespace {
using namespace dashlink;
uint64_t clockMs = 0;
Peer stored{};
unsigned saves = 0, captured = 0;
std::ofstream trace;
void advance(unsigned ms) { clockMs += ms; serviceRadio(); }

void checkGesture() {
    ModeGesture tap;
    const auto idle = Gesture::none;
    assert(tap.report(0, 0) == idle);
    assert(tap.report(1, 100) == idle && tap.report(1, 125) == idle && tap.report(0, 170) == idle);
    assert(tap.report(1, 250) == idle && tap.report(0, 320) == Gesture::doubleTap);
    assert(tap.report(0, 400) == idle && tap.report(1, 500) == idle && tap.report(0, 1100) == idle);
    assert(tap.report(1, 1200) == idle && tap.report(0, 2500) == Gesture::hold);
    assert(tap.report(1, 2600) == idle && tap.report(2, 2800) == idle &&
           tap.report(1, 3000) == idle && tap.report(0, 4600) == idle);
    assert(tap.report(1, 5000) == idle && tap.report(0, 5500) == idle);
    tap.cancel();
    assert(tap.report(1, 5600) == idle && tap.report(0, 7200) == idle);
}

void runSession() {
    assert(snapshot().phase == Phase::phone && !sim::scans);
    checkGesture();
    beginRadio(nullptr);
    advance(1001);
    assert(snapshot().phase == Phase::waitingPeer && !sim::connects);
    const NimBLEAdvertisedDevice car{{0,{1,2,3,4,5,6}}}, second{{1,{1,2,3,4,5,6}}};
    auto wrongService = car, wrongName = car;
    wrongService.uuid = 0x1234; wrongName.name = "Other logger";
    sim::air = {wrongService, wrongName};
    advance(1001);
    assert(!sim::connects);
    sim::air = {car, second};
    advance(1001);
    assert(snapshot().phase == Phase::ambiguous && !sim::connects);
    sim::air = {car};
    sim::busy = true;
    advance(1001);
    assert(sim::connects == 1 && !sim::connected && !saves);
    sim::busy = false;
    sim::hasService = false;
    advance(1001);
    assert(!sim::connected && !saves);
    sim::hasService = true;
    sim::missingCccd = 3;
    advance(1001);
    assert(!sim::connected && !saves);
    sim::missingCccd = 0;
    sim::failSub = 1;
    advance(1001);
    assert(!sim::connected && !saves);
    sim::failSub = 0;
    sim::writes.clear(); sim::failWrite = 2;
    advance(1001);
    assert(!sim::connected && !saves);
    sim::failWrite = 0;
    sim::writes.clear(); sim::subscribed.clear();
    advance(1001);
    const std::vector<std::vector<uint8_t>> expected = {
        {0}, {2,0,20,0,0,7,0x10}, {2,0,40,0,0,0,0x40}, {2,0,100,0,0,3,0x45}};
    assert(sim::writes == expected && sim::subscribed == std::vector<uint16_t>({1,3}));
    assert(snapshot().phase == Phase::waitingData && !saves);
    advance(3501);
    assert(!sim::connected && snapshot().phase == Phase::retry);
    advance(1001);
    assert(snapshot().phase == Phase::waitingData);
    std::cout << "PASS phone idle, double tap, peer identity/ambiguity, busy phone, failed GATT setup and silent retry\n";

    // Published Gen2 frame from the logger's test_vehicle.cpp. Rest of the input is controlled stimulus.
    const uint8_t movingRpm[] = {0x10,0x0d,0xfa,0x06,0,0,0,0xc3};
    const uint8_t temps[] = {0,0,0,140,125,0,0,0};
    ccaNmea("GPGGA,120000.000,3345.0,N,11200.0,W,1,08,1.2,251.0,M,0,M,,");
    ccaNmea("GPRMC,120000.000,A,3345.0,N,11200.0,W,52.14,1.0,071226,,,A");
    ccaCan(0x40, movingRpm, 8); ccaCan(0x345, temps, 8); ccaCan(0x123, temps, 8);
    ccaOil(42.3f, 0);
    ccaTick(); serviceRadio();
    auto state = snapshot();
    assert(state.phase == Phase::streaming && saves == 1);
    assert(state.values.canPackets == 3 && state.values.gpsPackets == 1);
    const auto& v = state.values;
    assert(v.psiTenths.fresh(clockMs, Telemetry::oilMs) && v.psiTenths.value == 423);
    assert(v.rpm.value == 1786 && v.oilC.value == 100 && v.coolantC.value == 85);
    assert(v.speedCentiKmh.value == 9656 && std::fabs(Telemetry::mph(v.speedCentiKmh.value)-60) < .01);
    std::cout << "PASS CCA -> notifications -> dash: " << v.psiTenths.value/10.0 << " psi, "
              << std::fixed << std::setprecision(2) << Telemetry::mph(v.speedCentiKmh.value)
              << " GPS mph, " << v.rpm.value << " rpm, " << v.oilC.value << "/" << v.coolantC.value
              << " C oil/coolant; phone-free lap unavailable\n";

    const auto at = clockMs;
    assert(!v.psiTenths.fresh(at+100, Telemetry::oilMs) && !v.speedCentiKmh.fresh(at+500, Telemetry::gpsMs));
    advance(20); ccaOil(NAN, 0x20); ccaTick();
    assert(!snapshot().values.psiTenths.available && snapshot().values.oilFlags == 0x20);
    advance(20); ccaOil(0, 0); ccaTick();
    assert(snapshot().values.psiTenths.available && snapshot().values.psiTenths.value == 0);
    advance(20); ccaOil(NAN, 0x10); ccaTick();
    assert(!snapshot().values.psiTenths.available && snapshot().values.oilFlags == 0x10);

    for (int tick=1; tick<=3000; ++tick) {  // 60 seconds at the configured 20 ms oil publication.
        advance(20);
        ccaOil(42.3f,0); ccaCan(0x40,movingRpm,8); ccaCan(0x345,temps,8);
        if (tick % 5 == 0) {
            const unsigned tenths = unsigned(tick/5);
            char utc[16];
            snprintf(utc,sizeof(utc),"12%02u%02u.%u00",tenths/600,(tenths/10)%60,tenths%10);
            std::string t(utc);
            ccaNmea("GPGGA,"+t+",3345.0,N,11200.0,W,1,08,1.2,251.0,M,0,M,,");
            ccaNmea("GPRMC,"+t+",A,3345.0,N,11200.0,W,52.14,1.0,071226,,,A");
        }
        ccaTick();
    }
    state = snapshot();
    assert(state.values.gpsPackets == 601 && state.values.canPackets == 5106);
    std::cout << "PASS 60 s sustained: 3000 oil, 1500 rpm, 600 temperature, 600 GPS packets\n";
    advance(501); ccaTick();
    assert(!snapshot().values.speedCentiKmh.available);
    NimBLEDevice::client.disconnect();
    assert(snapshot().phase == Phase::retry && !snapshot().values.rpm.available && !snapshot().values.psiTenths.available);
    ccaResetFilters(); sim::air = {second};
    advance(1001);
    assert(snapshot().phase == Phase::waitingPeer);
    sim::air = {second,car}; sim::writes.clear();
    advance(1001);
    assert(sim::connected && sim::lastPeer.type == 0 && sim::writes == expected);
    assert(snapshot().phase == Phase::waitingData && !snapshot().values.speedCentiKmh.available);
    assert(stored.type == 0 && !memcmp(stored.address,car.address.bytes.data(),6));
    std::cout << "PASS loss/freshness, explicit invalid oil, genuine zero, same-board reconnect and resubscription\n";
}

void decoderEdges() {
    Telemetry v;
    uint8_t oil[] = {0x10,7,0,0,0x01,0xa7,0,0,0,0,0,0};
    assert(v.receive(canId,oil,12,1) && v.psiTenths.value == 423);
    assert(!v.receive(canId,oil,7,2) && !v.psiTenths.available);
    oil[4] = oil[5] = 0xff;
    assert(v.receive(canId,oil,12,3) && !v.psiTenths.available);
    uint8_t packet[20]{};
    packet[3] = 0x48; packet[14] = 0x8f; packet[15] = 0xa0;
    const uint64_t at = (uint64_t(1)<<32)-10;
    assert(v.receive(gpsId,packet,20,at) && v.speedCentiKmh.value == 40000);
    assert(v.receive(gpsId,packet,20,at+500) && !v.speedCentiKmh.fresh(at+500, Telemetry::gpsMs));
    packet[3] = 0;
    assert(v.receive(gpsId,packet,20,at+501) && !v.speedCentiKmh.available);
    packet[3] = 0x48;
    assert(v.receive(gpsId,packet,20,at+502) && !v.speedCentiKmh.available);
    packet[2] = 1;
    assert(v.receive(gpsId,packet,20,at+503) && v.speedCentiKmh.available);
    packet[14] = packet[15] = 0xff;
    assert(v.receive(gpsId,packet,20,at+504) && !v.speedCentiKmh.available);
    assert(!v.receive(gpsId,packet,19,at+505) && !v.speedCentiKmh.available);
}

void replay(const char* path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open RX trace");
    Telemetry decoded;
    uint64_t lastTime = 0;
    unsigned session = 0, sessions = 0, total = 0, accepted = 0;
    std::string line;
    while (std::getline(input,line)) {
        if (line.rfind("BOOT ",0) == 0) { session = 0; decoded = {}; lastTime = 0; continue; }
        if (line.rfind("TRACE GAP ",0) == 0) throw std::runtime_error("trace contains a transport gap");
        if (line.rfind("RX ",0) != 0) continue;
        std::istringstream row(line.substr(3));
        uint64_t at;
        unsigned current, ch;
        std::string hex, extra;
        if (!(row >> current >> at >> std::hex >> ch >> hex) || (row >> extra) ||
            !current || ch > 0xffff || current < session || at < lastTime || hex.size() % 2 || hex.size() > 40 ||
            hex.find_first_not_of("0123456789abcdefABCDEF") != std::string::npos)
            throw std::runtime_error("invalid or out-of-order RX record");
        if (current != session) { decoded = {}; session = current; ++sessions; }
        uint8_t bytes[20]{};
        for (size_t i=0; i<hex.size(); i+=2) bytes[i/2] = std::stoul(hex.substr(i,2),nullptr,16);
        accepted += decoded.receive(ch,bytes,hex.size()/2,at);
        ++total; lastTime = at;
    }
    if (!accepted) throw std::runtime_error("no recognized CCA notifications in trace");
    std::cout << "Replay: " << accepted << "/" << total << " recognized notifications across "
              << sessions << " session(s)\n";
}
}  // namespace

namespace dashlink {
uint64_t nowMs() { return clockMs; }
bool savePeer(const Peer& peer) { stored = peer; ++saves; return true; }
void tracePacket(uint32_t session, uint64_t at, uint16_t ch, const uint8_t* data, size_t size) {
    ++captured;
    if (!trace.is_open()) return;
    trace << "RX " << session << ' ' << at << ' ' << std::hex << std::setfill('0') << std::setw(4) << ch << ' ';
    for (size_t i=0; i<size; ++i) trace << std::setw(2) << unsigned(data[i]);
    trace << std::dec << '\n';
}
}  // namespace dashlink

int main(int argc, char** argv) {
    try {
        if (argc == 3 && std::string(argv[1]) == "--replay") { replay(argv[2]); return 0; }
        if (argc == 3 && std::string(argv[1]) == "--trace-out") {
            trace.open(argv[2]);
            if (!trace) throw std::runtime_error("cannot create trace");
        } else if (argc != 1) throw std::runtime_error("invalid option");
        runSession();
        decoderEdges();
        std::cout << "PASS malformed lengths, reserved values, GPS duplicate/fix loss, coarse speed, wrap\n";
        if (trace.is_open()) { trace.close(); replay(argv[2]); }
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
    return 0;
}
