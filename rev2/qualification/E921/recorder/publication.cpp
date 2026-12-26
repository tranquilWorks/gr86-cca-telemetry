// Compiled with the retirement adapter. The worker and sole producer run on
// separate host threads. The mutex is a host model of the target's markLock.
// A barrier, never a host delay, selects every order in publication.py.
namespace {
std::mutex publication, edgeCounter, barrier;
std::atomic<bool> occupied{false};
std::condition_variable changedState;
std::thread client;
thread_local bool clientSide=false, holdsPublication=false;
enum class Stage { idle, blocked, paused, resume, finished };
Stage stage=Stage::idle;
bool launched=false, sawContention=false, forced=false;

unsigned generationUnderTest(){ return stopAt/10; }
unsigned position(){ return stopAt%10; }

void notify(Stage value){
  std::lock_guard<std::mutex> locked(barrier);
  stage=value;
  changedState.notify_all();
}

void dispatch(){
  assert(clientSide && !holdsPublication);
  if(has("-eight")){
    for(unsigned i=0;i<8;++i){
      twai_message_t frame{};
      frame.identifier=0x321;frame.data_length_code=1;frame.data[0]=i;
      capture(frame);
    }
  }else producer();
}

void runClient(){
  clientSide=true;
  if(has("-admit"))dispatch();
  if(position()<=3 && !has("-quiet"))pulse();
  dispatch();
  notify(Stage::finished);
}

void finishClient(){
  if(!client.joinable())return;
  assert(!holdsPublication);
  {
    std::lock_guard<std::mutex> locked(barrier);
    if(stage==Stage::paused){
      stage=Stage::resume;
      changedState.notify_all();
    }
  }
  client.join();
  assert(stage==Stage::finished);
}

void startClient(){
  assert(!launched && !client.joinable());
  launched=true;
  client=std::thread(runClient);
  std::unique_lock<std::mutex> locked(barrier);
  changedState.wait(locked,[]{return stage!=Stage::idle;});
  if(stage==Stage::blocked){
    assert(holdsPublication && position()==1 && generationUnderTest()==1);
    sawContention=true;
  }else if(stage==Stage::paused){
    assert(position()>=6);
  }else{
    assert(stage==Stage::finished);
    locked.unlock();
    client.join();
  }
}
}

void fakeEnter(int* lockAddress){
  if(lockAddress==&markLock){
    assert(!holdsPublication);
    // The harness holds the producer here only for an actual cross-core
    // conflict between these exact two stores. No optimistic sleeps.
    if(clientSide && occupied.load())notify(Stage::blocked);
    publication.lock();
    occupied.store(true);
    holdsPublication=true;
  }else{
    assert(lockAddress==&media::edgeLock);
    edgeCounter.lock();
  }
}

void fakeExit(int* lockAddress){
  if(lockAddress==&markLock){
    assert(holdsPublication);
    holdsPublication=false;
    occupied.store(false);
    publication.unlock();
  }else{
    assert(lockAddress==&media::edgeLock);
    edgeCounter.unlock();
  }
}

void pauseClient(unsigned where){
  if(!clientSide || position()!=where)return;
  assert(!holdsPublication);
  std::unique_lock<std::mutex> locked(barrier);
  if(stage!=Stage::idle)return;
  stage=Stage::paused;
  changedState.notify_all();
  changedState.wait(locked,[]{return stage==Stage::resume;});
}

void workerPoint(unsigned point,unsigned generation){
  if(generation==generationUnderTest()+1 && point==3 && position()==7)
    finishClient();  // a complete remount while the old ticket is held
  if(generation!=generationUnderTest())return;
  const auto pick=position();
  if(point==pick || (point==0 && pick==6) || (point==3 && pick>=7))
    startClient();
  if(point==3){
    if(pick==6 && !has("-quiet"))pulse();
    if(pick==7 || pick==8)pulse();
    else finishClient();
  }
  if(point==5 && pick==8)finishClient();
}

void priorEdge(){
  // For the second publication first sync a completely healthy family.
  // For the two retirement probes, start retirement only after data sync.
  if(!forced && generationUnderTest()==2 && activeMark().first){
    assert(session.load()==1 && !injected);
    forced=true;
    drop=now();rise=drop+20;
    edge();
  }
  if((position()==4 || position()==5) && session.load()==generationUnderTest() &&
     !injected && activeMark().first)pulse();
}

void checkProbe(){
  assert(launched && !client.joinable() && stage==Stage::finished);
  assert(forced==(generationUnderTest()==2));
  assert(injected!=has("-quiet"));
  assert(sawContention==(publicationFixed && generationUnderTest()==1 && position()==1));
  assert(!holdsPublication && !submitting.load() && activeMark().first);
  assert(media::valid() && !writeErrors && !unconfirmed && !overflow && !fifo.size());
  printf("PROBE,%u,%u,%u,%u,%u\n",offline,offlineAfterStart,abandoned.load(),
         unsigned(sawContention),unsigned(activeMark().first));
}
