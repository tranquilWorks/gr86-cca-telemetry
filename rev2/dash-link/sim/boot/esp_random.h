#pragma once
#include <cstring>
inline void esp_fill_random(void* p, size_t n) { std::memset(p,0x36,n); }
