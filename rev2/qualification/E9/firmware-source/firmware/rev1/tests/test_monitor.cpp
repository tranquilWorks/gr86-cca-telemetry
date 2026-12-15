#include "../cca_telemetry/src/monitor.h"
#include "../cca_telemetry/src/protocol/rev1_wire.h"
#include <cassert>
#include <cstring>
#include <string>

#ifdef TEST_DASH
#include "dash.h"
#endif
using racechrono::Monitor;

int main() {
  Monitor m;
  uint8_t packet[20]{}, lap[28]{};
  uint64_t t = UINT64_C(0x100000000);
  assert(m.next(t, packet) == 0);
  m.subscribe(true);
  assert(m.next(++t, packet) == 1 && packet[0] == 0);
  assert(m.next(++t, packet) == 0);
  m.indication(true, ++t);
  const char* expected[] = {"channel(device(lap),lap_number)", "channel(device(lap),lap_time)*1000.0",
      "channel(device(lap),delta_lap_time)*1000.0", "channel(device(lap),previous_lap_time)*1000.0",
      "channel(device(lap),best_lap_time)*1000.0"};
  for (uint8_t id = 1; id <= 5; ++id) {
    unsigned fragment = 0;
    std::string text;
    // Exercise retransmission after an ATT send failure and an app sequence error.
    if (id == 2) {
      assert(m.next(++t, packet) == 20);
      m.indication(false, ++t);
      assert(m.next(++t, packet) == 0);
      t += 250000;
      assert(m.next(++t, packet) == 20);
      uint8_t bad[] = {1,id}; m.result(bad, 2, ++t);
      m.indication(true, ++t); t += 100000;
    }
    for (;;) {
      const size_t length = m.next(++t, packet);
      assert(length > 3 && length <= 20 && packet[1] == id && packet[2] == fragment++);
      text.append(reinterpret_cast<char*>(packet+3),length-3);
      if (packet[0] == 3) {
        uint8_t wrong[] = {0, uint8_t(id+1)};
        m.result(wrong, sizeof(wrong), ++t);
        uint8_t response[8]{0,id};
        if (id==4) response[0]=2;  // Equation exception, keep the other fields.
        if (id%2) m.result(response,2,++t);
        m.indication(true,++t);
        if (!(id%2)) m.result(response,id==4?8:2,++t);
        break;
      }
      assert(packet[0] == 2); m.indication(true, ++t);
    }
    assert(text == expected[id-1]);
  }
  assert(m.rejectedEquations()==1 && m.configuredMask()==0x17);
  assert(m.next(++t,packet)==1 && packet[0]==4);
  const uint64_t poll = t;
  uint8_t some[] = {1,0,0,0,2,2,0,0,4,0,3,0xff,0xff,0xff,0x85};
  uint8_t best[] = {5,0,0,3,0};
  m.values(best,5,poll-1); // Previously queued value cannot complete this refresh.
  m.values(some,14,++t);  // Reject the whole malformed write.
  m.values(some,sizeof(some),++t); m.indication(true,++t);
  m.snapshot(true,++t,lap);
  assert(rev1_get_u16(lap)==3 && rev1_get_u16(lap+2)==0 && rev1_get_u32(lap+24)==UINT32_MAX);
  m.values(best,5,++t); const uint64_t done=t;
  m.snapshot(true,++t,lap);
  assert(rev1_get_u16(lap)==7 && rev1_get_u16(lap+2)==0x17);
  assert(rev1_get_i32(lap+12)==-123 && rev1_get_u32(lap+24)==1);
#ifdef TEST_DASH
  Dash dash; dash.known=true; dash.lastHello=1000;
  wired::Packet wire{},reply{};
  wired::FrameView msg{};
  wired::Decoder decoder;
  auto deliver=[&](unsigned now){
    assert(wired::encode(wire,{REV1_MONITOR_LAP,0,now,now*1000ULL,lap,28}));
    unsigned frames=0;
    for(size_t i=0;i<wire.length;i++)frames+=decoder.feed(wire.bytes[i],msg);
    assert(frames==1);
    dash.frame(msg,now,reply);
  };
  deliver(1001);assert(dash.lapVisible(1001)&&dash.lap==2&&dash.delta==-123);
  assert(!dash.lapVisible(2501)); // paused updates
  auto partial=m;
  uint8_t nextLap[]={1,0,0,0,3};
  partial.values(nextLap,5,t+1);
  partial.snapshot(true,t+2,lap);deliver(1002);assert(!dash.lapVisible(1002)&&!dash.delta);
  partial.values(some+10,5,t+3);
  partial.snapshot(true,t+4,lap);deliver(1003);assert(!dash.lapVisible(1003));
  partial=m;
  const auto refresh=t+1000001;
  assert(partial.next(refresh,packet)==1);
  partial.indication(true,refresh+1);
  partial.values(nextLap,5,refresh+2);
  partial.snapshot(true,refresh+3,lap);deliver(1004);assert(!dash.lapVisible(1004));
  partial.values(some+5,10,refresh+4);
  partial.snapshot(true,refresh+5,lap);deliver(1005);assert(!dash.lapVisible(1005));
  partial.values(best,5,refresh+6);
  partial.snapshot(true,refresh+7,lap);deliver(1006);assert(dash.lap==3 && dash.delta==-123);
  auto copy=m;
  uint8_t removed[]={3,0x7f,0xff,0xff,0xff};
  copy.values(removed,5,t+1);copy.snapshot(true,t+2,lap);deliver(1010);
  assert(!dash.lap && !dash.delta);
  m.snapshot(false,t+3,lap);deliver(1011);assert(!dash.lap);
  copy.subscribe(false);copy.subscribe(true);copy.snapshot(true,t+4,lap);
  deliver(1012);assert(!dash.lap);
  m.snapshot(true,t+1500000,lap);deliver(1013);assert(!dash.lap);
  m.snapshot(true,t+6,lap);deliver(1014);assert(dash.lap==2);
#endif
  uint8_t invalid[] = {2,0x7f,0xff,0xff,0xff};
  m.values(invalid,5,++t); m.snapshot(true,++t,lap); assert(rev1_get_u16(lap+2)==0x15);
  // An older queued write must not undo the newer explicit invalidation.
  m.values(some, sizeof(some), done-1);
  m.snapshot(true,++t,lap);
  assert(rev1_get_u16(lap+2)==0x15);
  // The last field of a multipart Update All can arrive much later than
  // the lap and delta. The next snapshot ages each field from its own receipt.
  Monitor delayed = m;
  uint64_t update = done + 1000001;
  assert(delayed.next(update, packet) == 1 && packet[0] == 4);
  delayed.indication(true, update+1);
  delayed.values(some, sizeof(some), update+10);
  delayed.values(best, sizeof(best), update+900000);
  delayed.snapshot(true, update+2500011, lap);
  assert(rev1_get_u16(lap)==7 && rev1_get_u32(lap+24)==1600011);
  assert(rev1_get_u16(lap+2)==0x10 && rev1_get_i32(lap+4)==0 && rev1_get_i32(lap+12)==0);
  assert(rev1_get_i32(lap+20)==768);
  // An ordinary unsolicited change refreshes only the changed field.
  delayed.values(some, 5, update+2500012);
  delayed.snapshot(true, update+2500013, lap);
  assert(rev1_get_u16(lap+2)==0x11 && rev1_get_i32(lap+4)==2);
  t=done+2500001; m.snapshot(true,t,lap);
  assert(rev1_get_u16(lap)==3 && !rev1_get_u16(lap+2) && rev1_get_u32(lap+24)==2500001);
  m.subscribe(false); m.snapshot(false,++t,lap);
  assert(!rev1_get_u16(lap) && rev1_get_u32(lap+24)==UINT32_MAX);
  m.subscribe(true);assert(m.next(++t,packet)==1 && packet[0]==0);
  t+=5000001;assert(!m.next(t,packet));m.indication(true,++t);assert(!m.next(++t,packet));
  m.subscribe(false);m.subscribe(true);assert(m.next(++t,packet)==1 && packet[0]==0);
}
