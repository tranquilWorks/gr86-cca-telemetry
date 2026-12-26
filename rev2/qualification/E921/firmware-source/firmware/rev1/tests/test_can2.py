"""Exercise the compiled MCP2518FD driver at its SPI byte boundary."""
import pathlib
import subprocess
import tempfile
import unittest

SRC = pathlib.Path(__file__).resolve().parents[1] / 'cca_telemetry/src'
ARDUINO = """
#pragma once
#include <cstdint>
#define INPUT 0
#define OUTPUT 1
#define HIGH 1
#define LOW 0
class Print { public: template<typename... Args> void printf(const char*,Args...) {} };
void delayMicroseconds(unsigned);
uint32_t millis();
int digitalRead(int);
void digitalWrite(int,int);
void pinMode(int,int);
"""
SPI = """
#pragma once
#include <cstdint>
#define FSPI 1
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings {uint32_t hz;int order,mode; SPISettings(uint32_t f,int o,int m):hz(f),order(o),mode(m){}};
struct SPIClass {
 explicit SPIClass(int);
 bool begin(int,int,int,int);
 void beginTransaction(SPISettings);
 uint8_t transfer(uint8_t);
 void endTransaction();
};
"""
GPIO = """
#pragma once
using gpio_num_t=int;
using gpio_drive_cap_t=int;
constexpr int ESP_OK=0,GPIO_DRIVE_CAP_DEFAULT=2,GPIO_DRIVE_CAP_1=1;
int gpio_set_drive_capability(int,int);
int gpio_get_drive_capability(int,int*);
int gpio_set_level(int,int);
"""
FIXTURE = """
#include "driver/gpio.h"
#include "Arduino.h"
#include "SPI.h"
#include "board.h"
#include "can2.h"
#include "status_io.h"
#include "gjp_flex.h"
#include "protocol/live.h"
#include "recording/can2_record.h"
#include "recording/recorder.h"
#include <deque>
#include <array>
#include <cassert>
#include <vector>
#include <utility>
uint32_t now=0xfffffe00u;
bool high=false, initiating=false, absent=false, spiOK=false, osc=true, modesOK=true, rail=true, port=true, badPin=false;
bool upstream=true, feedbackValid=true, sensorFault=false;
status_io::PowerStatus status_io::power(uint32_t){return {feedbackValid,upstream,port};}
std::array<uint8_t,4096> reg{};
std::vector<uint8_t> bytes;
std::vector<std::pair<unsigned,uint8_t>> writes;
std::deque<std::array<uint8_t,76>> objects;
std::vector<recording::Record> captured;
bool rxOverflow=false, badOffset=false;
void recording::captureCan2Group(Record* r,unsigned count){captured.insert(captured.end(),r,r+count);}
int64_t esp_timer_get_time(){return int64_t(now)*1000;}
uint32_t millis(){return now;}
int driveMask=0,guard=0,driveFault=1;
int gpio_set_drive_capability(int pin,int level){
 assert(high && !initiating && (pin==11 || pin==12) && level==1);
 if(driveFault==1)return -1;
 driveMask|=1<<(pin-11);
 return ESP_OK;
}
int gpio_get_drive_capability(int pin,int *level){
 assert(driveMask&(1<<(pin-11)));
 *level=(driveFault==2 ? 2 : 1);
 return ESP_OK;
}
void delayMicroseconds(unsigned n){
 assert(n>=1 && initiating);
 if(high){assert(guard==2);guard=3;}
 else if(bytes.empty()){assert(guard==0);guard=1;}
 else {assert(guard==1);guard=2;}
}
uint32_t counterOffset=0;
uint32_t tbc(){return static_cast<uint32_t>(esp_timer_get_time())+counterOffset;}
int digitalRead(int pin) {if(pin==board::can2Int)return objects.empty()?HIGH:LOW;assert(pin==board::coreRailsGood||pin==board::portFaultN);return pin==board::coreRailsGood?rail:!sensorFault;}
void digitalWrite(int pin,int val){assert(pin==board::can2Cs); if(!val){assert(high && initiating && driveMask==3);guard=0;bytes.clear();} else if(initiating){assert(guard==2);} high=val;}
int gpio_set_level(int pin,int level){assert(pin==board::can2Cs && level==HIGH && !initiating);high=true;return ESP_OK;}
void pinMode(int pin,int type){assert((pin==board::can2Cs && type==OUTPUT && high)||(pin==board::can2Int && type==INPUT));}
SPIClass::SPIClass(int portNumber){assert(portNumber==FSPI);}
bool SPIClass::begin(int sck,int miso,int mosi,int ss){assert(sck==12&&miso==13&&mosi==11&&ss==40);return spiOK;}
void SPIClass::beginTransaction(SPISettings s){assert(spiOK&&high&&!initiating&&s.hz==4000000&&s.order==MSBFIRST&&s.mode==SPI_MODE0);initiating=true;}
uint8_t SPIClass::transfer(uint8_t b) {
 assert(initiating&&!high && guard==1);bytes.push_back(b);
 if(bytes.size()<3)return 0;
 unsigned base=((bytes[0]&15)<<8)|bytes[1];unsigned addr=base+bytes.size()-3;unsigned op=bytes[0]>>4;
 assert(op==2 || op==3);
 if(absent)return 0xff;
 if(op==2){
   // No normal mode, TXREQ, transmit queue, message-RAM write or bus bridging.
   assert(addr==0xe05 || addr==0xe07 || addr==0xe04 || (addr==3 && (b==4 || b==3))
     || addr==0 || addr==2 || (addr>=4&&addr<=15) || (addr>=0x14&&addr<=0x17)
     || addr==0x5c || addr==0x5f || addr==0x1e || (addr>=0x1d0&&addr<=0x1f7)
     || (addr==0x5d && b==1) || (addr==0x60 && b==0));
   writes.emplace_back(addr,b);
   if(addr==2) reg[2]=(reg[2]&0xe0)|(b&0x1f); else reg.at(addr)=b;
   if(addr==3 && modesOK)reg[2]=b<<5;
   if(addr==0x5d) {assert(!objects.empty());objects.pop_front();}
   if(addr==0x60) rxOverflow=false;
   return 0;
 }
 if(addr>=0x10 && addr<0x14)return static_cast<uint8_t>(tbc()>>(8*(addr-0x10)));
 if(addr==0xe01)return osc?4:0;
 if(addr==0xe06){
   // Disabled GPIO1 has a board pulldown. GPIO0 has a standby pullup.
   uint8_t levels=(reg[0xe05]&~reg[0xe04])|(reg[0xe04]&1);
   return badPin?(levels^2):levels;
 }
 if(addr==0x60)return (rxOverflow?8:0)|(objects.empty()?0:1);
 if(addr==0x64)return badOffset?3:0;
 if(base==0x400){assert(!objects.empty());return objects.front().at(addr-base);}
 return reg.at(addr);
}
void SPIClass::endTransaction(){assert(initiating&&high&&bytes.size()>=3 && guard==3);initiating=false;}
void checkFlex(uint16_t channel, uint8_t state, int32_t expected=0) {
 uint8_t sample[12];
 wired::sample(channel,esp_timer_get_time(),sample);
 assert(sample[2]==state);
 if (state==REV1_VALID) assert(rev1_get_i32(sample+4)==expected);
}
void tick(uint32_t n){now+=n;can2::service(now);}
int main(){
 using can2::requestDisplay;
 can2::begin();tick(0);assert(!can2::displayPowerFault()&&!requestDisplay(true)&&writes.empty());
 spiOK=true;tick(1000);assert(writes.empty() && high && !initiating);
 driveFault=2;tick(1000);assert(writes.empty() && high && !initiating);
 driveFault=0;absent=true;tick(1000);assert(!requestDisplay(true)&&writes.empty());
 absent=false;reg[0xe05]=2;reg[0xe04]=3;reg[0xe07]=3;tick(1000);
 assert(writes.size()==4&&writes[0].first==0xe05&&writes[0].second==1&&writes[1].first==0xe07&&writes[2].first==0xe04);
 if constexpr (board::autoDisplay) {
  tick(2);tick(499);assert(reg[0xe05]==1);
  tick(1);assert(reg[0xe05]==3);
  port=false;tick(1);port=true;tick(1);assert(!can2::displayPowerFault());
  for (int i=0;i<3;++i) {
   upstream=false;tick(1);upstream=true;tick(1);tick(500);
   assert(reg[0xe05]==(i<2?3:1));
   if(i<2){ port=false;tick(1);port=true;tick(1); }
  }
  assert(can2::displayPowerFault());tick(5000);assert(reg[0xe05]==1);
  assert(requestDisplay(false));tick(1000);assert(reg[0xe05]==1);
  return 0;
 }
 if constexpr (board::wiredDisplay) {
 assert(!requestDisplay(true));tick(2);assert(requestDisplay(true)&&reg[0xe05]==3);
 rail=false;tick(1);assert(reg[0xe05]==1&&!requestDisplay(true));rail=true;tick(100);assert(reg[0xe05]==1 && can2::displayPowerFault());
 assert(reg[0xe04]==2 && requestDisplay(true) && reg[0xe04]==0);
 port=false;tick(1);assert(reg[0xe05]==3 && requestDisplay(true));
 tick(73);port=true;tick(1);
 assert(!can2::displayPowerFault() && reg[0xe05]==3);
 port=false;tick(1);
 assert(reg[0xe05]==1 && reg[0xe04]==2 && can2::displayPowerFault() && !requestDisplay(true));port=true;
 // Oil fault is independent. A witnessed line interruption recovers after 500 ms.
 assert(requestDisplay(true));port=false;tick(1);port=true;tick(2);
 sensorFault=true;tick(2);assert(reg[0xe05]==3);sensorFault=false;
 upstream=false;tick(1);assert(reg[0xe05]==1);upstream=true;tick(1);tick(499);
 assert(reg[0xe05]==1);tick(1);assert(reg[0xe05]==3);
 port=false;tick(1);port=true;tick(1);assert(!can2::displayPowerFault());
 // A second upstream dip restarts the qualification timer. Manual OFF cancels recovery.
 upstream=false;tick(1);upstream=true;tick(1);tick(420);
 upstream=false;tick(1);upstream=true;tick(1);tick(240);
 assert(reg[0xe05]==1 && requestDisplay(false));tick(600);assert(reg[0xe05]==1);
 assert(requestDisplay(true));port=false;tick(1);port=true;tick(1);
 feedbackValid=false;tick(1);assert(reg[0xe05]==1);feedbackValid=true;tick(600);
 assert(reg[0xe05]==1 && can2::displayPowerFault());
 // Persistent low, a missing FLT assertion, and repeated ON cannot leave power enabled.
 now=0xfffffff0u;assert(requestDisplay(true));port=false;tick(149);
 assert(requestDisplay(true) && reg[0xe05]==3);tick(1);
 assert(reg[0xe05]==1 && reg[0xe04]==2 && can2::displayPowerFault());
 port=true;assert(requestDisplay(true));tick(150);assert(reg[0xe05]==1 && can2::displayPowerFault());
 assert(requestDisplay(true));port=false;tick(2);assert(requestDisplay(false));
 assert(reg[0xe05]==1 && reg[0xe04]==2);port=true;
 // A CAN mode change can touch IOCON but cannot restart the display timer.
 assert(requestDisplay(true));port=false;tick(145);assert(can2::requestListen(true));tick(3);
 assert(reg[0xe05]==2);tick(2);assert(reg[0xe05]==0 && reg[0xe04]==2);
 assert(can2::requestListen(false));tick(3);port=true;
 assert(requestDisplay(false));badPin=true;assert(!requestDisplay(true)&&reg[0xe05]==1 && can2::displayPowerFault());badPin=false;
 modesOK=false;reg[2]=0;tick(1000);tick(99);assert(!requestDisplay(true));tick(2);assert(!requestDisplay(true));
 modesOK=true;tick(1000);tick(2);assert(requestDisplay(true));
 reg[0xe04]=3;tick(50);assert(reg[0xe05]==1&&!requestDisplay(true));
 osc=false;tick(1000);assert(!requestDisplay(true));osc=true;tick(1000);tick(2);
 assert(requestDisplay(true));absent=true;tick(50);assert(!requestDisplay(false));absent=false;tick(1000);tick(2);
 assert(reg[0xe05]==1 && requestDisplay(false));
 } else {
   tick(2);
   assert(!requestDisplay(true) && requestDisplay(false));
   feedbackValid=false; upstream=false; port=false;
   tick(150);
   assert(!can2::displayPowerFault() && reg[0xe05]==1 && reg[0xe04]==2);
 }
 assert(can2::requestListen(true));
 assert(reg[0xe05]==1 && reg[0x5c]==0x29 && reg[0x5f]==0xeb && reg[0x1d0]==0x81);
 assert(!requestDisplay(true));tick(2);assert(reg[0xe05]==0 && requestDisplay(true)==board::wiredDisplay);
 port=false;tick(2);port=true;tick(64);assert(!can2::displayPowerFault());
 std::array<uint8_t,76> object{};
 const unsigned id=0x1abcde1;
 rev1_put_u32(object.data(),(id>>18)|((id&0x3ffff)<<11));
 rev1_put_u32(object.data()+4,0x1dcu); // IDE, BRS, FDF, ESI, DLC12 => 24.
 rev1_put_u32(object.data()+8,0xfffef123);
 for(unsigned i=0;i<24;++i)object[12+i]=i+0x50;
 objects.push_back(object);objects.push_back(object);objects.push_back(object);objects.push_back(object);
 tick(1);assert(objects.size()==1 && captured.size()==9 && captured[0][3]==61 && captured[3][3]==29);
 assert(rev1_get_u32(captured[0].data()+16)==id && rev1_get_u32(captured[0].data()+20)==0xfffef123);
 assert(captured[0][27]==2 && captured[2][16]==0x5c);
 rxOverflow=true;tick(1);assert(objects.empty() && captured.size()==12 && captured[9][3]==61 && !rxOverflow);
 std::array<uint8_t,76> gjp{};
 rev1_put_u32(gjp.data(),1802);rev1_put_u32(gjp.data()+4,8);
 gjp[12]=85;gjp[13]=18;
 objects.push_back(gjp);tick(1);checkFlex(10,REV1_UNAVAILABLE);
 assert(can2::requestListen(true,can2::ListenProfile::gjpGen2v334));
 checkFlex(29,REV1_UNAVAILABLE);
 // Preserve source age across a real 32-bit peripheral timestamp wrap.
 counterOffset=0xffffff00u-static_cast<uint32_t>(esp_timer_get_time());
 auto enqueueGjp=[&](uint32_t ageUs=0){rev1_put_u32(gjp.data()+8,tbc()+1000-ageUs);objects.push_back(gjp);tick(1);};
 // Wrong format and length leave the decoder waiting for its first observed kit frame.
 for(unsigned control : {7u,9u,0x18u,0x28u,0x88u}) {
  auto wrong=gjp;rev1_put_u32(wrong.data()+4,control);objects.push_back(wrong);tick(1);
 }
 checkFlex(10,REV1_UNAVAILABLE);tick(1100);checkFlex(29,REV1_VALID,1);
 bool wasGood=false;
 for(unsigned flags=0; flags<256; ++flags) {
  gjp[19]=flags;
  enqueueGjp();
  bool common=flags & 0xca;
  checkFlex(10,common?REV1_SENSOR_FAULT:REV1_VALID,8500);
  checkFlex(28,(common||(flags&4))?REV1_SENSOR_FAULT:REV1_VALID,-2200);
  checkFlex(29,REV1_VALID,((flags&0xce)?4:0)|((flags&8)?1:0));
  const auto phone=gjp::pollPhone(esp_timer_get_time(),true,0);
  assert(phone.publish==!(flags&0xce) && phone.clearSlot==(flags==0 || (wasGood && !phone.publish)));
  if (phone.publish) assert(phone.payload[0]==85 && phone.payload[1]==18);
  wasGood=phone.publish;
  assert(!gjp::pollPhone(esp_timer_get_time(),true,0).publish);
 }
 gjp[19]=0;gjp[12]=101;gjp[13]=255;enqueueGjp();
 checkFlex(10,REV1_SENSOR_FAULT);checkFlex(28,REV1_VALID,21500);checkFlex(29,REV1_VALID,2);
 gjp[12]=100;gjp[13]=0;enqueueGjp();checkFlex(10,REV1_VALID,10000);
 checkFlex(28,REV1_VALID,-4000);tick(1000);checkFlex(10,REV1_VALID,10000);
 tick(1);checkFlex(10,REV1_STALE);checkFlex(29,REV1_VALID,1);
 assert(!gjp::pollPhone(esp_timer_get_time(),true,0).publish);
 enqueueGjp(1000001);checkFlex(29,REV1_VALID,1);
 enqueueGjp(500000);checkFlex(29,REV1_VALID,0);
 uint8_t aged[12];wired::sample(10,esp_timer_get_time(),aged);assert(rev1_get_u32(aged+8)==500000);
 const uint64_t opened=esp_timer_get_time();
 // At connection, a delayed FIFO sample predating the callback cannot enter BLE.
 assert(!gjp::pollPhone(opened,true,opened).publish);
 enqueueGjp();assert(gjp::pollPhone(esp_timer_get_time(),true,opened).publish);
 auto disconnected=gjp::pollPhone(esp_timer_get_time(),false,opened);
 assert(disconnected.clearSlot && !disconnected.publish);
 tick(1);assert(!gjp::pollPhone(esp_timer_get_time(),true,esp_timer_get_time()).publish);
 enqueueGjp();assert(gjp::pollPhone(esp_timer_get_time(),true,opened).publish);
 assert(can2::requestListen(true));auto deselect=gjp::pollPhone(esp_timer_get_time(),true,opened);
 assert(deselect.clearSlot && !deselect.publish);checkFlex(10,REV1_UNAVAILABLE);checkFlex(29,REV1_UNAVAILABLE);
 // A queued frame from raw mode must not become a new-profile reading.
 objects.push_back(gjp);assert(can2::requestListen(true,can2::ListenProfile::gjpGen2v334));
 tick(1);checkFlex(10,REV1_UNAVAILABLE);enqueueGjp();checkFlex(10,REV1_VALID,10000);
 assert(can2::requestListen(false) && reg[0xe05]==(board::wiredDisplay ? 3 : 1));assert(requestDisplay(false) && reg[0xe05]==1);
 checkFlex(29,REV1_UNAVAILABLE);tick(2);assert(can2::requestListen(true,can2::ListenProfile::gjpGen2v334));tick(2);
 objects.push_back(object);badOffset=true;tick(1);assert(reg[0xe05]==1 && !requestDisplay(true));badOffset=false;objects.clear();
 tick(1000);tick(2);assert(requestDisplay(false));

}
"""

class ControllerTest(unittest.TestCase):
    def test_register_trace_and_fault_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/'Arduino.h').write_text(ARDUINO)
            (root/'SPI.h').write_text(SPI)
            (root/'driver').mkdir()
            (root/'driver/gpio.h').write_text(GPIO)
            (root/'driver/twai.h').write_text('struct twai_message_t {};\n')
            (root/'esp_timer.h').write_text('#include <cstdint>\nint64_t esp_timer_get_time();\n')
            (root/'fixture.cpp').write_text(FIXTURE)
            exe=root/'test'
            for flags in ([], ['-DGR86_FULL_DISPLAY'], ['-DGR86_LEGACY_BASE']):
                subprocess.run(['c++',*flags,'-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                            '-I',str(root),'-I',str(SRC),str(SRC/'can2.cpp'),str(SRC/'gjp_flex.cpp'),str(SRC/'protocol/live.cpp'),str(root/'fixture.cpp'),'-o',str(exe)],check=True)
                subprocess.run([exe],check=True)

if __name__=='__main__':
    unittest.main()
