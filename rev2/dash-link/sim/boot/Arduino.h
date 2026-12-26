// Host boundary for the actual Arduino setup(), loop(), controls task and USB capture.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

namespace host {
inline uint64_t clock = 0;
inline void (*controls)(void*) = nullptr;
inline std::deque<char> input;
struct Restart {};
struct Stop {};
void tick();
}
struct SerialPort {
    std::string written;
    void setRxBufferSize(unsigned) {}
    void setTxBufferSize(unsigned) {}
    void begin(int) {}
    int availableForWrite() const { return 4096; }
    void write(const uint8_t* p, size_t n) { written.append(reinterpret_cast<const char*>(p),n); }
    int available() { return int(host::input.size()); }
    int read() { char c = host::input.front(); host::input.pop_front(); return c; }
    void println(const char* s) { std::puts(s); }
    void print(const char* s) { std::cout << s; }
    void print(double x, int) { std::printf("%.2f",x); }
    template<class... T> void printf(const char* fmt, T... args) { std::printf(fmt,args...); }
};
inline SerialPort Serial;
inline SerialPort senderUsb;
constexpr int SERIAL_8N1 = 1;
inline uint32_t millis() { return uint32_t(host::clock); }
inline uint32_t micros() { return uint32_t(host::clock * 1000); }
inline void delayMicroseconds(unsigned) {}
struct DisplaySerial {
    bool started = false;
    uint64_t readyAt = 0, arrival = 0;
    std::deque<uint8_t> input;
    std::deque<uint8_t> output;
    void begin(unsigned baud, int, int rx, int tx) {
        if (baud != 250000 || rx != 43 || tx != 44) throw std::runtime_error("wrong display UART");
        started = true;
    }
    size_t available() const { return host::clock*1000 >= readyAt ? input.size() : 0; }
    int read() { const int value = input.front(); input.pop_front(); return value; }
    void write(const uint8_t* bytes, size_t size) {
        if (!input.empty() || !output.empty()) throw std::runtime_error("bus collision");
        output.assign(bytes,bytes+size);
        arrival = host::clock*1000 + 240 + 40*size;
    }
    void flush() {}
};
inline DisplaySerial Serial1;
struct Esp { void restart() { throw host::Restart{}; } };
inline Esp ESP;
struct Queue {
    std::deque<std::vector<uint8_t>> rows;
    size_t capacity = 0, bytes = 0;
};
using QueueHandle_t = Queue*;
constexpr int pdTRUE = 1, pdPASS = 1;
inline QueueHandle_t xQueueCreate(size_t n, size_t bytes) {
    static Queue q;
    q.capacity = n; q.bytes = bytes; return &q;
}
inline int xQueueSend(Queue* q, const void* value, int) {
    if (q->rows.size() == q->capacity) return 0;
    const auto* p = static_cast<const uint8_t*>(value);
    q->rows.emplace_back(p, p+q->bytes);
    return 1;
}
inline int xQueueReceive(Queue* q, void* dest, int) {
    if (q->rows.empty()) return 0;
    std::memcpy(dest,q->rows.front().data(),q->bytes); q->rows.pop_front(); return 1;
}
inline int xTaskCreatePinnedToCore(void (*fn)(void*), const char*, unsigned, void*, int, void*, int) {
    host::controls = fn; return pdPASS;
}
inline unsigned pdMS_TO_TICKS(unsigned ms) { return ms; }
inline void vTaskDelay(unsigned ms) { host::clock += ms; host::tick(); }
inline void delay(unsigned ms) { host::clock += ms; }
