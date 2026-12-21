// This file is appended to the worker adapter by recovery.py. It uses the
// target producer, host transaction gate, wired endpoint and dash decoder.
#include "dash.h"
#include "endpoint.h"
namespace cca {
struct {unsigned count;} g_retainedBootRecord{42};
void publishVirtualCan(uint32_t id,const uint8_t* bytes,unsigned len,uint32_t){
  assert(id>=0x778 && id<=0x77c && len==8);
  printf("BLE,%u,",id);
  for(unsigned i=0;i<len;++i)printf("%02x",bytes[i]);
  printf("\n");
}
}
#include "heartbeat.inc" // Transcribed by the driver from the actual sketch.
Dash screen;
void present(uint32_t expected,bool latched,bool end) {
  uint8_t hb[32]{},status[20]{};
  uint32_t loss=0,free=0;
  storageStatus(hb,42);
  assert(wireStatus(status[0],status[1],loss,free));
  assert(status[0]==REV1_LOG_RECORDING && hb[1]==2);
  assert(loss==expected && rev1_get_u32(hb+8)==loss);
  rev1_put_u32(status+8,loss);
  rev1_put_u32(status+16,free);
  storageHeartbeat();
  wired::State state{bootToken,0,status,nullptr,hb};
  wired::Endpoint link(true);
  wired::Packet packet,reply;
  wired::Decoder receiver;
  auto emit=[&](uint32_t t,uint8_t kind) {
    wired::FrameView msg{};
    assert(link.next(1000ULL*t,state,packet));
    unsigned frames=0;
    for(size_t i=0;i<packet.length;++i)frames+=receiver.feed(packet.bytes[i],msg);
    assert(frames==1 && msg.type==kind && !receiver.errors());
    if(kind==REV1_STATUS)assert(rev1_get_u32(msg.payload+8)==expected);
    assert(!screen.frame(msg,t,reply));
  };
  link.attach();
  auto t=now();
  emit(t,REV1_HELLO);
  emit(t+1,0x30);
  assert(screen.lossWarning==latched && screen.losses==expected && screen.storage==2);
  uint8_t get[8]{};
  rev1_put_u16(get+4,REV1_GET_STATUS);
  link.command({REV1_COMMAND,REV1_FLAG_REQUEST_REPLY,0,0,get,8},state);
  emit(t+2,REV1_STATUS);
  if(!end)return;
  // Reconnect after expiry retains the warning even before a new beat.
  link.attach();
  emit(t+2500,REV1_HELLO);
  assert(screen.lossWarning==latched && screen.losses==expected && screen.storage==0);
  emit(t+2501,0x30);
  assert(screen.lossWarning==latched && screen.losses==expected && screen.storage==2);
  ++state.bootId;
  emit(t+3500,REV1_HELLO);
  assert(!screen.lossWarning && !screen.losses && !screen.storage);
}

bool kind(const char* prefix){return scenario.rfind(prefix,0)==0;}
bool isDetect(){return scenario=="gap-detect" || scenario.find("-bump")!=std::string::npos;}
bool openNow(){
  if(isDetect())return now()>=drop && now()<rise;
  if(scenario.find("-reseat")!=std::string::npos)return now()>=1750 && now()<2050;
  if(scenario=="bad-bounce")return now()>=1650 && now()<1668;
  return false;
}
void single(){twai_message_t can{};can.identifier=0x321;capture(can);}
void grouped(){
  Record group[7]{},fix[3]{};
  captureCan2Group(group,7);
  assert(!captureFix(fix));
  single();
}
void observe(){
  if((scenario.find("-reseat")!=std::string::npos && now()==1750) ||
     (scenario=="bad-bounce" && now()==1650)){
    cdLoss(nullptr);
    eventLog("contact");
  }
  if(kind("gap-") || scenario=="pre-mount"){
    if(now()==1999){
      assert(activeSession()==1 && attempts[0].sync);
      assert(!offlineAfterStart && !abandoned && !unconfirmed && !overflow);
      if(scenario=="gap-wrap")overflow=UINT32_MAX-7;
      if(scenario=="pre-mount")throw Finished{};
      present(overflow,overflow!=0,false);
    }
    if(now()>=2010 && now()<2090 && now()%10==5 && kind("gap-")){
      assert(!activeSession() && !activeMark().first);
      if(scenario!="gap-group")single();
      else if(now()==2015)grouped();
    }
    if(kind("gap-") && now()==2400){
      assert(activeSession()==2 && activeMark().generation==2 && !activeMark().first);
      assert(healthyUs.load()==attempts[0].sync);
    }
  }
  if((kind("dirty-") || scenario.find("-once")!=std::string::npos) &&
     activeSession()==2 && activeMark().first)throw Finished{};
  if(now()>3500)throw Finished{};
}
int main(int argc,char** argv){
  assert(argc==4);
  scenario=argv[1];drop=std::stoul(argv[2]);rise=std::stoul(argv[3]);
  recording::identify(0x123456,0xabcdef,5);
  recording::begin();
  assert(pgLoss && cdLoss && callback);
  if(scenario=="pre-mount"){
    grouped();
    uint8_t hb[32]{};
    storageStatus(hb,42);assert(!rev1_get_u32(hb+8));
  }
  if(scenario=="gap-wrap")sequence=UINT32_MAX-52;
  try{callback(nullptr);return 2;}catch(const Finished&){}
  auto mark=activeMark();
  if(kind("gap-") || scenario=="pre-mount"){
    const bool pre=scenario=="pre-mount", wrap=scenario=="gap-wrap";
    const uint32_t losses=pre?0:scenario=="gap-group"?11:8;
    assert(offlineAfterStart==losses && offline==(pre?11:losses));
    assert(!abandoned && !unconfirmed && !writeErrors);
    assert(media::contacts.load()==unsigned(isDetect()));
    assert(media::trips.load()==unsigned(!pre&&!isDetect()));
    assert(healthyUs==attempts[0].sync && activeSession()==(pre?1u:2u));
    assert(mark.generation==activeSession() && mark.first);
    if(scenario=="gap-extended"){
      assert(mark.first>UINT32_MAX && healthyUs==UINT32_MAX);
    }else{
      assert(healthyUs==1970000 && mark.first==attempts[pre?0:1].sync);
      if(!pre)assert(mark.first==3540000 && mark.first>healthyUs);
    }
    assert(recordsWritten==(pre?50u:100u));
    present(wrap?0:losses,!pre,true);
  }else if(kind("dirty-")){
    assert(!attempts[0].sync && unconfirmed==50 && !abandoned && !offline);
    assert(activeSession()==2 && mark.first==attempts[1].sync && healthyUs==mark.first);
    uint8_t h[32]{};
    storageStatus(h,42);assert(rev1_get_u32(h+8)==50);
  }else if(scenario=="timeout-once" || scenario=="again-once"){
    assert(lastMediaError==(scenario=="timeout-once"?ETIMEDOUT:EAGAIN));
    assert(seatedRetries==1 && writeErrors==1 && activeSession()==2 && mark.first);
    assert(mountAttempts==2 && slowerMountAttempts==1);
  }else if(scenario.find("-reseat")!=std::string::npos){
    assert(media::contacts.load()==1 && media::trips.load()==1);
    assert(lastMountClockKHz==20000 && mark.first && mark.generation);
    assert(writeErrors==1 && mountAttempts==(kind("bad")?3u:2u));
  }else{
    assert(!activeSession() && !mark.first && !mark.generation && !socketPower);
    assert(!hasSync && !healthyUs);
    assert(media::contacts.load()==unsigned(isDetect() || scenario=="bad-bounce"));
    if(isDetect()){
      assert(!media::trips.load() && lastMountClockKHz==10000);
      assert(interruptedInsertions.load()==unsigned(drop>=(kind("bad")?909u:1273u)));
    }
    if(kind("bad")){
      assert(mountFailures==2 && writeErrors==1 && mountAttempts==2 && slowerMountAttempts==1);
    }else if(kind("timeout") || kind("again")){
      assert(seatedRetries==1 && writeErrors==2 && mountAttempts==2 && slowerMountAttempts==1);
    }else{
      assert(writeErrors==1 && mountAttempts==1 && !seatedRetries);
      assert(lastMediaError==(kind("full")?ENOSPC:EIO));
    }
    assert(cardState==(kind("full")?REV1_SD_FULL:REV1_SD_IO_ERROR));
  }
  uint8_t h[32]{};
  storageStatus(h,42);
  if(mark.first)assert(h[1]==2);
  printf("SUMMARY,%u,%u,%u,%u,%u,%u,%u,%u,%llu,%u,%u,%u\n",
         media::trips.load(),media::contacts.load(),mountAttempts,slowerMountAttempts.load(),
         seatedRetries.load(),writeErrors.load(),healthyUs.load(),mark.generation,
         (unsigned long long)mark.first,offlineAfterStart,rev1_get_u32(h+8),unsigned(h[1]));
}
