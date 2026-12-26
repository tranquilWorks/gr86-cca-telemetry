#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace dashlink {

constexpr uint16_t serviceId = 0x1ff8, canId = 0x0001, filterId = 0x0002, gpsId = 0x0003;
constexpr unsigned pressurePid = 0x710, rpmPid = 0x040, temperaturesPid = 0x345;

struct Peer {
    uint8_t type = 0;
    uint8_t address[6]{};  // NimBLE native byte order.
    bool operator==(const Peer& rhs) const {
        return type == rhs.type && std::memcmp(address, rhs.address, sizeof(address)) == 0;
    }
};

struct Reading {
    int32_t value = 0;
    uint64_t at = 0;
    bool available = false;
    bool fresh(uint64_t now, unsigned maxAge) const {
        return available && now >= at && now - at < maxAge;
    }
};

struct Telemetry {
    Reading psiTenths, speedCentiKmh, rpm, oilC, coolantC;
    uint8_t oilFlags = 0;
    uint32_t gpsEpoch = 0;
    bool haveEpoch = false;
    unsigned canPackets = 0, gpsPackets = 0;
    bool receive(uint16_t characteristic, const uint8_t* data, size_t size, uint64_t now);
    static constexpr unsigned oilMs = 100, rpmMs = 100, tempMs = 500, gpsMs = 500;
    static double mph(int32_t centiKmh) { return centiKmh / 160.9344; }
};

enum class Phase { phone, scanning, waitingPeer, ambiguous, connecting, configuring,
                   waitingData, streaming, retry, radioError };
const char* phaseName(Phase phase);

struct Snapshot {
    Phase phase = Phase::phone;
    Telemetry values;
    uint64_t lastPacket = 0;
    uint32_t sessions = 0;
};

enum class Mode : uint8_t { phone, direct, monitor, hybrid, wired };
enum class Gesture { none, doubleTap, hold, cycle, clear, tap };
class ModeGesture {
public:
    Gesture report(unsigned contacts, uint64_t now, bool markTap = false);
    void cancel() { down = first = two = false; blocked = true; }
private:
    bool down = false, first = false, blocked = false, two = false;
    uint64_t pressed = 0, released = 0;
};

// The radio task owns discovery and GATT calls. The NimBLE task delivers notifications.
void beginRadio(const Peer* remembered);
void serviceRadio();
Snapshot snapshot();

// Platform boundaries. The native replay supplies a mock clock, peer store and ATT link.
uint64_t nowMs();
bool savePeer(const Peer& peer);
void tracePacket(uint32_t session, uint64_t at, uint16_t characteristic, const uint8_t* bytes, size_t size);
}  // namespace dashlink
