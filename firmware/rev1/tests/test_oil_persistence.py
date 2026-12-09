"""Exercise Rev1 oil calibration commit and recovery against the actual persistent codec."""
from pathlib import Path
import subprocess
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "cca_telemetry/src"


class Persistence(unittest.TestCase):
    def test_device_bound_transaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "Arduino.h").write_text("""
#pragma once
#include <cstdint>
struct Chip { uint64_t getEfuseMac() const; };
extern Chip ESP;
""")
            (path / "Preferences.h").write_text("""
#pragma once
#include <cstddef>
struct Preferences {
 bool begin(const char*,bool);
 size_t getBytes(const char*,void*, size_t);
 size_t putBytes(const char*,const void*,size_t);
 void end() {}
};
""")
            fixture = r"""
#include "oil_model.cpp"
#include <array>
#include <cassert>
#include <cstring>
Chip ESP;
uint64_t device=0x123456789abc;
bool available=true,shortWrite=false,nvsWriteInProgress=false;
std::array<uint8_t,sizeof(oil::Calibration)> storage{};
uint64_t Chip::getEfuseMac() const{return device;}
ScopedNvsWrite::ScopedNvsWrite(){assert(!nvsWriteInProgress);nvsWriteInProgress=true;}
ScopedNvsWrite::~ScopedNvsWrite(){nvsWriteInProgress=false;}
bool Preferences::begin(const char* ns,bool){assert(!strcmp(ns,"cca_rev1"));return available;}
size_t Preferences::putBytes(const char* name,const void* src,size_t count){
 assert(nvsWriteInProgress && !strcmp(name,"oil_model") && count==storage.size());
 if(shortWrite)return count-1;
 memcpy(storage.data(),src,count);return count;
}
size_t Preferences::getBytes(const char* name,void* dst,size_t count){
 assert(!strcmp(name,"oil_model") && count==storage.size());memcpy(dst,storage.data(),count);return count;
}
int main(){
 oil::Calibration active{},draft{};
 draft.signal.volts[0]=.125f;draft.signal.points=1;
 assert(oil::save(active,draft));
 const auto saved=active;
 assert(saved.deviceId==device && saved.crc && saved.signal.volts[0]==.125f);
 draft.signal.volts[0]=.25f;
 for(unsigned cause=0;cause<3;++cause){
   device=cause==0?0:saved.deviceId;available=cause!=1;shortWrite=cause==2;
   assert(!oil::save(active,draft));
   assert(active.crc==saved.crc && active.deviceId==saved.deviceId && active.signal.volts[0]==.125f);
 }
 available=true;shortWrite=false;device=saved.deviceId;
 oil::Calibration loaded{};
 assert(oil::load(loaded) && loaded.crc==saved.crc);
 ++device;assert(!oil::load(loaded));--device;
 storage[sizeof(loaded.version)+sizeof(loaded.reserved)+sizeof(loaded.deviceId)]^=1;
 assert(!oil::load(loaded));assert(loaded.signal.volts[0]==.125f);
 assert(oil::save(active,draft) && active.crc!=saved.crc && active.signal.volts[0]==.25f);
 assert(!nvsWriteInProgress);
}
"""
            executable = path / "check"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", path,
                            "-I", SRC, "-x", "c++", "-", "-o", executable], input=fixture,
                           text=True, check=True)
            subprocess.run([executable], check=True)
