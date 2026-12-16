#pragma once
// Bench-only. In-memory capture and the original receiver call are shared
// by the BOX target and the C++ host replay. Little endian, fixed width.
#include <cstdint>
#include <cstring>
#include "dash.h"

namespace bench {
struct Header {
  char magic[8];
  uint8_t challenge[32], elf[32];
  uint64_t device;
  uint32_t version, stride, count, total, overflow, skipped, errors, maxCost;
};
struct Record {
  uint64_t call, boot;
  uint32_t ordinal, sequence, crc, kind, previous, loop, now, at, hello;
  int32_t value;
  uint32_t age, validity, txBegin, txEnd, cost, reply;
};
static_assert(sizeof(Header)==112 && sizeof(Record)==80,"unexpected trace layout");
struct Capture {
  Record* data;
  unsigned capacity;
  Header header{};
  bool stopping=false, complete=false;
  uint64_t origin=0;
  uint32_t span=61200000;
  void initialize(Record *buffer,unsigned limit,uint64_t device,const uint8_t* id,const uint8_t* elf) {
    data=buffer;capacity=limit;
    std::memcpy(header.magic,"GR86RX10",8);
    std::memcpy(header.challenge,id,32);std::memcpy(header.elf,elf,32);
    header.device=device;header.version=1;header.stride=sizeof(Record);
  }
  static bool deliver(Dash& dash,const wired::FrameView& frame,wired::Packet& response,
                      uint64_t call,uint32_t now,uint32_t loop,uint32_t late) {
    return dash.frame(frame,now,response,uint32_t(call)-loop+late);
  }
  template<class Timer>
  void save(const wired::FrameView& frame,const Dash& dash,uint64_t call,
            uint32_t now,uint32_t loop,uint32_t late,bool reply,
            uint32_t begin,uint32_t end,Timer tick) {
    const uint32_t before=tick();
    ++header.total;
    if(header.count>=capacity){++header.overflow;complete=true;return;}
    if(!header.count)origin=call;
    const auto& oil=dash.data[2];
    // The pinned Decoder keeps the verified trailing CRC immediately
    // after payload until the next feed(). No encoding or printing here.
    auto& r=data[header.count];
    r={call,dash.boot,header.count,frame.sequence,rev1_get_u32(frame.payload+frame.length),
       frame.type,loop-late,loop,now,oil.at,dash.lastHello,oil.value,oil.age,
       oil.validity,begin,end,0,uint32_t(reply)};
    ++header.count;
    if(stopping && frame.type!=REV1_COMMAND)complete=true;
    if(frame.type==REV1_COMMAND && call-origin>=span)stopping=true;
    const auto cost=uint32_t(tick()-before);
    r.cost=cost;
    if(cost>header.maxCost)header.maxCost=cost;
  }
  template<class Sink>
  void dump(Sink send) const {
    // Only after the timed path stops. Truncation and reordering fail CRC.
    uint32_t checksum=0xffffffffu;
    auto block=[&](const void* src,size_t n){
      const uint8_t* p=static_cast<const uint8_t*>(src);
      for(size_t i=0;i<n;++i){
        checksum^=p[i];
        for(unsigned bit=0;bit<8;++bit)
          checksum=(checksum>>1)^(0xedb88320u & uint32_t(-int(checksum&1)));
      }
      send(p,n);
    };
    block(&header,sizeof(header));
    block(data,header.count*sizeof(Record));
    checksum^=0xffffffffu;
    send(reinterpret_cast<const uint8_t*>(&checksum),4);
  }
};
}
