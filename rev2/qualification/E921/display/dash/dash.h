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
  uint32_t syncAge=UINT32_MAX,progressAge=UINT32_MAX,spaceAge=UINT32_MAX;
  uint32_t transportMs=0;
  uint64_t storageTimeUs=0;
  uint8_t storageAt(uint32_t now) const {
    const uint64_t age=uint64_t(now-lastStorage)+transportMs;
    if(!known || now-lastHello>1800 || age>=2000 || storage>=8)return 0;
    if(storage==2 && (age+syncAge>2500 || age+progressAge>1200 || age+spaceAge>=65000))return 4;
    return storage;
  }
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
  // Optical expiry starts at acquisition, not the next refresh. See EXPIRY.md.
  // valid() remains the wire rule, including exact 250 ms equality.
  static constexpr uint32_t pressureDrawUs=106000;
  uint64_t pressureFrameUs=0,pressureSourceUs=0,pressureHelloUs=0,helloCharge=0;
  uint32_t pressureEpoch=0,pressureAge=0;
  bool pressureBlocked=false,havePressureSource=false;
  bool pressureVisible(uint32_t now) const {
    const auto& oil=data[REV1_CH_OIL_PRESSURE];
    const uint32_t elapsed=now-oil.at; // millis wrap
    return !pressureBlocked && valid(REV1_CH_OIL_PRESSURE,now) &&
           elapsed<=pressureDrawUs/1000 && oil.age<=pressureDrawUs-elapsed*1000 &&
           pressureAge<=pressureDrawUs-elapsed*1000;
  }
  void suppressPressure(){
    pressureBlocked=true;
    low=pending=false;
    ++pressureEpoch; // survives an invalid snapshot overwritten before view()
  }
  bool pressureAlarm(uint32_t now){
    if(!valid(1,now)||!pressureVisible(now)||!valid(3,now)||policy.psi<=0 ||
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
    if(m.type==REV1_HELLO && (m.flags || m.length!=16))suppressPressure();
    if(m.type==REV1_HELLO && !m.flags && m.length==16){
      uint64_t id=rev1_get_u64(b);
      if(rev1_get_u32(b+8)!=REV1_SCHEMA_ID || rev1_get_u16(b+12)!=REV1_SCHEMA_REVISION){
        suppressPressure();known=false;return false;
      }
      if(!known || id!=boot || now-lastHello>1800){
        auto previous=losses,epoch=pressureEpoch;
        bool same=id==boot,keep=lossWarning;
        const auto tx=pressureFrameUs,source=pressureSourceUs,hello=pressureHelloUs,status=storageTimeUs;
        const bool seen=havePressureSource;
        Policy saved=policy;*this=Dash{};policy=saved;
        if(same){
          losses=previous;lossWarning=keep;
          storageTimeUs=status;
          // Rejoining the same logger cannot make a prior acquisition fresh.
          pressureFrameUs=tx;pressureSourceUs=source;pressureHelloUs=hello;
          havePressureSource=seen;
        }
        pressureBlocked=true;pressureEpoch=epoch+1;boot=id;
      }
      if(m.timeUs<pressureHelloUs){
        suppressPressure();helloCharge=REV1_AGE_UNKNOWN;
      }else{
        pressureHelloUs=m.timeUs;
        // 16-byte HELLO plus header, checksum, COBS code and delimiter.
        helloCharge=uint64_t(elapsedUs)+40u*(REV1_HEADER_SIZE+16+REV1_CRC_SIZE+2);
      }
      known=rev1_get_u32(b+8)==REV1_SCHEMA_ID && rev1_get_u16(b+12)==REV1_SCHEMA_REVISION;
      lastHello=now;return false;
    }
    if(!known || now-lastHello>1800)return false;
    if(m.type==REV1_SAMPLE_BATCH){
      if(m.flags || m.length<4 || rev1_get_u16(b+2) || m.length!=4u+12u*rev1_get_u16(b)){
        suppressPressure();return false;
      }
      bool oilSeen=false,untrusted=false;
      // COBS upper bound including delimiter, 8N1 at 250 kbaud.
      const uint32_t raw=REV1_HEADER_SIZE+m.length+REV1_CRC_SIZE;
      const uint64_t transit=uint64_t(elapsedUs)+40u*(raw+raw/254+2);
      for(unsigned i=4;i<m.length;i+=12){
        auto id=rev1_get_u16(b+i);if(id>32 || !id)continue;
        const auto encodedAge=rev1_get_u32(b+i+8);
        const uint64_t age=transit+encodedAge;
        if(id==REV1_CH_OIL_PRESSURE){
          if(!pressureVisible(now))suppressPressure();
          // Keep separate wire and presentation clocks. An old frame, a
          // reversal of source time or a repeat after expiry cannot rearm LOW.
          const uint64_t source=m.timeUs>=encodedAge ? m.timeUs-encodedAge : 0;
          const uint64_t local=1000ULL*(now-lastHello);
          const uint64_t sent=m.timeUs-pressureHelloUs;
          const bool timed=m.timeUs>=pressureHelloUs && sent<=local+pressureDrawUs &&
                           local<=sent+pressureDrawUs && m.timeUs>pressureFrameUs;
          const bool repeat=havePressureSource && source==pressureSourceUs;
          untrusted=oilSeen || !timed || encodedAge>m.timeUs || b[i+3]!=0 ||
                    (havePressureSource && source<pressureSourceUs) ||
                    (repeat && (pressureBlocked || data[id].value!=rev1_get_i32(b+i+4)));
          oilSeen=true;
          if(timed)pressureFrameUs=m.timeUs;
          if(!untrusted && b[i+2]==REV1_VALID && age<REV1_AGE_UNKNOWN){
            // Never move the original expiry later on a retransmission.
            const auto prior=repeat ? pressureAge+1000u*(now-data[id].at) : 0;
            // Charge the larger of the packet path and the independent
            // HELLO-to-receipt interval. Never add the two wire times.
            const uint64_t sinceHello=helloCharge+local+encodedAge;
            const uint64_t projected=sinceHello>sent ? sinceHello-sent : 0;
            const uint64_t charge=projected>age ? projected : age;
            pressureAge=charge>=REV1_AGE_UNKNOWN ? REV1_AGE_UNKNOWN :
                        prior>charge ? prior : uint32_t(charge);
            pressureSourceUs=source;havePressureSource=true;
          }
        }
        data[id]={rev1_get_i32(b+i+4),now,age>=REV1_AGE_UNKNOWN?REV1_AGE_UNKNOWN:uint32_t(age),b[i+2]};
      }
      if(oilSeen){
        pressureBlocked=untrusted;
        if(!pressureVisible(now))suppressPressure();
      }
    }
    if(m.type==0x30){
      if(m.flags || m.length!=32 || b[0]!=1 || b[1]>=8 ||
         (storageTimeUs && m.timeUs<=storageTimeUs)){
        storage=0;return false;
      }
      storage=b[1];lastStorage=now;
      storageTimeUs=m.timeUs;
      // The age fields describe the logger at packet creation. Include
      // serial time, local RX service and elapsed time through this draw.
      transportMs=uint32_t((uint64_t(elapsedUs)+40*(REV1_HEADER_SIZE+32+REV1_CRC_SIZE+2)+999)/1000);
      syncAge=rev1_get_u32(b+4);
      progressAge=rev1_get_u32(b+28);
      spaceAge=rev1_get_u32(b+16)==UINT32_MAX?UINT32_MAX:rev1_get_u32(b+20);
      if(storage==2 && b[2]!=REV1_SD_READY)storage=4;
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
