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
  update(REV1_CH_OIL_PRESSURE,275790,751000);
  play(1000000);
  printf("sample packet %zu bytes, reported age %u us, actual at reception %zu us, valid %d\n",packet.length,d.data[2].age,d.data[2].age+packet.length*40+500,d.valid(2,d.data[2].at));
}
