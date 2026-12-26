// Compile the issued view() unchanged. Only FreeRTOS, the draw calls and LCD
// are stand-ins. Measure the actual numeric, warning and advisory requests.
#include "dash.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <string>
#include <cstring>
#include <cstdint>

static uint64_t at;
static uint32_t millis(){return uint32_t(at/1000);}
static uint16_t pixels[800*480];
constexpr int frames=1,panel=0,pdTRUE=1;
static bool queued=false;
static Dash input;
static int xQueueReceive(int,Dash* d,int){
  if(!queued)return 0;
  *d=input;queued=false;return 1;
}
static std::string glyph;
static bool low;
static void draw(int,int y,int,const char* s,uint16_t color){
  if(y==82 || y==100)glyph=s;
  if(y==112){assert(color==0xf800);low=std::strcmp(s,"LOW")==0;}
}
static void esp_lcd_panel_draw_bitmap(int,int,int,int,int,uint16_t*){}
#include "view.inc"

using namespace wired;
static Packet reply{};
static uint64_t id;
static void hello(uint64_t us,bool enable=true,bool change=true,bool valid=true){
  uint8_t h[16]={};
  if(change)++id;
  rev1_put_u64(h,id);
  rev1_put_u32(h+8,valid?REV1_SCHEMA_ID:0);
  rev1_put_u16(h+12,REV1_SCHEMA_REVISION);
  rev1_put_u16(h+14,31);
  input.frame({REV1_HELLO,0,0,us-2060,h,sizeof h},us/1000,reply,380);
  input.policy.psi=enable?35:0;
  input.policy.debounce=0;
  queued=true;
}
// Exercise actual framing, decoding, transit charging and the overwrite queue.
// Return the receive instant on the absolute acquisition clock.
static uint64_t sample(uint64_t tx,uint32_t age=5000,unsigned late=300,unsigned service=80,
                       uint8_t validity=REV1_VALID,unsigned quality=0,int value=206843,
                       uint64_t extra=0){
  uint8_t b[4+12*6]={};
  rev1_put_u16(b,6);
  const int ids[]={2,1,3,4,9,30},values[]={value,4200,8700,8700,12500,3};
  for(unsigned j=0;j<6;j++){
    auto p=b+4+12*j;rev1_put_u16(p,ids[j]);
    p[2]=j?uint8_t(REV1_VALID):validity;p[3]=j?0:quality;
    rev1_put_u32(p+4,values[j]);rev1_put_u32(p+8,j?5000:age);
  }
  Packet out{};
  assert(encode(out,{REV1_SAMPLE_BATCH,0,1,tx,b,sizeof b}) && out.length==102);
  uint64_t rx=tx+out.length*40+service+extra;
  FrameView f{};
  Decoder decoder;
  unsigned seen=0;
  for(size_t n=0;n<out.length;n++)seen+=decoder.feed(out.bytes[n],f);
  assert(seen==1);
  input.frame(f,rx/1000,reply,late+service);
  queued=true;
  return rx;
}
static bool number(uint64_t time){
  at=time;glyph.clear();low=false;
  view();
  assert(!glyph.empty());
  bool ok=glyph.find("30.0")!=std::string::npos || glyph.find("36.0")!=std::string::npos;
  assert(ok || !low);
  return ok;
}


// Compile the actual UART loop too. Only the device I/O is simulated.
static uint32_t micros(){return uint32_t(at);}
static void delayMicroseconds(unsigned t){at+=t;}
static Dash& dash=input;
static Decoder decoder;
static Packet response;
static void xQueueOverwrite(int,const Dash* d){assert(d==&input);queued=true;}
static struct Port {
  Packet packet{};
  size_t cursor=0;
  unsigned available() const {return packet.length-cursor;}
  uint8_t read(){assert(available());return packet.bytes[cursor++];}
  void write(const uint8_t*,size_t){assert(false);}
  void flush(){assert(false);}
} Serial1;
#include "loop.inc"

static void serial(){
  const uint64_t t=6000000;
  hello(t-10000);
  auto deliver=[](uint64_t time,bool corrupt){
    auto tx=time-1680;
    uint8_t row[16]={1};
    rev1_put_u16(row+4,REV1_CH_OIL_PRESSURE);row[6]=REV1_VALID;
    rev1_put_u32(row+8,206843);rev1_put_u32(row+12,5000);
    assert(encode(Serial1.packet,{REV1_SAMPLE_BATCH,0,55,tx,row,sizeof(row)}));
    if(corrupt)Serial1.packet.bytes[Serial1.packet.length-2]^=128;
    Serial1.cursor=0;at=time;loop();
    assert(queued && !Serial1.available());
    return number(time);
  };
  assert(deliver(t,false));
  // No other traffic between arrivals. Keep individual loop gaps <=1500 us.
  for(int i=1;i<10;i++){at=t+1000*i;loop();}
  assert(!deliver(t+10000,true) && !low && decoder.errors()==1);
  for(int i=11;i<20;i++){at=t+1000*i;loop();}
  assert(deliver(t+20000,false));
  assert(!deliver(t+24000,false) && !low); // stalled loop, discarded frame
  for(int i=25;i<30;i++){at=t+1000*i;loop();}
  assert(deliver(t+30000,false));
  std::puts("serial CRC corruption, skipped delivery and valid recovery PASS");
}

static void phases(bool challenge){
  unsigned worst=0,earliest=999999,checks=0;
  for(unsigned phase=0;phase<30000;phase+=challenge?37:1000){
    for(unsigned offset: {0u,1u,159u,499u,839u,840u,841u,999u}){
      if(!challenge && offset)continue;
      for(unsigned slip: {0u,2000u}){
        if(!challenge && slip)continue;
        const uint64_t source=(challenge?(uint64_t(UINT32_MAX)-50)*1000:1000000)+offset;
        hello(source-300000);
        const auto rx=sample(source+5000,5000,challenge?1500:300,challenge?500:80);
        assert(input.data[2].age==(challenge?11080:9460));
        unsigned last=0,first=0;
        for(unsigned ms=phase;ms<250000;ms+=30000){
          const unsigned t=ms+(((ms/30000)%2)?slip:0);
          if(source+t<rx)continue;
          if(!number(source+t)){assert(glyph=="STALE");first=t;break;}
          // The 100 ms RPM gate may clear LOW even before pressure expires.
          assert(low==input.valid(REV1_CH_RPM,millis()));
          if(!last)assert(low);
          last=t;
        }
        assert(last && first>last && last<=Dash::pressureDrawUs+1000 &&
               first-last<=32000 && first<=Dash::pressureDrawUs+1000+32000);
        assert(!number(source+first+30000) && !low);
        earliest=std::min(first,earliest);worst=std::max(first,worst);
        if(!challenge)std::printf("phase %u last_numeric_us %u first_stale_us %u\n",phase/1000,last,first);
        ++checks;
      }
    }
  }
  std::printf("sweeps %u earliest %u latest %u\n",checks,earliest,worst);
}

static void boundaries(){
  const uint64_t t=5000000000ULL;
  hello(t-10000,false);
  assert(number(sample(t)) && !low); // Disabled on the issued image.
  assert(Dash{}.policy.psi==0);
  constexpr uint32_t limit=Dash::pressureDrawUs;
  for(unsigned a:{limit-1,limit,limit+1,250000u,250001u,UINT32_MAX-1,UINT32_MAX}){
    hello(t-10000);
    const auto rx=sample(t,a<UINT32_MAX-1?a-4460:a);
    assert(input.valid(2,rx/1000)==(a<=250000));
    assert(number(rx)==(a<=limit) && low==(a<=limit));
    if(a>=UINT32_MAX-1)assert(input.data[2].age==REV1_AGE_UNKNOWN);
  }
  // Crossing tick boundaries just after RX can hide up to 999 us, no more.
  for(unsigned sub=0;sub<1000;sub++){
    const auto tx=t+sub;
    hello(t-10000);
    auto rx=sample(tx,limit-4460);
    assert(number(rx) && low);
    assert(number(rx/1000*1000+999) && low);
    assert(!number((rx/1000+1)*1000) && !low);
  }
  std::printf("cutoff %u native_us protocol 250000 sub_ticks 1000\n",limit);
}

static void faults(){
  const uint64_t t=1000000;
  for(uint8_t invalid:{REV1_UNAVAILABLE,REV1_SENSOR_FAULT,REV1_CONFIG_ERROR,REV1_STALE}){
    hello(t-10000);
    assert(number(sample(t)) && low);
    assert(!number(sample(t+30000,5000,300,80,invalid)));
    if(invalid==REV1_SENSOR_FAULT)assert(glyph=="SENSOR FAULT");
    if(invalid==REV1_CONFIG_ERROR)assert(glyph=="UNCALIBRATED");
    assert(number(sample(t+60000)));
  }
  hello(t-10000);
  assert(number(sample(t)) && low);
  assert(!number(sample(t+30000,5000,300,80,REV1_VALID,1)));
  assert(number(sample(t+60000)) && low);
  // The invalid snapshot gets overwritten. A reading in the hysteresis
  // band may not carry LOW across the missed fault or a reboot.
  sample(t+90000,5000,300,80,REV1_SENSOR_FAULT);
  assert(number(sample(t+120000,5000,300,80,REV1_VALID,0,248211)) && !low);
  assert(number(sample(t+150000)) && low);
  hello(t+160000);
  assert(!number(t+160001));
  assert(number(sample(t+180000,5000,300,80,REV1_VALID,0,248211)) && !low);
  assert(number(sample(t+210000)) && low);
  hello(t+220000,true,false,false);
  assert(!number(t+220001));
  hello(t+230000,true,false);
  assert(!number(t+230000));
  assert(number(sample(t+240000)) && low);
  uint8_t bad[4]={3};
  input.frame({REV1_SAMPLE_BATCH,0,77,t+245000,bad,sizeof bad},1245,reply);
  queued=true;
  assert(!number(t+245000));
  assert(number(sample(t+270000)) && low);
  // A new packet carrying an old acquisition must carry its real age.
  assert(!number(sample(t+380000,115000)));
  assert(number(sample(t+400000)));
  assert(!number(sample(t+400000,5000,300,80,REV1_VALID,0,206843,60000)));
  assert(number(sample(t+500000)) && low);
  assert(number(sample(t+550000)) && low); // equal value, fresh acquisition
  assert(!number(t+700000) && !number(t+2500000));
  queued=true; // old snapshot after a full modulo clock cycle
  assert(!number(t+555000+(1ULL<<32)*1000));
  // A still valid wire timestamp must not renew the oil indication
  // after a schema interruption or a same-boot HELLO timeout.
  for(bool timedOut:{false,true}){
    hello(t-10000);
    assert(number(sample(t)) && low);
    const uint64_t later=t+(timedOut?2000000:30000);
    if(!timedOut)hello(t+15000,true,false,false);
    assert(!number(later-1) && !low);
    hello(later,true,false);
    assert(!number(later));
    assert(!number(sample(t,5000,300,80,REV1_VALID,0,206843,later-t)) && !low);
    assert(number(sample(later+20000)) && low);
  }
  hello(t-10000);
  assert(number(sample(t)) && low);
  // New transmission of the same acquisition cannot restart its budget.
  auto later=sample(t+10000,15000,300,80,REV1_VALID,0,206843,40000);
  assert(number(later) && low);
  assert(!number(t+102000) && !low);
  sample(t+110000,115000);
  assert(!number(t+115000));
  assert(number(sample(t+120000)));
  assert(!number(sample(t+130000,15000,300,80,REV1_VALID,0,248211)));
  assert(!number(sample(t+140000,26000))); // reversed source clock
  assert(number(sample(t+150000)));
  // An unseen pre-gap packet delivered much later than the current HELLO clock.
  assert(!number(sample(t+160000,5000,300,80,REV1_VALID,0,206843,400000)));
  assert(number(sample(t+580000)));
  // Frame transmitted after the last HELLO, delayed between sender and
  // receiver. Use the independent HELLO clock to charge the elapsed gap.
  hello(t-10000);
  assert(number(sample(t,5000,300,80,REV1_VALID,0,206843,80000)));
  assert(!number(t+102000) && !low);
  std::puts("faults invalid unknown saturated replay silence overwrite wrap reset rejoin PASS");
}

int main(int argc,char**){
  phases(argc>1);
  boundaries();
  faults();
  serial();
}
