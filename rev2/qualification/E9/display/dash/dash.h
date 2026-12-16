#pragma once
#include "frame.h"
#include <cmath>
#include <cstring>
struct Dash {
  struct Entry { int32_t value=0; uint32_t at=0,age=0; uint8_t validity=0; };
  Entry data[33]{};
  uint64_t boot=0;
  bool joined=false,known=false,low=false,pending=false,havePoll=false;
  uint32_t lastPoll=0, seq=0, requested=0, issued=0, since=0, lastHello=0;
  uint32_t lastStorage=0, lapAt=0;
  int32_t lap=0,delta=0;
  uint8_t storage=0;
  uint32_t losses=0;
  bool lossWarning=false;
  bool lapVisible(uint32_t now) const {
    return known && lap>0 && now-lapAt<1500 && now-lastHello<=1800;
  }
  // Advisory only, disabled until thresholds have been commissioned.
  struct Policy {int rpm=3000,tempC=75;float psi=0,hysteresis=3;unsigned debounce=350;} policy;
  bool valid(int i,uint32_t now) const {
    const auto& d=data[i];
    unsigned limit=i==1?100:i==2?250:i==9||i==30?1500:500;
    return known && now-lastHello<=1800 && d.validity==REV1_VALID &&
      now-d.at<=limit && d.age<=1000u*(limit-(now-d.at));
  }
  bool pressureAlarm(uint32_t now){
    if(!valid(1,now)||!valid(2,now)||!valid(3,now)||policy.psi<=0 ||
       data[1].value<policy.rpm || data[3].value<100*policy.tempC)return low=pending=false;
    const float psi=data[2].value/6894.757293f;
    if(psi>=policy.psi+policy.hysteresis)return low=pending=false;
    if(psi<policy.psi){
      if(!pending){since=now;pending=true;}
      if(now-since>=policy.debounce)low=true;
    } else pending=false;
    return low;
  }
  bool frame(const wired::FrameView& m,uint32_t now,wired::Packet& reply,unsigned elapsedUs=0){
    const auto* b=m.payload;
    if(m.type==REV1_HELLO && !m.flags && m.length==16){
      uint64_t id=rev1_get_u64(b);
      if(rev1_get_u32(b+8)!=REV1_SCHEMA_ID || rev1_get_u16(b+12)!=REV1_SCHEMA_REVISION){
        known=false;return false;
      }
      if(!known || id!=boot || now-lastHello>1800){
        auto previous=losses;
        bool same=id==boot,keep=lossWarning;
        Policy saved=policy;*this=Dash{};policy=saved;
        if(same){losses=previous;lossWarning=keep;}
        boot=id;
      }
      known=rev1_get_u32(b+8)==REV1_SCHEMA_ID && rev1_get_u16(b+12)==REV1_SCHEMA_REVISION;
      lastHello=now;return false;
    }
    if(!known || now-lastHello>1800)return false;
    if(m.type==REV1_SAMPLE_BATCH && !m.flags && m.length>=4 && !rev1_get_u16(b+2) &&
       m.length==4u+12u*rev1_get_u16(b)){
      // COBS upper bound including delimiter, 8N1 at 250 kbaud.
      const uint32_t raw=REV1_HEADER_SIZE+m.length+REV1_CRC_SIZE;
      const uint64_t transit=uint64_t(elapsedUs)+40u*(raw+raw/254+2);
      for(unsigned i=4;i<m.length;i+=12){
        auto id=rev1_get_u16(b+i);if(id>32 || !id)continue;
        const uint64_t age=transit+rev1_get_u32(b+i+8);
        data[id]={rev1_get_i32(b+i+4),now,age>=REV1_AGE_UNKNOWN?REV1_AGE_UNKNOWN:uint32_t(age),b[i+2]};
      }
    }
    if(m.type==0x30 && !m.flags && m.length==32 && b[0]==1){
      storage=b[1];lastStorage=now;
      const auto count=rev1_get_u32(b+8);
      if(count!=losses)lossWarning=true; // includes counter wrap and missed initial losses
      losses=count;
    }
    if(m.type==REV1_MONITOR_LAP && !m.flags && m.length==28){
      lap=delta=0;
      // 250 kbaud, 40 us per byte. Include framing, RX service and round up.
      const uint64_t ageUs=uint64_t(rev1_get_u32(b+24))+elapsedUs+64*40;
      // No session-running assertion. Display only fresh, connected Monitor values.
      constexpr unsigned required=REV1_MONITOR_CONNECTED|REV1_MONITOR_CONFIGURED|REV1_MONITOR_RESPONSIVE;
      if((rev1_get_u16(b)&required)==required && (rev1_get_u16(b+2)&5)==5 && ageUs<1500000){
        lap=rev1_get_i32(b+4);delta=rev1_get_i32(b+12);lapAt=now-uint32_t((ageUs+999)/1000);
      }
    }
    if(m.type==REV1_ACK && m.flags==REV1_FLAG_RESPONSE && m.length==12 &&
       rev1_get_u32(b)==requested && rev1_get_u16(b+4)==REV1_SUBSCRIBE)joined=rev1_get_u16(b+6)==REV1_ACK_OK;
    if(m.type!=REV1_COMMAND || m.flags!=REV1_FLAG_REQUEST_REPLY || m.length!=16 ||
       rev1_get_u16(b+4)!=REV1_POLL || rev1_get_u16(b+6)!=8 || rev1_get_u16(b+14))return false;
    if(rev1_get_u32(b+8)>12000 || rev1_get_u16(b+12)>REV1_MAX_WIRE_FRAME)return false;
    uint32_t id=rev1_get_u32(b);
    if(havePoll && int32_t(id-lastPoll)<=0)return false;
    lastPoll=id;havePoll=true;
    uint8_t msg[24]={};rev1_put_u32(msg,id);
    if(joined){
      rev1_put_u16(msg+4,REV1_POLL);
      wired::encode(reply,{REV1_ACK,REV1_FLAG_RESPONSE,seq++,uint64_t(now)*1000,msg,12});
    }else{
      requested=id;issued=now;
      rev1_put_u16(msg+4,REV1_SUBSCRIBE);rev1_put_u16(msg+6,16);
      rev1_put_u16(msg+8,32);rev1_put_u16(msg+10,6);
      const uint8_t ids[]={2,1,3,4,9,30};
      for(unsigned i=0;i<6;++i)rev1_put_u16(msg+12+i*2,ids[i]);
      wired::encode(reply,{REV1_COMMAND,REV1_FLAG_REQUEST_REPLY,seq++,uint64_t(now)*1000,msg,24});
    }
    return reply.length && reply.length<=rev1_get_u16(b+12) &&
        uint64_t(elapsedUs)+reply.length*40+600<=rev1_get_u32(b+8);
  }
};
