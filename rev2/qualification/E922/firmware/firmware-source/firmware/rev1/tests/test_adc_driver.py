"""Exercise CRC-protected status and conversion reads in the actual ADS112C04 acquisition driver."""
from pathlib import Path
import binascii
import subprocess
import tempfile
import unittest
from sensor_bus_fixture import ARDUINO, WIRE

SRC = Path(__file__).resolve().parents[1] / "cca_telemetry/src"
MAIN = r"""
#include "ads112c04.h"
#include "board.h"
#include "sensor_bus.h"
#include "Wire.h"
#include <cassert>
#include <vector>
#include <cstdint>
TwoWire Wire;
uint32_t now;
bool railHealthy=true, readyPinLow=true, shortRead=false;
std::vector<uint8_t> tx, rx;
int statusBit=-1, resultBit=-1;
unsigned indexIntoReply, conversions, resets;
uint8_t selected, reg2, reg0, reg1;
int corruptReg=-1, dropAfterRead=-1, lowPin=-1;
uint32_t lastReadDelay=0;
const uint16_t registerCRC[256] = {REGISTER_CRCS};
uint8_t status=0xa0;
bool sensor_bus::ready(uint32_t) { return true; }
uint32_t micros() { return now; }
void pinMode(int, int) {}
int digitalRead(int pin) {
  if (pin==board::adcReady) return !readyPinLow;
  assert(pin==board::portFaultN || pin==board::coreRailsGood);
  return railHealthy && pin!=lowPin;
}
void TwoWire::beginTransmission(uint8_t address) { assert(address==0x40); tx.clear(); }
void TwoWire::write(uint8_t b) { tx.push_back(b); }
int TwoWire::endTransmission(bool stop) {
  selected=tx.at(0);
  if (selected==0x06) { assert(stop); reg2=0; ++resets; }
  if (selected==0x40) reg0=tx.at(1);
  if (selected==0x44) reg1=tx.at(1);
  if (selected==0x48) { assert(stop && tx.size()==2); reg2=tx.at(1); }
  if (selected==0x08) { assert(stop && reg2==0x20); ++conversions; }
  if (selected==0x28 || selected==0x20 || selected==0x24 || selected==0x10) assert(!stop);
  return 0;
}
size_t TwoWire::requestFrom(uint8_t address, size_t n) {
  assert(address==0x40 && reg2==0x20); indexIntoReply=0;
  int bit=-1;
  if (selected==0x20 || selected==0x24) {
    assert(n==3);
    uint8_t actual=selected==0x20?reg0:reg1;
    if (selected==corruptReg) actual^=0x10;
    uint16_t crc=registerCRC[actual];
    rx={actual,static_cast<uint8_t>(crc>>8),static_cast<uint8_t>(crc)};
  } else if (selected==0x28) {
    assert(n==3);
    // Golden CRCs from Python binascii.crc_hqx(data, 0xffff).
    if (status==0xa0) rx={0xa0,0x54,0x1a};
    else if (status==0x20) rx={0x20,0xc5,0x92};
    else { assert(status==0x80); rx={0x80,0x70,0x78}; }
    bit=statusBit;
  } else {
    assert(selected==0x10 && n==4);
    now+=lastReadDelay;
    if (dropAfterRead>=0) lowPin=dropAfterRead;
    rx={0x12,0x34,0x0e,0xc9};
    bit=resultBit;
  }
  if (bit>=0) rx[bit/8]^=static_cast<uint8_t>(1u<<(bit%8));
  if (shortRead) rx.pop_back();
  return rx.size();
}
int TwoWire::read() { return indexIntoReply<rx.size()?rx[indexIntoReply++]:-1; }
void startAfterRetry() {
  using namespace analog;
  now+=100001; unsigned was=resets;
  assert(service()==InputCount && resets==was+1);
  was=conversions;
  assert(service()==InputCount && conversions==was+1);
}
void assertCleared() {
  for (const auto& s : analog::latest().inputs) assert(!s.present);
}
int main() {
  using namespace analog;
  begin(); startAfterRetry(); assert(service()==Reference);
  assert(latest().inputs[Reference].present && latest().inputs[Reference].code==0x1234);
  unsigned n=0;
  // Each mutation is applied after a previous good scan. The scan must
  // invalidate every cached channel and restart with the reference monitor.
  for(int bit=0; bit<56; ++bit) {
    assert(service()==InputCount);
    if(bit<24) statusBit=bit; else resultBit=bit-24;
    assert(service()==InputCount); assertCleared();
    assert(failures()==++n && crcFailures()==n);
    statusBit=resultBit=-1;
    startAfterRetry(); assert(service()==Reference);
  }
  assert(service()==InputCount);
  status=0x20; assert(service()==InputCount && failures()==n);
  now+=5100; assert(service()==InputCount && failures()==n+1); assertCleared();
  startAfterRetry(); status=0x80; // Valid CRC, wrong converter configuration.
  assert(service()==InputCount && failures()==n+2 && crcFailures()==n); assertCleared();
  startAfterRetry(); status=0xa0; shortRead=true;
  assert(service()==InputCount && failures()==n+3 && crcFailures()==n); assertCleared();
  shortRead=false; startAfterRetry(); assert(service()==Reference);
  assert(configurationFailures()==1);
  for (int reg : {0x20, 0x24}) {
    assert(service()==InputCount); corruptReg=reg;
    unsigned previous=configurationFailures(); assert(service()==InputCount);
    assertCleared(); assert(configurationFailures()==previous+1 && crcFailures()==n);
    corruptReg=-1; startAfterRetry(); assert(service()==Reference);
  }
  // RDATA may finish after the check performed when servicing DRDY. Exercise
  // both rails independently, even when every returned byte has a valid CRC.
  for (int pin : {board::portFaultN,board::coreRailsGood}) {
    assert(service()==InputCount); dropAfterRead=pin;
    unsigned previous=failures();
    assert(service()==InputCount); assertCleared(); assert(failures()==previous);
    dropAfterRead=lowPin=-1; startAfterRetry(); assert(service()==Reference);
  }
  now=UINT32_MAX-1000; assert(service()==InputCount);
  unsigned previous=failures();
  lastReadDelay=5001; assert(service()==InputCount); assertCleared(); assert(failures()==previous+1);
  lastReadDelay=0; startAfterRetry();
  lastReadDelay=5000; assert(service()==Reference && latest().inputs[Reference].present);
  lastReadDelay=0;
  railHealthy=false; assert(service()==InputCount); assertCleared();
  railHealthy=true; startAfterRetry(); assert(service()==Reference);

  // The inhibited port must remain a fault for normal recording, including
  // if the trip vanishes while data is being read or the fixture times out.
  assert(!setFixture(true)); // never enter with a live excitation source
  lowPin=board::coreRailsGood; assert(!setFixture(true));
  lowPin=board::portFaultN;
  now=UINT32_MAX-90000;
  assert(setFixture(true)); assertCleared();
  startAfterRetry();
  for (int i=0; i<7; ++i) {
    now+=100; assert(service()==InputCount); assertCleared();
    assert(fixtureActive() && !armNext());
  }
  for (Input i : {Reference, Supply, Oil}) assert(calibrationSamples().inputs[i].present);
  assert(service()==InputCount);
  lowPin=-1;
  assert(service()==InputCount && !fixtureActive()); assertCleared();
  startAfterRetry(); assert(service()==Reference);
  lowPin=board::portFaultN; assert(setFixture(true)); startAfterRetry();
  assert(service()==InputCount && calibrationSamples().inputs[Reference].present);
  now+=60000000;
  assert(!fixtureActive() && !calibrationSamples().inputs[Reference].present);
  assertCleared(); assert(setFixture(true)); startAfterRetry();
  railHealthy=false;
  assert(service()==InputCount && !fixtureActive()); assertCleared();
  railHealthy=true; lowPin=-1; assert(setFixture(false)); startAfterRetry();
  assert(service()==Reference);
}
"""


class AdcDriverTest(unittest.TestCase):
    def test_protected_reads_and_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            registers = ", ".join(hex(binascii.crc_hqx(bytes([v]), 0xffff)) for v in range(256))
            for name, content in {"Wire.h": WIRE, "Arduino.h": ARDUINO,
                                  "main.cpp": MAIN.replace("REGISTER_CRCS", registers)}.items():
                (tmp / name).write_text(content)
            binary = tmp / "adc-driver"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(tmp),
                            "-I", str(SRC), str(SRC / "ads112c04.cpp"), str(tmp / "main.cpp"),
                            "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    unittest.main()
