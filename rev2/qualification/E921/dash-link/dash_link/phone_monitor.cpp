#include "phone_monitor.h"
#include <NimBLEDevice.h>
#include <algorithm>
#include <mutex>

namespace phone_monitor {
namespace {
constexpr char name[] = "GR86 Dash";
constexpr uint16_t none = BLE_HS_CONN_HANDLE_NONE;
constexpr uint64_t refreshMs = 1000, responseMs = 2000, confirmationMs = 5000;
constexpr const char* equations[count] = {
    "channel(device(lap),lap_number)",
    "channel(device(lap),lap_time)*1000.0",
    "channel(device(lap),delta_lap_time)*1000.0",
    "channel(device(lap),previous_lap_time)*1000.0",
    "channel(device(lap),best_lap_time)*1000.0",
    "channel(device(gps),speed)*100.0",                // cm/s
    "channel(device(canbus),engine_oil_pressure)*10.0", // tenths of kPa
    "channel(device(canbus),rpm)"
};

NimBLEServer* server = nullptr;
NimBLEAdvertising* advertising = nullptr;
NimBLECharacteristic* config = nullptr;
std::mutex guard;
Snapshot view;
// Keep only the last displayed precision across withdrawals and BLE
// restarts. A cached word can arrive again after any of those events.
int lastOilTenth = -1;
unsigned requested = count;
uint16_t peer = none;
uint32_t generation = 0;
uint64_t nextAdvert = 0;

struct Exchange {
    bool clear = true, pending = false, last = false, awaitResult = false;
    unsigned field = 0, fragment = 0, retries = 0;
    int reply = -1;
    uint64_t sent = 0, due = 0;
} tx;

// Called with guard held. No BLE stack call is made under this lock.
void reset(Phase phase) {
    ++generation;
    tx = {};
    view = {};
    view.phase = phase;
}

void resolve(int result, uint64_t now) {
    tx.reply = -1;
    tx.awaitResult = tx.last = false;
    tx.fragment = 0;
    if (result == 1 && ++tx.retries <= 2) {
        tx.due = now + 100;
        return;
    }
    const uint8_t mask = uint8_t(1u << tx.field);
    if (result == 0) view.enabled |= mask;
    else view.rejected |= mask;
    tx.retries = 0;
    tx.due = now;
    if (++tx.field == requested) view.phase = view.enabled ? Phase::active : Phase::noChannels;
}

void confirmation(bool ok, uint64_t now) {
    if (!tx.pending) return;
    tx.pending = false;
    if (!ok) { reset(Phase::reconnect); return; }
    if (view.phase != Phase::configuring) return;
    if (tx.clear) { tx.clear = false; return; }
    if (tx.reply >= 0) resolve(tx.reply, now);
    else if (tx.last) { tx.awaitResult = true; tx.due = now + responseMs; }
    else ++tx.fragment;
}

size_t prepare(uint8_t (&out)[20], uint64_t now) {
    if (view.phase != Phase::configuring && view.phase != Phase::active) return 0;
    if (tx.pending) {
        // The stack cannot correlate a late confirmation to a new indication on this link.
        if (now - tx.sent >= confirmationMs) reset(Phase::reconnect);
        return 0;
    }
    if (now < tx.due) return 0;
    if (tx.awaitResult) { resolve(1, now); return 0; }
    size_t size = 1;
    if (view.phase == Phase::active) {
        out[0] = 4;  // Request unchanged fields too, including a genuine zero.
        tx.due = now + refreshMs;
    } else if (tx.clear) {
        out[0] = 0;
    } else {
        const char* part = equations[tx.field] + tx.fragment * 17;
        const size_t length = std::min<size_t>(17, std::strlen(part));
        tx.last = part[length] == 0;
        out[0] = tx.last ? 3 : 2;
        out[1] = tx.field + 1;
        out[2] = tx.fragment;
        std::memcpy(out + 3, part, length);
        size = 3 + length;
    }
    tx.pending = true;
    tx.sent = now;
    return size;
}

void acceptResult(const uint8_t* p, size_t n, uint64_t now) {
    if (view.phase != Phase::configuring || tx.clear || n < 2 || p[1] != tx.field + 1) return;
    if (!((p[0] <= 1 && n == 2) || (p[0] == 2 && n == 8))) return;
    if (p[0] == 0 && !tx.last) return;
    if (tx.pending) tx.reply = p[0];
    else resolve(p[0], now);
}

bool valid(Field id, int32_t value) {
    if (value == INT32_MAX || value == INT32_MIN) return false;
    if (id == delta) return true;
    if (id == lap || id == previous || id == best) return value > 0;
    if (id == pressure && value > 10343) return false; // E9.20 sensor full scale is 150 psi.
    if (id == rpm && value > 0x3fff) return false;
    return value >= 0;
}

void acceptValues(const uint8_t* p, size_t n, uint64_t now) {
    if (view.phase != Phase::active) return;
    // A malformed group may have contained a withdrawal. A repeated
    // pressure ID has no ordering information. Do not show either copy.
    if (!n || n > 20 || n % 5) {
        view.field[pressure] = {};
        return;
    }
    unsigned pressureWords = 0;
    for (size_t i = 0; i < n; i += 5) pressureWords += p[i] == pressure + 1;
    if (pressureWords > 1) view.field[pressure] = {};
    // Clear timing from the previous lap before applying any new fields in this same write.
    // RaceChrono may group up to four IDs in any order.
    for (int pass = 0; pass < 2; ++pass) {
        for (size_t i = 0; i < n; i += 5) {
            const unsigned id = p[i];
            if (!id || id > count || !(view.enabled & (1u << (id - 1)))) continue;
            const auto field = Field(id - 1);
            if ((field == lap) != (pass == 0)) continue;
            const uint32_t raw = (uint32_t(p[i+1]) << 24) | (uint32_t(p[i+2]) << 16) |
                                 (uint32_t(p[i+3]) << 8) | p[i+4];
            const int32_t value = int32_t(raw);
            const bool available = valid(field, value);
            const auto& old = view.field[field];
            if (field == pressure) {
                if (pressureWords > 1) continue;
                // RaceChrono can resend an unchanged field on our refresh
                // request. It supplies no evidence of another conversion.
                if (available) {
                    const int tenth = int(value / 6.894757293 + 0.5);
                    if (tenth == lastOilTenth) continue;
                    lastOilTenth = tenth;
                }
            }
            if (field == rpm) {
                if (!available) view.priorRpm = {};
                else if (old.available && value != old.value) view.priorRpm = old;
            }
            if (field == lap && (!available || !old.available || value != old.value)) {
                view.field[current] = {};
                view.field[delta] = {};
            }
            view.field[field] = {value, now, available};
        }
    }
}

class Connections final : public NimBLEServerCallbacks {
    void onConnect(NimBLEServer* srv, NimBLEConnInfo& info) override {
        {
            std::lock_guard<std::mutex> lock(guard);
            if (peer == none) {
                peer = info.getConnHandle();
                reset(Phase::waitingSubscription);
                return;
            }
        }
        srv->disconnect(info.getConnHandle());
    }
    void onDisconnect(NimBLEServer*, NimBLEConnInfo& info, int) override {
        std::lock_guard<std::mutex> lock(guard);
        if (peer != info.getConnHandle()) return;
        peer = none;
        nextAdvert = 0;
        reset(Phase::waitingPhone);
    }
} connections;

class Characteristics final : public NimBLECharacteristicCallbacks {
    void onSubscribe(NimBLECharacteristic* ch, NimBLEConnInfo& info, uint16_t bits) override {
        std::lock_guard<std::mutex> lock(guard);
        if (peer != info.getConnHandle() || ch != config || view.phase == Phase::reconnect) return;
        if ((bits & 2) && view.phase == Phase::waitingSubscription) reset(Phase::configuring);
        else if (!(bits & 2)) reset(tx.pending ? Phase::reconnect : Phase::waitingSubscription);
    }
    void onWrite(NimBLECharacteristic* ch, NimBLEConnInfo& info) override {
        const auto received = dashlink::nowMs();
        const auto bytes = ch->getValue();
        std::lock_guard<std::mutex> lock(guard);
        if (peer != info.getConnHandle()) return;
        const auto now = dashlink::nowMs();
        if (ch == config) acceptResult(bytes.data(), bytes.size(), now);
        else acceptValues(bytes.data(), bytes.size(), received);
    }
} characteristics;

// The ordinary characteristic status callback omits the connection handle.
int onGap(ble_gap_event* event, void*) {
    if (event->type == BLE_GAP_EVENT_NOTIFY_TX && event->notify_tx.indication &&
        event->notify_tx.status && config && event->notify_tx.attr_handle == config->getHandle()) {
        std::lock_guard<std::mutex> lock(guard);
        if (peer == event->notify_tx.conn_handle)
            confirmation(event->notify_tx.status == BLE_HS_EDONE, dashlink::nowMs());
    }
    return 0;
}
}  // namespace

void begin(bool lapsOnly) {
    requested = lapsOnly ? speed : count;
    if (!NimBLEDevice::init(name)) return;
    server = NimBLEDevice::createServer();
    if (!server) return;
    server->setCallbacks(&connections, false);
    auto* svc = server->createService(NimBLEUUID(dashlink::serviceId));
    if (!svc) return;
    config = svc->createCharacteristic(NimBLEUUID(uint16_t(5)), NIMBLE_PROPERTY::INDICATE | NIMBLE_PROPERTY::WRITE, 20);
    auto* values = svc->createCharacteristic(NimBLEUUID(uint16_t(6)), NIMBLE_PROPERTY::WRITE_NR, 20);
    if (!config || !values) return;
    config->setCallbacks(&characteristics);
    values->setCallbacks(&characteristics);
    if (!svc->start() || !NimBLEDevice::setCustomGapHandler(onGap)) return;
    advertising = NimBLEDevice::getAdvertising();
    if (!advertising || !advertising->setName(name) ||
        !advertising->addServiceUUID(NimBLEUUID(dashlink::serviceId))) return;
    reset(Phase::waitingPhone);
}

void service() {
    const auto now = dashlink::nowMs();
    uint8_t packet[20];
    uint32_t session;
    uint16_t handle;
    size_t size;
    bool reconnect, advertise;
    {
        std::lock_guard<std::mutex> lock(guard);
        size = prepare(packet, now);
        handle = peer;
        session = generation;
        reconnect = view.phase == Phase::reconnect && now >= tx.due;
        if (reconnect) tx.due = now + 1000;
        advertise = view.phase == Phase::waitingPhone && now >= nextAdvert;
        if (advertise) nextAdvert = now + 1000;
    }
    if (reconnect) server->disconnect(handle);
    else if (advertise && !advertising->isAdvertising()) advertising->start();
    else if (size && !config->indicate(packet, size, handle)) {
        std::lock_guard<std::mutex> lock(guard);
        if (generation == session) reset(Phase::reconnect);
    }
}

Snapshot snapshot() {
    std::lock_guard<std::mutex> lock(guard);
    return view;
}
}  // namespace phone_monitor
