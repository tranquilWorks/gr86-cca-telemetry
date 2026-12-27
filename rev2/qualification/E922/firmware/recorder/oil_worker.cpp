// Production ADS112C04 I2C scan, oil filters, timing, fault recovery and
// publication. Replace GPIO, I2C electrical response, clock, UART/GR1 consumers.
#include "Arduino.h"
#include "Wire.h"
#include "ads112c04.h"
#include "sensor_bus.h"
#include "board.h"
#include "runtime_timing.h"
#include "oil_fault_recovery.h"
#include "recording/session_record.h"
#include <cassert>
#include <vector>
#include <cstdlib>
#include <algorithm>
#include <cmath>
static uint64_t us,enableUs,readyUs,firstActiveUs;
static uint32_t conversion,lateWire,token,stateStep,staged;
static int injection;
static unsigned scalar,payloads,raw,validFrames;
static uint64_t startUs,serviceStart,lastEmptyUs,firstCaptureUs,firstValidUs,lastCaptureUs;
static uint64_t primaryStart,previousInput;
static bool published;
static uint64_t armFault,withdrawn;
static uint64_t againUs,firstBadUs,postFaultUs,samplingFaultUs;
static bool bounced(uint64_t t) {
  return (injection==7||injection==8) && t>=enableUs+250000 && t<enableUs+300000;
}
static bool noCore(uint64_t t) {
  // A port retained at a valid level cannot authorize a reading while
  // the regulator withdraws its power-good indication. FLT stays high.
  const auto start=enableUs+(injection<15?120000:250000);
  return (injection>=13 && injection<=16) && t>=start &&
         t<start+(injection%2?100000:250000);
}
static uint64_t esp_timer_get_time() {return us;}
uint32_t micros() {return static_cast<uint32_t>(us);}
uint32_t millis() {return static_cast<uint32_t>(us/1000u);}
void pinMode(int,int) {}
bool sensor_bus::ready(uint32_t) {return true;}
int digitalRead(int pin){
  if(pin==board::adcReady) return us<readyUs;
  if(pin==board::coreRailsGood)return !noCore(us)&&(!armFault || injection!=11 || us>armFault);
  assert(pin==board::portFaultN);
  return (us>=enableUs && !(injection==7 && bounced(us))) || injection==3 || injection==6 || injection==9;
}
static inline void transfer(unsigned n) {
  us+=((9*n*5+1)/2)+lateWire;
}
TwoWire Wire;
static uint8_t reg0,reg1,reg2,key;
static std::vector<uint8_t> tx,rx;
static size_t indexIn;
void TwoWire::beginTransmission(uint8_t addr){assert(addr==0x40);tx.clear();}
void TwoWire::write(uint8_t v){tx.push_back(v);}
int TwoWire::endTransmission(bool stop) {
  transfer(1+tx.size());
  key=tx.at(0);
  switch(key) {
    case 0x06: reg2=0; if(!firstActiveUs)firstActiveUs=us;break;
    case 0x40: reg0=tx.at(1);break;
    case 0x44: reg1=tx.at(1);break;
    case 0x48: reg2=tx.at(1);break;
    case 0x08:
      assert(stop && reg2==0x20);
      if ((injection==10||injection==11) && raw==1 && !armFault) {
        armFault=us;
        if(injection==10) return 1; // NACK at the first next START
      }
      readyUs=us+conversion;
      startUs=us;
      break;
    default: assert(!stop);
  }
  return 0;
}
size_t TwoWire::requestFrom(uint8_t addr,size_t n) {
  assert(addr==0x40);
  transfer(n+1);
  rx.clear();indexIn=0;
  if(key==0x10){
    assert(us>=readyUs);
    const bool off=(injection==6&&startUs<enableUs)||injection==9;
    const unsigned code=reg0==analog::reg0(analog::Reference)?(off?0:(oil::kVersion==7?11905:16096)):
       reg0==analog::reg0(analog::Supply)?20000:
       reg0==analog::reg0(analog::Oil)&&((startUs<enableUs&&injection!=6)||injection==4||
       (injection==8&&bounced(startUs)))?0:16384;
    rx={uint8_t(code>>8),uint8_t(code)};
  } else {
    assert(key==0x28||key==0x20||key==0x24);
    rx={uint8_t(key==0x28?0xa0:key==0x20?reg0:reg1)};
  }
  uint16_t crc=0xffff;
  for(uint8_t b:rx){
    crc^=uint16_t(b)<<8;
    for(int bit=0;bit<8;bit++) crc=crc&0x8000?(crc<<1)^0x1021:crc<<1;
  }
  if(injection==1 && key==0x10 && !staged++){crc^=1;}
  rx.push_back(crc>>8);rx.push_back(crc&255);
  assert(n==rx.size());
  return n;
}
int TwoWire::read(){return indexIn<rx.size()?rx[indexIn++]:-1;}
namespace recording {
void capture(Record r) {
  ++raw;
  if(r[0]!='G'||r[2]!='1')abort();
}
void captureOil(Record r, const oil::Calibration&,uint32_t, const OilInputs* in,float){
  assert(r[1]=='O' && !published);
  assert(us!=lastCaptureUs);
  lastCaptureUs=us;
  if(!r[3]){
    if(firstBadUs && !againUs) againUs=us;
    auto age=rev1_get_u32(r.data()+20);
    assert(age<20000 && rev1_get_u16(r.data()+16)==750 && in->signal.present && in->reference.present);
    assert(us>=enableUs);
    if(!firstCaptureUs)firstCaptureUs=us;
    if(previousInput==in->signal.startUs)++token;
    ++validFrames;
    previousInput=in->signal.startUs;
  } else {
    if(firstCaptureUs && !firstBadUs) firstBadUs=us;
    lastEmptyUs=us;assert(rev1_get_u16(r.data()+16)==65535);
  }
  published=true;
}
}
namespace wired {
void update(unsigned channel,float v,uint64_t when,unsigned valid,unsigned=0) {
  if(channel!=REV1_CH_OIL_PRESSURE)return;
  ++scalar;assert(published);
  if(valid==REV1_VALID) {
    assert(std::isfinite(v)&&us-when<20000);
    assert(firstCaptureUs!=0);
  }
}
void invalidateAnalog() {if(armFault && !withdrawn)withdrawn=us;}
}
static void publishVirtualCan(uint32_t id,const uint8_t* data,uint8_t length,uint32_t) {
  assert(id==0x710 && length==8 && published);
  if(data[2]==0) assert(uint16_t(data[0]*256+data[1])==750);
  else assert(data[0]==255 && data[1]==255);
  ++payloads;
}
namespace diagnostics {
static void saturatingAdd(uint64_t &a,uint32_t b){a+=b;}
}
static float clampFloat(float x,float a,float b){return std::max(a,std::min(x,b));}
using std::isfinite;
#include "actual.inc"
int main(int argc,char**argv) {
  assert(argc==10);
  us=strtoull(argv[1],nullptr,10);
  const auto zero=us;
  enableUs=us+atoi(argv[2]);
  serviceStart=us+atoi(argv[3]);
  const unsigned interval=atoi(argv[4]);
  lateWire=atoi(argv[5]);
  conversion=atoi(argv[6]);
  g_oilPublishPeriodMs=atoi(argv[7]);
  injection=atoi(argv[8]);
  const int phase=atoi(argv[9]);
  assert(phase>=0&&phase<12&&interval>0&&serviceStart>=zero+50000);
#if OIL_WITNESS
  static_assert(oil::kVersion==7 && oil::kNominalGain==10.f/16.8f);
  // Excitation raw codes at 4.905 and 5.095 V rounded to 250 uV.
  g_oilCalibration.signal={{.5f*oil::kNominalGain,4.5f*oil::kNominalGain},{.5f,4.5f},.0025f,3};
  g_oilCalibration.excitation={{11679*.00025f,12131*.00025f},{4.905f,5.095f},.0025f,3};
#else
  g_oilCalibration.signal={{.4024f,3.6216f},{.5f,4.5f},.005f,3};
  g_oilCalibration.excitation={{3.86304f,4.18496f},{4.8f,5.2f},.005f,3};
#endif
  assert(oil::ready(g_oilCalibration));
  g_oilCalibration.crc=0xABCD1234u;
  if(injection==5)g_oilCalibration={};
  us=serviceStart-50000;
  analog::begin();
  us=serviceStart;
  while(us-zero<6500000 && (!firstCaptureUs || us<firstCaptureUs+550000)) {
    auto prior=us;
    published=false;
    serviceOil(millis());
    assert(payloads==scalar);
    if(noCore(prior))assert(g_oilFlags&&!g_oilHaveValidSample);
#if OIL_WITNESS
    // The diagnostic must remain the first dispatch across later losses
    // and recoveries. Do not reconstruct an epoch from 32-bit START alone.
    assert(firstPressure.doneUs==firstCaptureUs);
    if(firstCaptureUs){
      assert(firstPressure.doneUs>=firstPressure.calcUs);
      assert(firstPressure.sigUs<=firstPressure.calcUs && firstPressure.sigUs>=enableUs);
      assert(firstPressure.refUs<=firstPressure.calcUs);
      assert(firstPressure.calcUs-firstPressure.refUs<=25000);
      assert(firstPressure.calcUs-firstPressure.sigUs<=10000);
      assert(firstPressure.rateMs==g_oilPublishPeriodMs && firstPressure.tenths==750);
      assert(firstPressure.crc==0xABCD1234u);
    } else assert(!firstPressure.calcUs&&!firstPressure.crc&&!firstPressure.rateMs);
#endif
    if(firstValidUs && !samplingFaultUs && (!g_oilHaveValidSample || g_oilFlags)){
      samplingFaultUs=us;
    }
    if(!g_oilFlags && g_oilHaveValidSample){
      if(samplingFaultUs && !postFaultUs)postFaultUs=us;
      assert(us>=enableUs&&std::isfinite(g_oilPsi));
      if(!firstValidUs){
        firstValidUs=us;
        primaryStart=oilInputs.calculated;
      }
    }
    if(injection==12 && !staged && us>=enableUs+105000){us+=12000;staged=1;}
    if(injection==2 && !staged && us>=enableUs+105000){us+=6000;staged=1;}
    if(++stateStep%12==unsigned(phase))us+=1000;
    us+=interval;
    assert(us>prior);
  }
  if ((injection==10||injection==11) && armFault)assert(withdrawn==armFault);
  auto rel=[&](uint64_t ts){return uint32_t(ts?ts-zero:0);};
  printf("%u %u %u %u %u %u %llu %u %u %u %u %u %u %u\n",rel(firstActiveUs),rel(firstValidUs),rel(primaryStart),rel(firstCaptureUs),rel(lastEmptyUs),token,
    (unsigned long long)g_oilServiceGap.violations(),validFrames,payloads,analog::failures(),rel(samplingFaultUs),rel(firstBadUs),rel(postFaultUs),rel(againUs));
}
