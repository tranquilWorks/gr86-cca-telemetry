#include "dash/dash.h"
#include "endpoint.h"
#include "live.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>
using namespace wired;
int main(){
 Endpoint logger(true);
 Dash screen;
 Packet down,up;
 Decoder lcd,host;
 FrameView msg{},req{};
 auto receive=[](Decoder& d,Packet& p,FrameView& m){
  int n=0;
  for(size_t i=0;i<p.length;i++)n+=d.feed(p.bytes[i],m);
  return n;
 };
 uint8_t storage[32]={1,1,REV1_SD_READY};
 State state{123,0,nullptr,nullptr,storage};
 logger.attach();
 assert(logger.next(1000,state,down)&&receive(lcd,down,msg));
 assert(!screen.frame(msg,1,up)&&screen.known);
 auto poll=[&](unsigned id,unsigned delay=0){
   assert(logger.poll(id,2000,down)&&receive(lcd,down,msg));
   return screen.frame(msg,screen.lastHello+1,up,delay);
 };
 assert(!poll(1,11000)&&!poll(1)); // skipped late, reject duplicate
 assert(poll(2)&&receive(host,up,req)&&req.type==REV1_COMMAND);
 logger.command(req,state);
 assert(logger.next(3000,state,down)&&receive(lcd,down,msg));
 assert(!screen.frame(msg,3,up)&&screen.joined);
 assert(poll(3)&&receive(host,up,req)&&req.type==REV1_ACK);
 assert(!poll(3));
 auto get=[&](unsigned t){
   assert(logger.next(t*1000ULL,state,down)&&receive(lcd,down,msg));
   assert(!screen.frame(msg,t,up));
 };
 get(4); assert(screen.storage==1);
 storage[1]=2;get(5);assert(screen.storage==2);
 rev1_put_u32(storage+8,3);
 FrameView beat{0x30,0,0,6000,storage,32};
 screen.frame(beat,6,up);assert(screen.storage==2&&screen.lossWarning);
 storage[1]=6;beat.timeUs=7000;screen.frame(beat,7,up);assert(screen.storage==6);
 storage[1]=3;beat.timeUs=8000;screen.frame(beat,8,up);assert(screen.storage==3);
 storage[1]=2;beat.timeUs=9000;screen.frame(beat,9,up);assert(screen.lossWarning);
 Dash reconnect=screen;
 uint8_t hello[16]={};rev1_put_u64(hello,screen.boot);rev1_put_u32(hello+8,REV1_SCHEMA_ID);
 rev1_put_u16(hello+12,REV1_SCHEMA_REVISION);
 reconnect.frame({REV1_HELLO,0,0,0,hello,16},3000,up);
 assert(reconnect.lossWarning && !reconnect.storage);
 screen.policy.psi=20;
 for(int t=10;t<=410;t+=50){
   update(1,4000,t*1000);update(2,68948,t*1000);update(3,8500,t*1000);
   get(t);assert(screen.valid(2,t));assert(screen.pressureAlarm(t)==(t>=360));
 }
 update(2,24*6895,460000);update(1,4000,460000);get(460);
 assert(!screen.pressureAlarm(460)&&!screen.valid(2,711));
 // Service jitter must not accumulate into a permanently slower subscription.
 for(unsigned tick : {3000u,5050u}){
 Endpoint jitter=logger;
 unsigned count=0;
 uint64_t last=0;
 for(uint64_t t=500000;t<60500000;t+=tick){
   if(!jitter.next(t,state,down))continue;
   assert(receive(lcd,down,msg));
   if(msg.type==REV1_SAMPLE_BATCH){++count;last=t;}
 }
 assert(count>=1874 && count<=1876 && last>=60460000);
 assert(jitter.next(70000000,state,down));
 unsigned bursts=0;
 while(jitter.next(70000000,state,down)){
   assert(receive(lcd,down,msg));
   bursts+=msg.type==REV1_SAMPLE_BATCH;
 }
 assert(bursts==1);
 printf("PASS %u sample batches in 60 s with %u us service ticks and no backlog after stall\n",count,tick);
 }
 get(510);
 down.bytes[4]^=1;assert(!receive(lcd,down,msg)&&lcd.errors());
 state.bootId++;get(1002);assert(!screen.joined&&!screen.valid(2,1002)&&!screen.storage);
 assert(!screen.lossWarning && !screen.losses);assert(poll(1)); // also check request ID reset
 Dash fresh;assert(!fresh.frame(msg,1003,up));
 assert(!screen.frame(msg,4000,up));
 // Force service jitter across the 32-bit microsecond boundary. The
 // preceding batch arrived late, just before the next phase deadline.
 for (unsigned n:{1u,2u}) {
   Endpoint e(true);
   State s{9,0,nullptr,nullptr,nullptr};
   const uint64_t base=(1ULL<<32)-50000;
   auto send=[&](uint64_t at,int type){
     bool sent=e.next(base+at,s,down);
     if(!type){assert(!sent);return;}
     assert(sent&&receive(lcd,down,msg)&&msg.type==type);
   };
   auto subscribe=[&](unsigned at){
     uint8_t b[16]{};
     rev1_put_u16(b+4,REV1_SUBSCRIBE);rev1_put_u16(b+6,4+2*n);
     rev1_put_u16(b+8,32);rev1_put_u16(b+10,n);
     rev1_put_u16(b+12,1);rev1_put_u16(b+10+2*n,2);
     e.command({REV1_COMMAND,REV1_FLAG_REQUEST_REPLY,0,0,b,static_cast<uint16_t>(12+2*n)},s);
     send(at,REV1_ACK);
   };
   e.attach();send(0,REV1_HELLO);subscribe(1);
   update(1,3500,base); update(2,345000,base);
   send(10,REV1_SAMPLE_BATCH);
   update(2,330000,base+58000);
   send(60000,REV1_SAMPLE_BATCH);send(64010,0);
   if(n==2)update(1,8000,base+64500);
   else e.dropped();
   send(65000,REV1_SAMPLE_BATCH);
   update(2,310000,base+120000);
   send(125000,REV1_SAMPLE_BATCH);send(128010,0);
   send(145000,REV1_SAMPLE_BATCH); // 25 ms escape on stalled input
   update(2,310000,base+181000);
   send(187000,REV1_SAMPLE_BATCH);send(192010,0);
   update(2,0,base+192100,REV1_UNAVAILABLE);
   send(192200,REV1_SAMPLE_BATCH);
   assert(msg.payload[4+12*(n-1)+2]==REV1_UNAVAILABLE);
   update(2,330000,base+246000);
   send(249000,REV1_SAMPLE_BATCH);
   subscribe(250000);send(250001,REV1_SAMPLE_BATCH);
   e.attach();send(250002,REV1_HELLO);subscribe(250003);send(250004,REV1_SAMPLE_BATCH);
   send(600000,REV1_SAMPLE_BATCH);
   assert(msg.payload[4+12*(n-1)+2]==REV1_STALE);
 }
 puts("PASS bounded repeat, loss, alarm changes, stale data, drop, attach, resubscribe and timer wrap");
 puts("PASS HELLO, grants, subscription, ACK, heartbeat, 20 Hz, alarm, expiry, corruption and reboot");
}
