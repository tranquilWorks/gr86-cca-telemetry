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
    void begin(int) {}
    int available() { return int(host::input.size()); }
    int read() { char c = host::input.front(); host::input.pop_front(); return c; }
    void println(const char* s) { std::puts(s); }
    void print(const char* s) { std::cout << s; }
    void print(double x, int) { std::printf("%.2f",x); }
    template<class... T> void printf(const char* fmt, T... args) { std::printf(fmt,args...); }
};
inline SerialPort Serial;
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
