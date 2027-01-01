#include "link.h"
#include <NimBLEDevice.h>
#include <mutex>

namespace dashlink {
namespace {
std::mutex guard;
Snapshot state;
NimBLEClient* client = nullptr;
Peer target{}, saved{};
bool haveSaved = false;
uint64_t retryAt = 0;
constexpr unsigned scanMs = 1500, backoffMs = 1000, quietMs = 3500;

void resetLink(Phase phase) {
    std::lock_guard<std::mutex> lock(guard);
    state.values = {};
    state.lastPacket = 0;
    state.phase = phase;
    retryAt = nowMs() + backoffMs;
}

class Callbacks : public NimBLEClientCallbacks {
    void onDisconnect(NimBLEClient*, int) override { resetLink(Phase::retry); }
} callbacks;

void received(uint16_t characteristic, uint8_t* data, size_t size, bool notification) {
    if (!notification) return;
    const uint64_t now = nowMs();
    std::lock_guard<std::mutex> lock(guard);
    if (state.phase != Phase::waitingData && state.phase != Phase::streaming) return;
    tracePacket(state.sessions, now, characteristic, data, size);
    if (state.values.receive(characteristic, data, size, now)) {
        state.phase = Phase::streaming;
        state.lastPacket = now;
    }
}

bool subscribe(NimBLERemoteCharacteristic* ch, uint16_t id) {
    // NimBLE 2.3.6 subscribe() can succeed locally when the CCCD is absent.
    if (!ch || !ch->canNotify() || !ch->getDescriptor(NimBLEUUID(uint16_t(0x2902)))) return false;
    return ch->subscribe(true, [id](NimBLERemoteCharacteristic*, uint8_t* p, size_t n, bool notify) {
        received(id, p, n, notify);
    }, true);
}

bool configure() {
    auto* service = client->getService(NimBLEUUID(serviceId));
    if (!service) return false;
    auto* filter = service->getCharacteristic(NimBLEUUID(filterId));
    if (!filter || !filter->canWrite()) return false;
    const uint8_t deny = 0;
    if (!filter->writeValue(&deny, 1, true)) return false;
    struct Request { uint16_t pid, interval; };
    for (Request request : {Request{pressurePid, 20}, Request{rpmPid, 40}, Request{temperaturesPid, 100}}) {
        const uint8_t allow[] = {2, uint8_t(request.interval >> 8), uint8_t(request.interval),
                                0, 0, uint8_t(request.pid >> 8), uint8_t(request.pid)};
        if (!filter->writeValue(allow, sizeof(allow), true)) return false;
    }
    return subscribe(service->getCharacteristic(NimBLEUUID(canId)), canId) &&
           subscribe(service->getCharacteristic(NimBLEUUID(gpsId)), gpsId);
}

void dropLink() {
    resetLink(Phase::retry);
    if (client && client->isConnected()) client->disconnect();
}

bool discover(NimBLEAddress& address) {
    auto* scan = NimBLEDevice::getScan();
    // The E9.20 ADV contains both the name and service without a scan response.
    const auto results = scan->getResults(scanMs, false);
    unsigned candidates = 0;
    for (int i = 0; i < results.getCount(); ++i) {
        const auto* adv = results.getDevice(i);
        if (!adv || !adv->isConnectable() || adv->getName() != "CAN Telemetry" ||
            !adv->isAdvertisingService(NimBLEUUID(serviceId))) continue;
        const auto& found = adv->getAddress();
        Peer peer{found.getType(), {}};
        std::memcpy(peer.address, found.getVal(), sizeof(peer.address));
        if (haveSaved && !(peer == saved)) continue;
        if (!candidates || !(peer == target)) ++candidates;
        target = peer;
        address = found;  // Copy before releasing scan results.
    }
    const bool truncated = !haveSaved && results.getCount() >= 48;
    scan->clearResults();
    if (candidates == 1 && !truncated) return true;
    resetLink(candidates > 1 || truncated ? Phase::ambiguous : Phase::waitingPeer);
    return false;
}
}  // namespace

void beginRadio(const Peer* remembered) {
    haveSaved = remembered != nullptr;
    if (haveSaved) saved = *remembered;
    client = NimBLEDevice::init("GR86 Dash") ? NimBLEDevice::createClient() : nullptr;
    if (!client) { resetLink(Phase::radioError); return; }
    auto* scan = NimBLEDevice::getScan();
    scan->setActiveScan(false);
    scan->setMaxResults(48);
    client->setClientCallbacks(&callbacks, false);
    client->setConnectTimeout(3000);
    client->setConnectionParams(12, 24, 0, 200);
    resetLink(Phase::scanning);
}

Snapshot snapshot() {
    std::lock_guard<std::mutex> lock(guard);
    return state;
}

void serviceRadio() {
    if (!client) return;
    const uint64_t now = nowMs();
    if (client->isConnected()) {
        bool healthy, remember;
        {
            std::lock_guard<std::mutex> lock(guard);
            const bool subscribed = state.phase == Phase::streaming || state.phase == Phase::waitingData;
            healthy = subscribed && (now < state.lastPacket || now - state.lastPacket < quietMs);
            remember = healthy && state.phase == Phase::streaming && !haveSaved;
        }
        if (!healthy) { dropLink(); return; }
        if (remember) {
            saved = target;
            haveSaved = true;
            savePeer(saved);  // Flash I/O stays outside the notification callback.
        }
        return;
    }
    {
        std::lock_guard<std::mutex> lock(guard);
        if (now < retryAt) return;
    }
    resetLink(Phase::scanning);
    NimBLEAddress address;
    if (!discover(address)) return;
    resetLink(Phase::connecting);
    if (!client->connect(address, true, false, false)) { dropLink(); return; }
    resetLink(Phase::configuring);
    if (!configure()) { dropLink(); return; }
    std::lock_guard<std::mutex> lock(guard);
    if (state.phase == Phase::configuring && client->isConnected()) {
        ++state.sessions;
        state.lastPacket = nowMs();
        state.phase = Phase::waitingData;
    }
}
}  // namespace dashlink
