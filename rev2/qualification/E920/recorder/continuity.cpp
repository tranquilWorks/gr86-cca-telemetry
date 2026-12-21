// Woven into the GPIO worker adapter. The source task runs independently on
// every simulated millisecond, including during the socket's entire off time.
bool kind(const char* prefix){return scenario.rfind(prefix,0)==0;}
bool isDetect(){return kind("cd");}
bool openNow(){return isDetect() && now()>=drop && now()<rise;}
constexpr uint32_t baseSequence=UINT32_MAX-63;
unsigned entered=0,before=0,singleCount=0,groups=0;
uint64_t wallZero=0;

void submit(bool group){
  if(!group){
    twai_message_t can{};
    can.identifier=0x321;can.data_length_code=2;
    can.data[0]=now()&255;can.data[1]=now()>>8;
    capture(can);
    ++singleCount;
  }else{
    Can2Frame frame{};
    frame.id=0x318;frame.flags=fdFormat|bitRateSwitch;frame.dlc=15;frame.size=64;
    frame.controllerUs=uint32_t(esp_timer_get_time());
    for(unsigned i=0;i<64;++i)frame.data[i]=i;
    Record encoded[7];
    unsigned n=can2Records(frame,esp_timer_get_time(),1,false,encoded);
    assert(n==7);
    captureCan2Group(encoded,n);
    ++groups;
  }
  if(admissionStarted.load())entered+=group?7:1;
  else before+=group?7:1;
}

void observe(){
  assert(uint64_t(esp_timer_get_time())==wallZero+1000ULL*now());
  assert(millis()==uint32_t(esp_timer_get_time()/1000));
  assert(now()<drop+4000);
  if(now()>=680 && now()<=drop+650){
    if(now()%2==0)submit(false);
    if(now()%25==1)submit(true);
    // Force a real full queue. The seventh fragment must never be admitted
    // without the first six. Never insert an artificial stale object.
    if(now()==757 && scenario.find("burst")!=std::string::npos){
      for(unsigned i=0;i<306;++i)submit(false);
      submit(true);
    }
  }
  if(now()>=drop && now()<rise){
    assert(!activeSession() && !activeMark().first);
    assert(!media::valid());
  }
  if(activeSession()==2 && activeMark().first && fifo.empty())throw Finished{};
}

int main(int argc,char** argv){
  assert(argc==4);
  scenario=argv[1];drop=std::stoul(argv[2]);rise=drop+std::stoul(argv[3]);
  const bool milliseconds=scenario.find("-ms")!=std::string::npos;
  wallZero=(milliseconds?1000ULL:1ULL)*(UINT64_C(1)<<32)-1000ULL*drop;
  started=clockMs=uint32_t(wallZero/1000);
  sequence=baseSequence;
  recording::identify(0x123456,0xabcdef,5);
  recording::begin();
  assert(pgLoss && cdLoss && callback);
  try{callback(nullptr);return 2;}catch(const Finished&){}
  const auto mark=activeMark();
  assert(mark.generation==2 && mark.first>UINT32_MAX && session==2 && !writeErrors);
  assert(media::contacts.load()==unsigned(isDetect()) && media::trips.load()==unsigned(!isDetect()));
  assert(healthyUs==(attempts[0].sync.load()?attempts[0].sync.load():attempts[1].sync.load()));
  assert(attempts[1].sync==UINT32_MAX && (attempts[0].sync!=0)==(confirmed[1]>0));
  assert(mountAttempts==2 && confirmed[2]>0 && mark.first>=wallZero+1000ULL*rise);
  assert((!milliseconds || uint32_t(millis())<started) && sequence<baseSequence);
  assert(entered+before==singleCount+7*groups && entered+before==uint32_t(sequence-baseSequence));
  assert(offline==before+offlineAfterStart);
  assert(!awaitingSync && fifo.empty() && recordsWritten==confirmed[1]+confirmed[2]+unconfirmed);
  const uint32_t actual=entered-confirmed[1]-confirmed[2];
  assert(actual>0 && actual<=entered && actual==offlineAfterStart+abandoned+overflow+unconfirmed);
  present(actual,true,true);
  printf("COVER,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%llu,%u\n",
    singleCount,groups,before,entered,confirmed[1],confirmed[2],offlineAfterStart,
    overflow,abandoned.load(),unconfirmed.load(),actual,healthyUs.load(),
    (unsigned long long)mark.first,unsigned((mark.first-wallZero)/1000-rise));
}
