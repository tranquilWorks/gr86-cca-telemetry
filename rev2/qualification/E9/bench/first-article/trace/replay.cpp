// Host-only stimuli. Uses exactly the BOX capture and serializer.
#include "recorder.h"
#include <cassert>
#include <cstdio>
#include <iostream>
#include <string>
#include <vector>

std::vector<uint8_t> unhex(const std::string& s) {
  std::vector<uint8_t> b;
  assert(s.size()%2==0);
  for(size_t i=0;i<s.size();i+=2)b.push_back(uint8_t(std::stoul(s.substr(i,2),nullptr,16)));
  return b;
}

int main() {
  std::string key,elf;
  uint64_t device;
  bench::Capture capture;
  std::vector<bench::Record> buffer(16384);
  if(!(std::cin >> key >> elf >> device >> capture.span))return 2;
  assert(key.size()==64 && elf.size()==64);
  capture.initialize(buffer.data(),buffer.size(),device,unhex(key).data(),unhex(elf).data());
  wired::Decoder decoder;
  Dash dash;
  uint64_t call;
  uint32_t late,service,begin,end;
  std::string data,answer;
  while(std::cin >> call >> late >> service >> begin >> end >> data >> answer) {
    assert(!capture.complete);
    wired::FrameView frame{};
    int n=0;
    for(auto b:unhex(data))n+=decoder.feed(b,frame);
    assert(n==1 && !decoder.errors());
    wired::Packet response{};
    const uint32_t loop=uint32_t(call)-service;
    const uint32_t now=uint32_t(call/1000);
    bool reply=bench::Capture::deliver(dash,frame,response,call,now,loop,late);
    assert(reply==(answer!="-"));
    if(reply) {
      auto bytes=unhex(answer);
      assert(bytes.size()==response.length && !std::memcmp(bytes.data(),response.bytes,response.length));
    }
    uint32_t clock=uint32_t(call);
    capture.save(frame,dash,call,now,loop,late,reply,begin,end,[&](){return clock+=2;});
  }
  assert(capture.complete && !capture.header.overflow);
  capture.dump([](const uint8_t* p,size_t n){if(std::fwrite(p,1,n,stdout)!=n)std::abort();});
}
