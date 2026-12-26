// Run the production worker and its actual timing helpers. A timed GPIO
// observation is snapshotted before descheduling. Its return can be stale.
unsigned width, offset, pauseMs, dwell, delayed;
enum Point {pin_return, timer_read, timer_after_pin};
unsigned point;
bool scheduled,sampled;

bool terminal() {
  return kind("io") || kind("full") || kind("bad") || kind("again") || kind("timeout");
}

void suspendAt(bool timer) {
  if(delayed || !pauseMs || !scheduled || timer!=(point!=pin_return)) return;
  if(point==timer_after_pin && !sampled) return;
  const auto start=terminal()?drop:0u;
  if(now()!=start+offset) return;
  delayed=now()+pauseMs;
  tick(pauseMs);
}

int samplePin(int pin, int observed){
  if(pin!=board::sdDetectN) return observed;
  if(terminal() && !scheduled && !socketPower &&
     writeErrors.load()==(kind("again")||kind("timeout")?2u:1u)) {
    scheduled=true;
    // The terminal loop polls every 100 ms. Open on that poll.
    drop=now()+100;
    rise=drop+width;
  }
  if(scheduled && now()==drop+offset && observed==HIGH)sampled=true;
  suspendAt(false);
  return observed;
}

void timerEdge(){suspendAt(true);}

int main(int argc,char** argv){
  assert(argc==7);
  scenario=argv[1];
  width=std::stoul(argv[2]);
  offset=std::stoul(argv[3]);
  pauseMs=std::stoul(argv[4]);
  dwell=std::stoul(argv[5]);
  point=std::stoul(argv[6]);
  recording::identify(0x123456,0xabcdef,5);
  drop=rise=6000;
  recording::begin();
  assert(pgLoss && cdLoss && callback);
  bool result=false;
  if(terminal()){
    try{callback(nullptr);return 2;}catch(const Finished&){}
    assert(scheduled);
    result=activeSession()!=0;
  }else{
    scheduled=true;
    if(dwell){
      if(width) {
        drop=offset+1;
        rise=drop+width;
      }
      media::startDwell();
      result=contactStaysClosed(dwell);
    }else{
      drop=0;
      rise=width;
      edge();
      result=removalConfirmed();
    }
  }
  printf("CHECK,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",
    drop,rise,delayed,now(),media::trips.load(),media::contacts.load(),
    mountAttempts,seatedRetries.load(),writeErrors.load(),unsigned(lastMediaError.load()),
    unsigned(cardState.load()),unsigned(result));
  return 0;
}
