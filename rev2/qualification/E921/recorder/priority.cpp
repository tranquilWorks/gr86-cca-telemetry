// Execute the sketch's radio queue consumer, PID filters, monitor, slot cache,
// token bucket, transmitter and heartbeat. Simulation supplies telemetry,
// elapsed clocks, connection edges and the radio's actual return channel.
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#include <vector>
#include "config.h"
#include "src/monitor.h"
#include "src/gjp_flex.h"
#include "src/recording/can2_record.h"
#include "src/io_budget.h"
#include "src/runtime_timing.h"

namespace {
unsigned t, clockOrigin, episode;
bool connected, stopAfterFirst, injected, asyncFailure;
unsigned pauseMs, calls;
std::string mode;
uint32_t millis(){return clockOrigin+t;}
uint64_t esp_timer_get_time(){return (uint64_t(clockOrigin)+t)*1000;}
struct NimBLEServer {
  unsigned getConnectedCount(){return connected;}
  std::vector<int> getPeerDevices(){return connected?std::vector<int>{1}:std::vector<int>{};}
  void disconnect(int){connected=false;}
};
struct NimBLEAdvertising {};
struct NimBLEService {};
struct NimBLECharacteristic {
  uint8_t data[20]{};
  size_t length{};
  void setValue(const uint8_t* bytes, size_t n){
    assert(n<=sizeof data);
    length=n;std::memcpy(data,bytes,n);
  }
  bool notify();
  bool indicate(const uint8_t* packet,size_t n);
};
using QueueHandle_t=void*;
constexpr int pdTRUE=1, BLE_HS_EDONE=14;
struct Log {
  void println(const char*){}
  template<typename... Args> void printf(const char*,Args...){}
};
int xQueueReceive(QueueHandle_t,void*,int);
}
namespace cca {
struct {unsigned count=42;} g_retainedBootRecord;
uint32_t g_canCacheCoalesced=0;
Log g_log;
#include "priority.inc"
}

// The storage layer's own tests use actual write and fsync operations. Here
// the same eight-loss scenario supplies a timestamped stream to the sketch.
namespace recording {
void storageStatus(uint8_t (&h)[32],unsigned boot){
  std::memset(h,0,32);
  h[0]=1;
  h[1]=t<2010?2:t<2420?3:t<2540?1:t<3540?4:2;
  if(mode=="chatter" && t>=10000 && t<30000)h[1]=1+2*((t/50)&1);
  h[2]=(h[1]==1 || h[1]==3)?255:REV1_SD_READY;
  const auto loss=t<2010?0:t<2090?(t-2010)/10:8;
  rev1_put_u32(h+4,t<2010?t%1000:t<3540?UINT32_MAX:(t-3540)%1000);
  rev1_put_u32(h+8,loss);
  rev1_put_u32(h+16,20000);
  rev1_put_u32(h+20,t%30000);
  rev1_put_u32(h+24,boot);
  rev1_put_u32(h+28,t%100);
}
}
#include "publish.inc"

namespace {
using namespace cca;
std::deque<BleEvent> events;
int xQueueReceive(QueueHandle_t q,void* dest,int ticks){
  assert(q==&events && !ticks);
  if(events.empty())return 0;
  *static_cast<BleEvent*>(dest)=events.front();
  events.pop_front();return pdTRUE;
}
void event(BleEventType type,uint16_t value=0,int code=0){
  events.push_back({type,value,code,0,{},esp_timer_get_time()});
}
void filter(uint32_t id,uint16_t interval=0){
  BleEvent ev{BleEventType::Filter,0,0,1,{}};
  if(id){
    ev.length=7;ev.data[0]=2;ev.data[1]=interval>>8;ev.data[2]=interval;
    for(unsigned i=0;i<4;++i)ev.data[6-i]=id>>(8*i);
  }
  events.push_back(ev);
}
void connect(bool monitor){
  connected=true;++episode;
  event(BleEventType::Connect,23);
  event(BleEventType::CanSubscription,1);
  if(monitor)event(BleEventType::MonitorSubscription,2);
  printf("C %u %u\n",t,episode);
}
bool NimBLECharacteristic::indicate(const uint8_t* p,size_t n){
  assert(connected && n && n<=20);
  printf("M %u %u\n",t,p[0]);
  event(BleEventType::MonitorStatus,0,BLE_HS_EDONE);
  if(p[0]==3)events.push_back({BleEventType::MonitorResult,0,0,2,{0,p[1]},esp_timer_get_time()});
  if(p[0]==4)for(uint8_t i=1;i<=5;++i)
    events.push_back({BleEventType::MonitorValues,0,0,5,{i,0,0,0,i},esp_timer_get_time()});
  return true;
}
bool NimBLECharacteristic::notify(){
  assert(connected);
  if(this!=g_canCharacteristic){printf("G %u %zu\n",t,length);return true;}
  const auto id=rev1_get_u32(data);
  auto* slot=findCanSlot(id,mode=="alias" && id<0x700u && data[4]!=0);
  assert(slot && slot->dirty && (length==12 || length==6) && !memcmp(data+4,slot->data,length-4));
  if(mode.rfind("gjp",0)==0 && id==gjp::packetId){
    assert(length==6 && (t&1u) && data[4]==t%101 && data[5]==uint8_t(t));
  }
  assert(++calls<=4);
  const auto age=millis()-slot->lastRxMs;
  assert(age<=500 && age<=t);
  const bool beat=id>=0x778 && id<=0x77c;
  bool ok=true, heard=true;
  if(beat && t>=4500 && !injected) {
    if(mode=="fault"+std::to_string(id-0x778)){
      injected=true;ok=false;
    } else if(mode=="air" && id==0x77a){
      injected=true;heard=false;
    } else if(mode=="async" && id==0x778){
      injected=true;heard=false;asyncFailure=true;
    } else if(mode=="pause" || mode=="reconnect"){
      // Suspend a partially delivered group between two calls to loop().
      stopAfterFirst=true;
    }
  }
  if(mode=="outage" && t>=4500 && t<5650)ok=false;
  printf("T %u %u %u %u %u",t,id,t-age,unsigned(ok),unsigned(heard));
  if(beat){
    printf(" ");
    for(unsigned i=4;i<12;++i)printf("%02x",data[i]);
  }
  puts("");
  return ok;
}
struct Input {unsigned id, period, next;};
std::vector<Input> sources;
void makeTraffic(unsigned count,unsigned ph){
  constexpr unsigned ids[]={0x40,0x41,0x118,0x138,0x139,0x13a,0x13b,0x13c,0x143,0x146,
      0x2d2,0x241,0x328,0x32b,0x345,0x390,0x393,0x3a7,0x3ac,0x6e1,0x6e2};
  assert(count<=128);
  for(unsigned i=0;i<count;++i){
    const unsigned millis=i<2?10:i<10?20:i<11?30:i<12?50:i<21?100:50;
    const unsigned id=i<21?ids[i]:0x700+(i-21)+(i>=37);
    assert(id!=0x710 && id<0x777 && profileAllows(id));
    sources.push_back({id,millis*1000,((ph*i)%(mode=="burst"?10u:millis))*1000});
  }
}
void acquire(bool serial){
  static unsigned busyUntil=0;
  for(;;){
    auto p=std::min_element(sources.begin(),sources.end(),[](const Input& a,const Input& b){return a.next<b.next;});
    if(p==sources.end())break;
    const unsigned at=std::max(p->next,busyUntil);
    if(at>1000*t)break;
    if(serial)busyUntil=at+300;
    p->next+=p->period;
    uint8_t frame[8]{};
    if(routeDecision(p->id).allowed){
      cacheCanFrame(p->id,false,frame,8,millis());
      if(mode=="alias"){
        // Same numeric PID in a second CAN format.
        frame[0]=1;
        cacheCanFrame(p->id,true,frame,8,millis());
      }
    }
  }
}
}
#ifdef CHECK_ADMISSION
// This preflight uses the production admission state. A filtered source
// cannot claim an entry. A stale head cannot block a continuing source.
// No payload is retained for the waiting IDs, including at rollover.
static void checkAdmission(){
  using namespace cca;
  const uint32_t base=UINT32_MAX-250;
  discardCanCache();
  const uint8_t plain[8]={9,2,3}, fresh[8]={29,3,4};
  static_assert(ORDINARY_SLOTS==89 && WAIT_COUNT==39);
  for(unsigned id=1;id<=ORDINARY_SLOTS+WAIT_COUNT+1u;++id)
    cacheCanFrame(id,false,plain,8,base);
  assert(g_waitSize==WAIT_COUNT && g_waiting[g_waitFirst].pid==90);
  for(unsigned id=90;id<=129;++id)assert(!findCanSlot(id,false));
  // IDs 90..128 are now waiting. ID 129 is refused. Keep #91 live
  // while #90 has gone silent. No traffic may jump the queue.
  cacheCanFrame(91,false,plain,8,base+500u);
  assert(!findCanSlot(91,false));
  cacheCanFrame(91,false,fresh,8,base+501u);
  assert(findCanSlot(91,false) && findCanSlot(91,false)->data[0]==29);
  // Session teardown must drop both the queue and every sample.
  discardCanCache();
  assert(!g_waitSize && g_waitSlot==CAN_SLOT_COUNT);
  assert(!findCanSlot(91,false));
  const uint8_t deny[1]={0};
  handleRaceChronoFilterWrite(deny,1);
  for(unsigned id=1;id<=1024;++id){
    if(routeDecision(id).allowed)cacheCanFrame(id,false,plain,8,base);
  }
  assert(!g_waitSize);
  for(const auto& slot:g_canSlots)assert(!slot.used);
  clearRaceChronoFilter();
  g_canSlotEvictions=0;
}
#endif

int main(int argc,char**argv){
  using namespace cca;
  assert(argc==10);
  mode=argv[1];
#ifdef CHECK_ADMISSION
  checkAdmission();
#endif
  auto u=[&](int i){return unsigned(std::stoul(argv[i]));};
  const auto dt=u(2),jitter=u(3),gps=u(4),rate=u(5),count=u(6),ph=u(7),duration=u(8),monitor=u(9);
  assert(dt && jitter<=4 && rate>=10 && rate<=2000 && duration<=300000);
  NimBLEServer server;
  NimBLECharacteristic radio, control, sat;
  g_bleEvents=&events;g_bleServer=&server;g_canCharacteristic=&radio;g_monitorConfig=&control;
  g_oilPublishPeriodMs=rate;
  const bool flex=mode.rfind("gjp",0)==0;
  const bool all=mode.rfind("all-",0)==0;
  clockOrigin=mode=="wrap" || all || flex ? UINT32_MAX-3050u:0;
  if(flex)gjp::select(true,esp_timer_get_time());
  makeTraffic(count,ph);
  unsigned oil=rate, gpsAt=0, diagnostic=2000, rng=0;
  int stage=0;
  for(t=0;t<duration;){
    calls=0;
    storageHeartbeat();
    if(!episode && (mode!="late" || t>=3800)){
      connect(monitor);
      if(all || mode=="gjp-65535"){
        const uint16_t period=uint16_t(std::stoul(mode.substr(4)));
        events.push_back({BleEventType::Filter,0,0,3,{1,uint8_t(period>>8),uint8_t(period)}});
      }
    }
    if(asyncFailure){
      printf("N %u\n",t);
      event(BleEventType::NotifyFailure);
      asyncFailure=false;
    }
    if(t>=6000 && !stage && (mode=="deny" || mode=="partial" || mode=="filter" || mode=="unsub")){
      ++stage;printf("F %u %d\n",t,stage);
      if(mode=="unsub")event(BleEventType::CanSubscription,0);
      else{
        filter(0);
        filter(0x710,rate);filter(0x777,2000);
        if(mode=="partial")filter(0x779,100);
        if(mode=="filter")for(int i=0;i<5;++i)filter(0x778+i,1500);
      }
    }
    if(t>=12500 && stage==1){
      ++stage;printf("F %u %d\n",t,stage);
      if(mode=="unsub")event(BleEventType::CanSubscription,1);
      else events.push_back({BleEventType::Filter,0,0,3,{1,0,10}});
    }
    if(mode=="reconnect" && injected && connected) {
      connected=false;event(BleEventType::Disconnect);printf("D %u\n",t);
    }else if(mode=="reconnect" && !connected && t>=4700) {
      connect(monitor);injected=false;stage=3;
    }
    serviceBleEvents(millis());
    serviceMonitor(millis());
    uint8_t data[20]{};
    if(t>=oil){publishVirtualCan(0x710,data,8,millis());oil+=((t-oil)/rate+1u)*rate;}
    acquire(mode!="burst");
    if(flex){
      recording::Can2Frame frame{};
      frame.id=gjp::packetId;frame.size=8;frame.dlc=8;
      frame.data[0]=uint8_t(t%101);frame.data[1]=uint8_t(t);
      frame.data[7]=(t&1u)?0:8;
      if(mode=="gjp-select")gjp::select((t&1u)!=0,esp_timer_get_time());
      if(gjp::accepts(frame))gjp::observe(frame,esp_timer_get_time());
      serviceGjpPhone(millis());
    }
    if(t>=diagnostic){publishVirtualCan(0x777,data,8,millis());diagnostic+=2000;}
    if(gps && t>=gpsAt){
      if(gpsAt%1000==0)notifyCharacteristic(&sat,true,data,3,millis());
      gpsAt+=((t-gpsAt)/100+1u)*100;
      notifyCharacteristic(&sat,true,data,20,millis());
    }
    serviceCanForwarding(millis());
    if(stopAfterFirst && !injected && stage!=3){
      stopAfterFirst=false;injected=true;
      if(mode=="pause")pauseMs=650;
    }
    t+=dt+(jitter?((rng=rng*1664525u+1013904223u)>>30)%jitter:0u)+pauseMs;
    pauseMs=0;
  }
  printf("Z %u %u %u %u %u %u %u\n",t,g_bleNotifySuccesses,g_bleNotifyFailures,
         g_bleNotifyRateDrops,g_canStaleDropCount,g_canSlotEvictions,unsigned(g_monitor.configuredMask()));
}
