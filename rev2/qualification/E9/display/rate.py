"""Exercise the actual UART service against a changing 50 Hz source."""
from pathlib import Path
import argparse
import subprocess
import tempfile


def compile_probe(path, program, inputs, includes):
    source = path.with_suffix(".cpp")
    source.write_text(program)
    subprocess.run(
        ["c++", "-std=c++17", "-DTEST_DASH", *["-I" + str(d) for d in includes],
         source, *inputs, "-o", path], check=True)


def run(e9, tmp):
    fw = e9 / "firmware-source/firmware/rev1"
    src = fw / "cca_telemetry/src"
    protocol = src / "protocol"
    includes = [protocol, fw / "tests", e9 / "display/dash"]
    # Compile the release's actual display service and receive windows with
    # an ideal half-duplex UART. Assume a pre-negotiated subscription, 40 us
    # per byte, no unsolicited bytes, and no CPU cost for any send or receive.
    # Repeated polls still reserve the full receive window. Count initiated
    # sample batches after a 1 s warm-up. Seed loop timing for repeatability.
    ports = (protocol / "ports.cpp").read_text()
    globals_ = ports[ports.index("Endpoint usb("):ports.index("constexpr uart_port_t port")]
    service = ports[ports.index("void receiveWindow("):ports.index("\n}\n\nuint64_t bootIdentity")]
    rate_program = r"""
int testPeriod=50;

#include "endpoint.h"
#include "live.h"
#include "dash.h"
#include <algorithm>
#include <atomic>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <cassert>
#include <random>
#include <vector>
using namespace wired;
constexpr int ESP_OK=0,port=0;

""" + globals_ + r"""
uint64_t T,busy;
int uart_wait_tx_done(int,int){return T>=busy?0:1;}
void uart_flush_input(int){}
int uart_read_bytes(int,unsigned char *,size_t,int){return 0;}
Decoder decoder;
std::vector<uint64_t> batches; std::vector<int32_t> pressures;
int uart_write_bytes(int,unsigned char*data,size_t n){
 busy=T+n*40;
 FrameView msg{};
 for(size_t i=0;i<n;i++)if(decoder.feed(data[i],msg)&&msg.type==REV1_SAMPLE_BATCH){
   assert(rev1_get_u16(msg.payload)==6);
   assert(rev1_get_u16(msg.payload+4)==REV1_CH_OIL_PRESSURE);
   assert(msg.payload[6]==REV1_VALID);
   pressures.push_back(rev1_get_i32(msg.payload+8));
   batches.push_back(busy);
 }
 return n;
}

""" + service + r"""
int main(int argc, char**argv){
 assert(argc==4);testPeriod=atoi(argv[3]);printf("period %d: ",testPeriod);
 int base=atoi(argv[1]),jitter=atoi(argv[2]); std::mt19937 prng(878);
 Dash screen; Packet packet{},resp{}; Decoder d{},recv{}; FrameView msg{},reply{};
 uint8_t status[32]={1,2},lap[28]={};State state{123,0,nullptr,lap,status};
 display.attach();rsReady=true;announced=true;nextPoll=50000;
 assert(display.next(0,state,packet));
 for(size_t i=0;i<packet.length;i++) if(d.feed(packet.bytes[i],msg)) screen.frame(msg,0,resp);
 assert(display.poll(++pollId,0,packet));
 for(size_t i=0;i<packet.length;i++)if(d.feed(packet.bytes[i],msg)) assert(screen.frame(msg,0,resp));
 for(size_t i=0;i<resp.length;i++)if(recv.feed(resp.bytes[i],reply))display.command(reply,state);
 assert(display.replyPending());
 for(T=1000;T<61000000;T+=base+prng()%(jitter+1)){
   // Synthetic pressure updated every 20 ms, 1 psi step, 1..100 psi
   const uint64_t src=T/20000;
   update(REV1_CH_OIL_PRESSURE, (src%100+1)*6895, std::max<uint64_t>(1,src*20000));
   displayService(T,state);
 }
 assert(batches.size()>1 && batches.front()<1000000);
 int count=0,maxgap=0;
 for(size_t i=1;i<batches.size();i++)if(batches[i]>=1000000){
   count++;maxgap=std::max(maxgap,int(batches[i]-batches[i-1]));
 }
 printf("%s  %d-%d us service, %d batches in 60 s, %.4f Hz, max gap %d us\n",
        count<1200?"OBSERVED":"AT TARGET",base,base+jitter,count,count/60.,maxgap); int worst=9999,best=0;
 for(int phase=0; phase<40000; phase+=100){
   int changes=0;auto previous=std::upper_bound(batches.begin(),batches.end(),960000+phase);
   for(unsigned render=1000000+phase;render<61000000;render+=40000){
     auto last=std::upper_bound(batches.begin(),batches.end(),render);
     if(last!=previous && pressures[(last-batches.begin())-1]!=pressures[(previous-batches.begin())-1])changes++;
     previous=last;
   }
   worst=std::min(worst,changes);best=std::max(best,changes);
 }
 if(testPeriod==35) assert(worst>=1200 && count>=1200);
 if(testPeriod==50 && base==5050) assert(best<1200);
 printf("40 ms ideal renderer, distinct pressure updates in 60 s across 400 phase choices: %d-%d, %.3f-%.3f Hz\n",worst,best,worst/60.,best/60.);

}
"""
    dash = (e9/"display/dash/dash.h").read_text()
    assert dash.count("rev1_put_u16(msg+8,35)") == 1
    (tmp/"dash.h").write_text(dash.replace("rev1_put_u16(msg+8,35)", "rev1_put_u16(msg+8,testPeriod)"))
    compile_probe(tmp / "rate", rate_program,
                  [protocol / name for name in ("endpoint.cpp", "live.cpp", "frame.cpp")], includes)
    for period in (50,35):
        for a,b in [(1000,1000),(950,1050),(1000,1300),(3000,3000),(5050,5050),(1000,5050)]:
            subprocess.run([tmp / "rate",str(a),str(b-a),str(period)],check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("E9",type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        run(args.E9.resolve(),Path(d))
