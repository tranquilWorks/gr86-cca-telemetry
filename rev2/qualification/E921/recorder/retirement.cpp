// Appended to the exact worker adapter. Every producer uses the actual
// acquisition API. The worker and one producer synchronize through explicit
// test barriers instead of relying on a lucky host scheduler interleaving.
bool kind(const char* text) { return scenario.rfind(text,0)==0; }
bool has(const char* text) {return scenario.find(text)!=std::string::npos;}
bool isDetect(){return has("-cd");}
bool openNow(){return isDetect() && now()>=drop && now()<rise;}
std::mutex lock;
std::condition_variable changed;
bool waiting=false,released=false,awaitTimer=false;
thread_local bool watchRead=false,producing=false;
std::thread peer;
unsigned pos=0,stopAt=0;
uint32_t const seq0=UINT32_MAX-11;

void pauseOwner(){
  std::unique_lock<std::mutex> guard(lock);
  assert(!waiting);
  waiting=true;
  changed.notify_all();
  changed.wait(guard,[]{return released;});
}
void enter(void(*fn)()){
  peer=std::thread(fn);
  std::unique_lock<std::mutex> guard(lock);
  changed.wait(guard,[]{return waiting;});
}
void resume(){
  {std::lock_guard<std::mutex> guard(lock);released=true;changed.notify_all();}
  peer.join();
}

void onSend(){
  if(producing && pos++==stopAt)pauseOwner();
}
int onRead(int pin,int value){
  if(watchRead && pin==(isDetect()?board::sdDetectN:board::coreRailsGood)){
    assert(value==(isDetect()?HIGH:LOW));
    watchRead=false;
    pauseOwner();
  }
  return value;
}
void producer(){
  producing=true;
  if(has("-one")){
    twai_message_t can{};can.identifier=0x321;capture(can);
  }else if(has("-fd")){
    Can2Frame f{};f.id=0x318;f.flags=fdFormat|bitRateSwitch;f.dlc=15;f.size=64;
    Record group[7]{};
    unsigned n=can2Records(f,esp_timer_get_time(),1,false,group);assert(n==7);
    captureCan2Group(group,n);
  }else if(has("-oil")){
    oil::Calibration cal{};
    OilInputs inputs{};
    inputs.revision=7;inputs.calculated=esp_timer_get_time();
    captureOil(oilRecord(inputs.calculated,32,UINT16_MAX,123,0),cal,7,&inputs,.2f);
  }else{
    assert(has("-fix"));
    gps::RmcData rmc{};
    rmc.year=2026;rmc.month=12;rmc.day=21;rmc.has_date=true;
    const auto stamp=esp_timer_get_time();
    Record fix[3]{utcRecord(stamp,rmc,1),positionRecord(stamp,rmc,1),velocityRecord(stamp,rmc,1)};
    captureFix(fix);
  }
}
void pulse(){
  assert(!injected);
  injected=true;
  drop=now();
  rise=drop+(has("-held")?6000u:has("-480")?480u:has("-reseat")?250u:20u);
  edge();
}
void timerCheck(){
  if(awaitTimer){
    awaitTimer=false;
    // The file operation already returned. CPU time and pin state have
    // not advanced. Inject at the real latency call, after return.
    assert(media::valid());
    eventLog("timer-after-error");
    pulse();
  }
}
bool faultAt(const char* operation){
  const std::string op=operation;
  if(mountAttempts>1){
    if(mountAttempts==2 && op=="write" && kind("after-") && !has("-reseat") &&
       (has("-again")||has("-timeout"))){
      errno=has("-again")?EAGAIN:ETIMEDOUT;return true;
    }
    return false;
  }
  if(kind("send-")){
    if(op!="write")return false;
    enter(producer);
    if(has("-held") || has("-remount"))pulse();
    errno=has("-full")?ENOSPC:EIO;
    return true;
  }
  if(kind("pair-") && op=="close"){
    errno=has("-full")?ENOSPC:EIO;
    return true;
  }
  if(!has(("-"+op+"-").c_str()) || kind("observer-"))return false;
  assert(media::valid());
  eventLog("fault-at-boundary");
  if(kind("after-"))awaitTimer=true;
  else if(kind("during-"))pulse();
  else assert(kind("pair-"));
  errno=kind("pair-")||has("-timeout")?ETIMEDOUT:has("-again")?EAGAIN:has("-full")?ENOSPC:EIO;
  return true;
}

void observe(){
  if(kind("observer-") && now()==drop){
    assert(session==1);
    enter([](){watchRead=true;assert(!activeSession());});
  }
  if(waiting && !released){
    if(kind("send-") && !session)resume();
    if(kind("observer-") && activeSession()==2 && (!has("-sync") || activeMark().first)){
      resume();
      eventLog(media::valid()?"fresh-lease":"stale-inhibition");
    }
  }
  if(now()>6000)throw Finished{};
}

int main(int argc,char** argv){
  assert(argc==3);
  scenario=argv[1];
  stopAt=std::stoul(argv[2]);
  drop=kind("observer-")?2010:0;
  rise=drop?2090:0;
  recording::identify(0x123456,0xabcdef,5);
  sequence=seq0;
  recording::begin();
  assert(pgLoss && cdLoss && callback);
  try{callback(nullptr);return 2;}catch(const Finished&){}
  assert(!peer.joinable() && !awaitTimer);
  assert(waiting==(kind("send-") || kind("observer-")));
  assert(released==waiting);
  assert(!kind("after-") || injected);
  uint8_t h[32]{};
  storageStatus(h,42);
  const auto lost=rev1_get_u32(h+8);
  uint32_t report=0,space=0;
  uint8_t logging=0,mediaState=0;
  const bool wire=wireStatus(logging,mediaState,report,space);
  if(wire)assert(report==lost);
  storageHeartbeat();
  uint8_t body[20]{logging,mediaState};
  rev1_put_u32(body+8,report);
  rev1_put_u32(body+16,space);
  wired::State state{bootToken,0,wire?body:nullptr,nullptr,h};
  wired::Endpoint link(true);
  wired::Packet packet,reply;
  wired::Decoder decoder;
  Dash dash;
  link.attach();
  for(unsigned i=0;i<2;++i){
    assert(link.next(1000ULL*(now()+i),state,packet));
    wired::FrameView msg{};
    unsigned n=0;
    for(size_t j=0;j<packet.length;++j)n+=decoder.feed(packet.bytes[j],msg);
    assert(n==1 && msg.type==(i?0x30:REV1_HELLO) && !decoder.errors());
    assert(!dash.frame(msg,now()+i,reply));
  }
  assert(dash.losses==lost && dash.lossWarning==bool(lost));
  if(wire){
    uint8_t get[8]{};
    rev1_put_u16(get+4,REV1_GET_STATUS);
    link.command({REV1_COMMAND,REV1_FLAG_REQUEST_REPLY,0,0,get,8},state);
    assert(link.next(1000ULL*(now()+2),state,packet));
    wired::FrameView msg{};
    unsigned n=0;
    for(size_t j=0;j<packet.length;++j)n+=decoder.feed(packet.bytes[j],msg);
    assert(n==1 && msg.type==REV1_STATUS && !decoder.errors());
    assert(msg.length==20 && rev1_get_u32(msg.payload+8)==lost);
  }
  printf("FINAL,%u,%u,%u,%u,%u,%d,%u,%u,%u,%zu,%u,%u,%u,%u,%u\n",
         media::trips.load(),media::contacts.load(),mountAttempts,seatedRetries.load(),writeErrors.load(),
         lastMediaError.load(),sequence-seq0,recordsWritten.load(),lost,fifo.size(),unsigned(h[1]),
         unsigned(wire),unsigned(dash.lossWarning),activeMark().generation,unconfirmed.load());
}
