// Compile the sketch's actual acquisition interlock and calibration handlers.
// Simulate time, ADC conversion results, UART, eFuse and Preferences storage.
#include "oil_model.cpp"
#include "analog_scan.h"
#include <cassert>
#include <cstdio>
#include <string>
using std::isfinite;
ScopedNvsWrite::ScopedNvsWrite() {}
ScopedNvsWrite::~ScopedNvsWrite() {}
static uint32_t now;
uint32_t micros(){return now;}
uint64_t esp_timer_get_time(){return now;}
namespace analog {
Scan scan;
const Scan& latest(){return scan;}
void discardSignalInputs(){scan.discardSignalInputs();}
Input service(){return InputCount;}
}
namespace wired {
uint64_t id;
uint64_t bootIdentity(){return id;}
void invalidateAnalog(){}
void update(int,float,uint64_t,int,int){}
}
namespace recording {
int adcRecord(analog::Input,analog::Sample,bool,uint64_t){return 0;}
void capture(int){}
}
enum {REV1_VALID,REV1_SENSOR_FAULT,REV1_CH_OIL_SENSOR_V,REV1_CH_SENSOR_EXC_V,
      REV1_CH_AUX1_V,REV1_QUALITY_ESTIMATED};
struct Log {
  std::string text;
  template<class... T> void printf(const char* fmt,T... args){
    char out[1024];int n=snprintf(out,sizeof out,fmt,args...);
    assert(n>=0 && n<int(sizeof out));text+=out;
  }
  void println(const char* s){text+=s;text+='\n';}
} g_log;
oil::Calibration g_oilCalibration;
oil::Reading g_oilReading;
void sampleOil(){assert(false);} // Pressure endpoint commands excluded from station.
void invalidatePreviousOilCalibration(){g_oilReading={};}
#include "handlers.inc"
extern "C" void reset(bool erase){
  ++wired::id;
  if(erase)Preferences::bytes.clear();
  g_oilCalibration={};analog::scan.clear();now=0;
  loadOilCalibration();
}
extern "C" const char* command(const char* text,double signal,double ref,unsigned age,double supply){
  using namespace analog;
  now+=20000;
  scan.inputs[Oil]={now-2000,int16_t(std::round(32768*signal/ref)),true};
  scan.inputs[Reference]={now-age,int16_t(std::round(ref*4000)),true};
  scan.inputs[Supply]={now-500,int16_t(std::round(supply*4000)),true};
  g_log.text.clear();
  assert(oilCalibrationCommand(text));
  return g_log.text.c_str();
}
