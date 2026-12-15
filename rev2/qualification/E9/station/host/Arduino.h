#pragma once
#include <cstdint>
struct Chip { uint64_t getEfuseMac() const {return 0x090000000002ULL;} };
inline Chip ESP;
