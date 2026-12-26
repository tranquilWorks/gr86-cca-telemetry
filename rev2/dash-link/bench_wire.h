#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

// ASCII envelope for a single complete COBS frame over native USB only.
// Physical UART traffic always uses the original binary bytes.
namespace bench {
constexpr size_t maxBytes = 283;
constexpr size_t maxLine = 4 + 2 * maxBytes + 2;

inline int nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}
inline size_t decode(const char* line, uint8_t (&bytes)[maxBytes]) {
    if (std::strncmp(line, "BUS ", 4)) return 0;
    const size_t n = std::strlen(line + 4);
    if (!n || n % 2 || n > 2 * maxBytes) return 0;
    for (size_t i = 0; i < n / 2; ++i) {
        const int a = nibble(line[4+2*i]), b = nibble(line[5+2*i]);
        if (a < 0 || b < 0) return 0;
        bytes[i] = uint8_t(16*a + b);
        if (!bytes[i] && i+1 != n/2) return 0;
    }
    return bytes[n/2-1] == 0 ? n/2 : 0;
}
template<class Port, class Packet>
void send(Port& usb, const Packet& frame) {
    if (!frame.length || frame.length > maxBytes) return;
    char line[maxLine] = "BUS ";
    constexpr char hex[] = "0123456789ABCDEF";
    for (size_t i = 0; i < frame.length; ++i) {
        line[4+2*i] = hex[frame.bytes[i] >> 4];
        line[5+2*i] = hex[frame.bytes[i] & 15];
    }
    const size_t n = 4 + 2*frame.length;
    line[n] = '\n';
    if (usb.availableForWrite() >= int(n+1))
        usb.write(reinterpret_cast<const uint8_t*>(line), n+1);
}

struct Console {
    char line[maxLine]{};
    size_t used = 0;
    bool overflow = false;

    template<class Port, class Handler>
    void read(Port& usb, Handler handle) {
        for (size_t i = 0; i < 1024 && usb.available(); ++i) {
            const int c = usb.read();
            if (c < 0) break;
            if (c == '\r' || c == '\n') {
                if (used && !overflow) {
                    line[used] = 0;
                    handle(line);
                }
                used = 0;
                overflow = false;
            } else if (!c || used >= sizeof(line)-1) overflow = true;
            else line[used++] = char(c >= 'a' && c <= 'z' ? c - 'a' + 'A' : c);
        }
    }
};
}  // namespace bench
