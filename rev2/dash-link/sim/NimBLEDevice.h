// Host ATT/GAP boundary for the unmodified dash radio adapter. No RF timing model.
#pragma once
#include <array>
#include <cassert>
#include <cstdint>
#include <functional>
#include <string>
#include <utility>
#include <vector>
void ccaFilter(const uint8_t*, size_t);

struct NimBLEUUID {
    explicit NimBLEUUID(uint16_t value) : value(value) {}
    uint16_t value;
};
struct NimBLEAddress {
    uint8_t type = 0;
    std::array<uint8_t,6> bytes{};
    uint8_t getType() const { return type; }
    const uint8_t* getVal() const { return bytes.data(); }
};
struct NimBLEAdvertisedDevice {
    NimBLEAddress address;
    std::string name = "CAN Telemetry";
    uint16_t uuid = 0x1ff8;
    bool connectable = true;
    bool isConnectable() const { return connectable; }
    const std::string& getName() const { return name; }
    bool isAdvertisingService(NimBLEUUID id) const { return uuid == id.value; }
    const NimBLEAddress& getAddress() const { return address; }
};
namespace sim {
inline std::vector<NimBLEAdvertisedDevice> air;
inline std::vector<std::vector<uint8_t>> writes;
inline std::vector<uint16_t> subscribed;
inline int scans = 0, connects = 0, failWrite = 0;
inline uint16_t missingCccd = 0, failSub = 0;
inline bool busy = false, connected = false, hasService = true;
inline NimBLEAddress lastPeer;
}
struct NimBLEScanResults {
    std::vector<NimBLEAdvertisedDevice> devices;
    int getCount() const { return int(devices.size()); }
    const NimBLEAdvertisedDevice* getDevice(int i) const { return &devices.at(i); }
};
struct NimBLEScan {
    void setActiveScan(bool) {}
    void setMaxResults(int) {}
    NimBLEScanResults getResults(int, bool) { ++sim::scans; return {sim::air}; }
    void clearResults() {}
};
struct NimBLERemoteCharacteristic {
    using Notify = std::function<void(NimBLERemoteCharacteristic*, uint8_t*, size_t, bool)>;
    explicit NimBLERemoteCharacteristic(uint16_t id) : id(id) {}
    uint16_t id;
    Notify callback;
    bool canNotify() const { return id == 1 || id == 3; }
    bool canWrite() const { return id == 2; }
    const void* getDescriptor(NimBLEUUID d) const {
        return d.value == 0x2902 && id != sim::missingCccd ? this : nullptr;
    }
    bool subscribe(bool notify, Notify fn, bool response) {
        assert(notify && response && sim::connected);
        if (id == sim::failSub) return false;
        sim::subscribed.push_back(id);
        callback = std::move(fn);
        return true;
    }
    bool writeValue(const uint8_t* bytes, size_t size, bool response) {
        assert(canWrite() && response && sim::connected);
        sim::writes.emplace_back(bytes, bytes + size);
        if (sim::writes.size() == size_t(sim::failWrite)) return false;
        ccaFilter(bytes, size);
        return true;
    }
};
struct NimBLERemoteService {
    NimBLERemoteCharacteristic can{1}, filter{2}, gps{3}, time{4};
    NimBLERemoteCharacteristic* getCharacteristic(NimBLEUUID id) {
        switch (id.value) {
        case 1: return &can; case 2: return &filter; case 3: return &gps; case 4: return &time;
        default: return nullptr;
        }
    }
};
struct NimBLEClient;
struct NimBLEClientCallbacks {
    virtual ~NimBLEClientCallbacks() = default;
    virtual void onDisconnect(NimBLEClient*, int) {}
};
struct NimBLEClient {
    NimBLEClientCallbacks* cb = nullptr;
    NimBLERemoteService service;
    void setClientCallbacks(NimBLEClientCallbacks* x, bool) { cb = x; }
    void setConnectTimeout(int) {}
    void setConnectionParams(int, int, int, int) {}
    bool isConnected() const { return sim::connected; }
    bool connect(const NimBLEAddress& addr, bool rediscover, bool async, bool) {
        assert(rediscover && !async);
        ++sim::connects;
        sim::lastPeer = addr;
        return sim::connected = !sim::busy;
    }
    NimBLERemoteService* getService(NimBLEUUID id) {
        return sim::connected && sim::hasService && id.value == 0x1ff8 ? &service : nullptr;
    }
    void disconnect() {
        sim::connected = false;
        service.can.callback = service.gps.callback = nullptr;
        if (cb) cb->onDisconnect(this, 0);
    }
};
#include "monitor_gatt.h"
struct NimBLEDevice {
    static inline NimBLEClient client;
    static inline NimBLEScan scan;
    static inline NimBLEServer server;
    static inline NimBLEAdvertising advertising;
    static inline NimBLEServer logger;
    static inline NimBLEAdvertising loggerAdv;
    static inline bool sender = false;
    static bool init(const char* name) { sender = std::string(name) == "GR86 Bench"; return true; }
    static NimBLEClient* createClient() { return &client; }
    static NimBLEScan* getScan() { return &scan; }
    static NimBLEServer* createServer() { return sender ? &logger : &server; }
    static NimBLEAdvertising* getAdvertising() { return sender ? &loggerAdv : &advertising; }
    static bool setCustomGapHandler(int (*fn)(ble_gap_event*, void*)) { sim::gapHandler = fn; return true; }
};
