"""Exercise the production LSM6DSOX driver with a register/FIFO fixture and a controllable clock."""
from pathlib import Path
import subprocess
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "cca_telemetry/src"
from sensor_bus_fixture import ARDUINO, WIRE

MAIN = r'''
#include "imu.h"
#include "board.h"
#include "sensor_bus.h"
#include "recording/recorder.h"
#include "protocol/live.h"
#include "Wire.h"
#include <array>
#include <cassert>
#include <deque>
#include <vector>
#include <cstring>
TwoWire Wire;
using Word = std::array<uint8_t,7>;
std::deque<Word> fifo;
std::vector<recording::Record> saved;
std::vector<uint8_t> tx,rx;
uint8_t registers[256]{};
uint8_t pointer;
uint32_t now;
bool int1=false,badReadback=false,truncated=false,overrun=false;
bool sensor_bus::ready(uint32_t) { return true; }
uint32_t micros() {return now;}
int64_t esp_timer_get_time() {return now;}
void pinMode(int pin,int) {assert(pin==board::imuInt1);}
int digitalRead(int pin) {assert(pin==board::imuInt1);return int1;}
void recording::capture(Record item){saved.push_back(item);}
void TwoWire::beginTransmission(uint8_t address){assert(address==0x6a);tx.clear();}
void TwoWire::write(uint8_t byte){tx.push_back(byte);}
int TwoWire::endTransmission(bool){
  assert(tx.size()==1 || tx.size()==2); pointer=tx[0];
  if(tx.size()==2) {
    if(pointer==0x12 && tx[1]==1){
      std::memset(registers,0,sizeof(registers));registers[0x0f]=0x6c;fifo.clear();
    } else registers[pointer]=tx[1];
  }
  return 0;
}
size_t TwoWire::requestFrom(uint8_t address,size_t size){
  assert(address==0x6a);rx.clear();
  if(pointer==0x3a) {
    assert(size==2);rx={static_cast<uint8_t>(fifo.size()),static_cast<uint8_t>(overrun?0x08:0)};
    overrun=false;
  } else if(pointer==0x78) {
    assert(size==7 && !fifo.empty());
    const auto data=fifo.front();fifo.pop_front();rx.assign(data.begin(),data.end());
    if(truncated){rx.pop_back();truncated=false;}
  } else {assert(size==1);rx.push_back(registers[pointer] ^ (badReadback && pointer==0x10 ? 1 : 0));}
  return rx.size();
}
int TwoWire::read(){assert(!rx.empty());const uint8_t b=rx.front();rx.erase(rx.begin());return b;}
void advance(unsigned count, unsigned dt=1000){while(count--){now+=dt;imu::service();}}
int main(){
  imu::begin();advance(265);assert(registers[0x0a]==0); // Incorrect identity never starts FIFO.
  registers[0x0f]=0x6c;badReadback=true;advance(300);
  assert(registers[0x0a]==0); // A NACK or wrong register contents cannot qualify a stream.
  badReadback=false;advance(300);
  assert(registers[0x10]==0x58 && registers[0x11]==0x54 && registers[0x0a]==0x86);
  assert(registers[0x0d]==8 && registers[0x09]==0x55 && registers[0x19]==0x20);
  int1=true;
  for(int i=0;i<6;++i)fifo.push_back({0x10,static_cast<uint8_t>(i),0,0,0,0,0});
  advance(1);assert(saved.size()==4 && saved.front()[3]==1 && saved.back()[3]==0);
  assert(saved[0][24]==6 && saved[3][24]==3 && saved[3][17]==3);
  advance(1);assert(saved.size()==6 && saved[5][24]==1);
  int1=false;overrun=true;fifo.push_back({8,1,2,3,4,5,6});advance(4);
  assert(saved.size()==6);advance(1);assert(saved.size()==7 && saved.back()[3]==1);
  int1=true;truncated=true;fifo.push_back({8,1,2,3,4,5,6});advance(1);
  assert(saved.size()==7);advance(400);fifo.push_back({0x20,1,2,3,4,0,0});advance(1);
  assert(saved.size()==8 && saved.back()[3]==1 && saved.back()[26]==2 && saved.back()[16]==0x20);
  // The sensor can reset into FIFO bypass while continuing to ACK and report zero words.
  std::memset(registers,0,sizeof(registers));registers[0x0f]=0x6c;
  advance(650);
  assert(registers[0x0a]==0x86 && registers[0x09]==0x55);
  fifo.push_back({8,2,0,3,0,4,0});fifo.push_back({0x10,1,0,2,0,3,0});
  advance(1);assert(saved.size()==10 && saved[8][26]==3 && saved[8][3]==1);
  // A live gyro cannot conceal an accelerometer that stopped batching. Start
  // the observation near micros() rollover, after a long gap in host servicing.
  now=0xfffe0000u;
  for(int i=0;i<8;++i)fifo.push_back({8,2,0,0,0,0,0});
  advance(1);fifo.push_back({0x10,1,0,0,0,0,0});advance(2);
  assert(saved.back()[26]==3);
  for(int i=0;i<270;++i){
    if(i%5==0 && registers[0x0a]==0x86)fifo.push_back({8,2,0,0,0,0,0});
    advance(1);
  }
  uint8_t reading[12];
  for(uint16_t id=REV1_CH_ACCEL_X;id<=REV1_CH_GYRO_Z;++id){
    wired::sample(id,now,reading);assert(reading[2]==REV1_UNAVAILABLE);
  }
  advance(390);
  fifo.push_back({0x10,1,0,0,0,0,0});fifo.push_back({8,2,0,0,0,0,0});
  advance(1);assert(saved.back()[26]==4 && saved[saved.size()-2][3]==1);
}
'''


class ImuTest(unittest.TestCase):
    def test_production_driver(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "driver").mkdir()
            sources = {"Arduino.h": ARDUINO, "Wire.h": WIRE, "driver/twai.h": "struct twai_message_t {};\n",
                       "esp_timer.h": "#include <cstdint>\nint64_t esp_timer_get_time();\n", "main.cpp": MAIN}
            for name, contents in sources.items():
                (folder / name).write_text(contents)
            binary = folder / "test"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(folder),
                            "-I", str(SRC), str(SRC / "imu.cpp"), str(SRC / "protocol/live.cpp"), str(folder / "main.cpp"),
                            "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    unittest.main()
