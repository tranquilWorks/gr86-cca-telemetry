// Host boundary for the display's GATT server. The phone and CCA links are independent.
#pragma once
#include <deque>
#include <map>

constexpr uint16_t BLE_HS_CONN_HANDLE_NONE = 0xffff;
constexpr int BLE_GAP_EVENT_NOTIFY_TX = 1, BLE_HS_EDONE = 14;
namespace NIMBLE_PROPERTY { constexpr unsigned INDICATE = 1, WRITE = 2, WRITE_NR = 4, READ = 8, NOTIFY = 16; }

struct ble_gap_event {
    int type;
    struct { bool indication; int status; uint16_t conn_handle, attr_handle; } notify_tx;
};
struct NimBLEConnInfo {
    uint16_t handle;
    uint16_t getMTU() const { return 23; }
    uint16_t getConnHandle() const { return handle; }
};
struct NimBLEServer;
struct NimBLEServerCallbacks {
    virtual ~NimBLEServerCallbacks() = default;
    virtual void onConnect(NimBLEServer*, NimBLEConnInfo&) {}
    virtual void onMTUChange(uint16_t, NimBLEConnInfo&) {}
    virtual void onDisconnect(NimBLEServer*, NimBLEConnInfo&, int) {}
};
struct NimBLECharacteristic;
struct NimBLECharacteristicCallbacks {
    virtual ~NimBLECharacteristicCallbacks() = default;
    virtual void onStatus(NimBLECharacteristic*, int) {}
    virtual void onSubscribe(NimBLECharacteristic*, NimBLEConnInfo&, uint16_t) {}
    virtual void onWrite(NimBLECharacteristic*, NimBLEConnInfo&) {}
};
namespace sim {
struct Indication { uint16_t handle; std::vector<uint8_t> data; };
inline std::deque<Indication> indications;
inline bool failIndication = false;
inline int (*gapHandler)(ble_gap_event*, void*) = nullptr;
}

struct NimBLECharacteristic {
    uint16_t id;
    unsigned properties;
    size_t maxLength;
    struct Data : std::vector<uint8_t> {
        using std::vector<uint8_t>::operator=;
        operator std::string() const { return {begin(),end()}; }
    };
    Data bytes;
    NimBLECharacteristicCallbacks* cb = nullptr;
    std::function<void(const std::vector<uint8_t>&)> receiver;
    void setValue(const uint8_t* p, size_t n) { bytes.assign(p,p+n); }
    bool notify() {
        if (!receiver) return false;
        receiver(bytes);
        return true;
    }
    void setCallbacks(NimBLECharacteristicCallbacks* value) { cb = value; }
    const Data& getValue() const { return bytes; }
    uint16_t getHandle() const { return 0x30 + id; }
    bool indicate(const uint8_t* p, size_t n, uint16_t handle = BLE_HS_CONN_HANDLE_NONE) {
        assert(n && n <= maxLength && (properties & NIMBLE_PROPERTY::INDICATE));
        if (sim::failIndication) return false;
        sim::indications.push_back({handle, {p,p+n}});
        return true;
    }
    void write(NimBLEConnInfo from, const std::vector<uint8_t>& value) {
        bytes = value; cb->onWrite(this, from);
    }
    void subscription(NimBLEConnInfo from, uint16_t bits) { cb->onSubscribe(this, from, bits); }
    void status(NimBLEConnInfo from, int code) {
        ble_gap_event e{BLE_GAP_EVENT_NOTIFY_TX, {true, code, from.handle, getHandle()}};
        assert(sim::gapHandler);
        sim::gapHandler(&e, nullptr);
    }
};
struct NimBLEService {
    uint16_t id = 0;
    std::map<uint16_t,NimBLECharacteristic> chars;
    NimBLECharacteristic* createCharacteristic(NimBLEUUID uuid, unsigned flags, size_t n = 512) {
        return &chars.emplace(uuid.value,NimBLECharacteristic{uuid.value,flags,n,{},nullptr,{}}).first->second;
    }
    bool start() { return true; }
};
struct NimBLEAdvertising {
    std::string name;
    bool onAir = false;
    uint16_t serviceId = 0;
    void setMinInterval(int) {}
    void setMaxInterval(int) {}
    void enableScanResponse(bool) {}
    bool setName(const std::string& s) { name = s; return true; }
    bool addServiceUUID(NimBLEUUID id) { serviceId = id.value; return true; }
    bool isAdvertising() const { return onAir; }
    bool start() { onAir = true; return true; }
};
struct NimBLEServer {
    NimBLEService service;
    NimBLEServerCallbacks* cb = nullptr;
    bool connected = false;
    void advertiseOnDisconnect(bool) {}
    unsigned getConnectedCount() const { return connected; }
    std::vector<uint16_t> getPeerDevices() const { return {12}; }
    void setCallbacks(NimBLEServerCallbacks* value, bool) { cb = value; }
    NimBLEService* createService(NimBLEUUID uuid) { service.id = uuid.value; return &service; }
    void disconnect(uint16_t handle) { NimBLEConnInfo peer{handle}; cb->onDisconnect(this, peer, 0); }
};
