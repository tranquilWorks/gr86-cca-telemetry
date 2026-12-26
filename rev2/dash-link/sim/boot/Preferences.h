#pragma once
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>

class Preferences {
    std::filesystem::path dir;
public:
    bool begin(const char* name, bool) {
        dir = std::filesystem::path(std::getenv("DASH_TEST_NVS")) / name;
        std::filesystem::create_directories(dir); return true;
    }
    bool isKey(const char* key) const { return std::filesystem::exists(dir / key); }
    bool remove(const char* key) { return std::filesystem::remove(dir / key); }
    size_t getBytesLength(const char* key) const { return isKey(key) ? std::filesystem::file_size(dir / key) : 0; }
    size_t getBytes(const char* key, void* bytes, size_t n) const {
        std::ifstream f(dir/key, std::ios::binary);
        return size_t(f.read(static_cast<char*>(bytes), n).gcount());
    }
    size_t putBytes(const char* key, const void* bytes, size_t n) {
        std::ofstream f(dir/key, std::ios::binary);
        return f.write(static_cast<const char*>(bytes), n) && f.flush() ? n : 0;
    }
    bool getBool(const char* key, bool initial) const {
        uint8_t value = initial;
        getBytes(key,&value,1); return value != 0;
    }
    uint8_t getUChar(const char* key, uint8_t initial) const {
        uint8_t value = initial;
        getBytes(key,&value,1); return value;
    }
    size_t putUChar(const char* key, uint8_t value) { return putBytes(key,&value,1); }
};
