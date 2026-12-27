"""Run the production TCA9534A driver against a four-register I2C fixture."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from sensor_bus_fixture import ARDUINO, WIRE

SRC = Path(__file__).resolve().parents[1] / "cca_telemetry/src"
FIXTURE = r"""
#include "Arduino.h"
#include "Wire.h"
#include "status_io.h"
#include <array>
#include <cassert>
TwoWire Wire;
std::array<uint8_t, 4> regs{0x60,0xff,0,0xff};
uint8_t index, data;
unsigned count, transactions;
bool nack, available=true;
uint32_t clockMs=0xfffffff0;
uint32_t micros(){return clockMs*1000;}
namespace sensor_bus {bool ready(uint32_t){return available;}}
void TwoWire::beginTransmission(uint8_t a){assert(a==0x38);count=0;++transactions;}
void TwoWire::write(uint8_t v){if(count++==0)index=v;else data=v;}
int TwoWire::endTransmission(bool stop){
  if(nack)return 2;
  assert(index<4);
  if(count==2){assert(stop);assert(index==1||index==3);regs[index]=data;}
  else assert(!stop);
  return 0;
}
size_t TwoWire::requestFrom(uint8_t a,size_t n){assert(a==0x38&&n==1);return 1;}
int TwoWire::read(){return regs[index];}
void tick(uint32_t delta){clockMs+=delta;status_io::service(clockMs);}
int main(){
  assert(!status_io::power(clockMs).valid);
  available=false;tick(0);assert(transactions==0);
  available=true;tick(5);auto s=status_io::power(clockMs);
  assert(s.valid&&s.lineGood&&s.efuseReleased&&regs[3]==0x60&&regs[1]==0xff);
  status_io::setIndicators(true,false,true,false,true,true);tick(5);assert(regs[1]==0x6a);
  status_io::setIndicators(true,false,true,false,true,false);tick(5);assert(regs[1]==0xea);
  regs[0]=0x20;tick(5);s=status_io::power(clockMs);assert(s.valid&&s.lineGood&&!s.efuseReleased);
  regs[0]=0x40;tick(5);s=status_io::power(clockMs);assert(s.valid&&!s.lineGood&&s.efuseReleased);
  assert(!status_io::power(clockMs+21).valid);
  regs[3]=0xff;tick(5);assert(!status_io::power(clockMs).valid);
  tick(49);assert(!status_io::power(clockMs).valid);tick(1);assert(status_io::power(clockMs).valid);
  nack=true;tick(5);assert(!status_io::power(clockMs).valid);
  nack=false;tick(50);assert(status_io::power(clockMs).valid);
}
"""

class StatusIO(unittest.TestCase):
    def test_registers_recovery_and_freshness(self):
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            (d / "Arduino.h").write_text(ARDUINO)
            (d / "Wire.h").write_text(WIRE)
            (d / "fixture.cpp").write_text(FIXTURE)
            exe = d / "fixture"
            subprocess.run(["c++","-std=c++17","-Wall","-Wextra","-Werror","-I",str(d),"-I",str(SRC),
                            str(SRC/"status_io.cpp"),str(d/"fixture.cpp"),"-o",str(exe)],check=True)
            subprocess.run([exe],check=True)
