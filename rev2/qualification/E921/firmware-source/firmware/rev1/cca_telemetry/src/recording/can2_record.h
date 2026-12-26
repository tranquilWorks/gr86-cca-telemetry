#pragma once
#include "session_record.h"
#include <cstring>

namespace recording {
struct Can2Frame {
  uint32_t id=0,controllerUs=0;
  uint8_t flags=0,dlc=0,size=0;
  uint8_t data[64]{};
};
enum Can2Flag : uint8_t { extended=1, rtr=2, fdFormat=4, bitRateSwitch=8, errorPassive=16, discontinuity=32 };

inline bool parseRxObject(const uint8_t (&object)[76],Can2Frame& frame) {
  // MCP2518FD Table 3-6. Optional SID11 extension is disabled.
  const uint32_t ids=rev1_get_u32(object),control=rev1_get_u32(object+4);
  const bool ide=control&16, remote=control&32, brs=control&64, fd=control&128;
  const bool esi=fd && (control&256);
  if ((fd && remote) || (!fd && brs)) return false;
  frame.id=ide?((ids&0x7ff)<<18)|((ids>>11)&0x3ffff):(ids&0x7ff);
  frame.flags=(ide?extended:0)|(remote?rtr:0)|(fd?fdFormat:0)|(brs?bitRateSwitch:0)|(esi?errorPassive:0);
  frame.dlc=control&15;
  constexpr uint8_t lengths[]={0,1,2,3,4,5,6,7,8,12,16,20,24,32,48,64};
  frame.size=remote?0:fd?lengths[frame.dlc]:frame.dlc>8?8:frame.dlc;
  frame.controllerUs=rev1_get_u32(object+8);
  memcpy(frame.data,object+12,frame.size);
  return true;
}

inline unsigned can2Records(const Can2Frame& frame,uint64_t readUs,uint16_t generation,bool gap,Record (&group)[7]) {
  const unsigned chunks=(frame.size+11)/12;
  group[0]=event('F',frame.flags|(gap?discontinuity:0),readUs);
  rev1_put_u32(group[0].data()+16,frame.id);
  rev1_put_u32(group[0].data()+20,frame.controllerUs);
  rev1_put_u16(group[0].data()+24,generation);
  group[0][26]=frame.dlc;
  group[0][27]=chunks;
  for (unsigned i=0;i<chunks;++i) {
    group[i+1]=event('D',i,readUs);
    const unsigned remaining=frame.size-i*12;
    memcpy(group[i+1].data()+16,frame.data+i*12,remaining<12?remaining:12);
  }
  return chunks+1;
}
}
