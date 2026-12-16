#include <initializer_list>
#include "dash.h"
#include "live.h"
#include "endpoint.h"
#include <cassert>
#include <cstdio>
using namespace wired;
int main(){
  Dash d;
  Endpoint e(true);
  e.attach();
  Decoder dec;
  Packet packet{},reply{};
  FrameView msg{};
  State state{1,0,nullptr,nullptr,nullptr};
  auto play=[&](uint64_t t){
    assert(e.next(t,state,packet));
    unsigned n=0;
    for (size_t i=0;i<packet.length;++i)n+=dec.feed(packet.bytes[i],msg);
    assert(n==1);
    d.frame(msg,(t+packet.length*40+500)/1000,reply,500);
  };
  play(500000);
  update(REV1_CH_RPM,4000,901000);
  update(REV1_CH_OIL_PRESSURE,275790,751000);
  play(1000000);
  assert(packet.length==78 && d.data[2].age==252620 && !d.valid(2,d.data[2].at));
  printf("PASS pressure stale at %u us including transport and service\n",d.data[2].age);
  uint8_t row[16]={1};
  row[6]=REV1_VALID;
  for(unsigned id:{1u,2u}){
    rev1_put_u16(row+4,id);
    unsigned limit=id==1?100000:250000;
    for(uint32_t age:{limit-2180,limit-2179,UINT32_MAX-1,UINT32_MAX}){
      rev1_put_u32(row+12,age);
      d.frame({REV1_SAMPLE_BATCH,0,0,0,row,sizeof(row)},1100,reply,500);
      assert(d.valid(id,1100)==(age==limit-2180));
      if(age>limit)assert(d.data[id].age==REV1_AGE_UNKNOWN);
      assert(!d.valid(id,1101));
    }
  }
}
