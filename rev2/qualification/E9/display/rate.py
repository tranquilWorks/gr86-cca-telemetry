"""Exercise the actual UART service against a changing 50 Hz source."""
from pathlib import Path
import argparse
import subprocess
import tempfile


def compile_probe(path, program, inputs, includes):
    source = path.with_suffix(".cpp")
    source.write_text(program)
    subprocess.run(
        ["c++", "-O3", "-std=c++17", "-DTEST_DASH", *["-I" + str(d) for d in includes],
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
uint64_t T,busy,busUs;
int uart_wait_tx_done(int,int){return T>=busy?0:1;}
void uart_flush_input(int){}
int uart_read_bytes(int,unsigned char *,size_t,int){return 0;}
Decoder decoder;
std::vector<uint64_t> batches,sources; std::vector<int32_t> pressures;
int uart_write_bytes(int,unsigned char*data,size_t n){
 assert(T>=busy);busUs+=n*40;busy=T+n*40;
 FrameView msg{};
 for(size_t i=0;i<n;i++)if(decoder.feed(data[i],msg)&&msg.type==REV1_SAMPLE_BATCH){
   assert(rev1_get_u16(msg.payload)==6);
   assert(rev1_get_u16(msg.payload+4)==REV1_CH_OIL_PRESSURE);
   assert(msg.payload[6]==REV1_VALID);
   pressures.push_back(rev1_get_i32(msg.payload+8));
   batches.push_back(busy); sources.push_back(T-rev1_get_u32(msg.payload+12));
 }
 return n;
}

""" + service + r"""
int main(int argc, char**argv){
 assert(argc==4 || argc==5);testPeriod=atoi(argv[3]);printf("period %d: ",testPeriod);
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
 const unsigned stall=argc==5 ? atoi(argv[4]) : 0;
 uint64_t stallAt=100000;
 for(T=1000;T<61000000;T+=base+prng()%(jitter+1)){
   // Synthetic pressure updated every 20 ms, 1 psi step, 1..100 psi
   const uint64_t src=T/20000;
   update(REV1_CH_OIL_PRESSURE, (src%100+1)*6895, std::max<uint64_t>(1,src*20000));
   if(stall && T>=stallAt){
     T+=stall;stallAt+=100000; // periodic CPU blackout, source resumes on next tick
     if(T>=61000000)break;
     const auto delayed=T/20000;
     update(REV1_CH_OIL_PRESSURE,(delayed%100+1)*6895,delayed*20000);
     status[1]=2+(delayed/5)%2; // force an additional storage state packet
   }
   displayService(T,state);
 }
 assert(batches.size()>1 && batches.front()<1000000);
 assert(busUs<61000000ULL*55/100);
 printf("\nLOAD %u %llu\n",stall,(unsigned long long)busUs);
 int count=0,maxgap=0,duplicates=0,wire_bins[60]={};
 for(size_t i=1;i<batches.size();i++)if(batches[i]>=1000000){
   if(sources[i]==sources[i-1])duplicates++;
   if(batches[i]<61000000 && pressures[i]!=pressures[i-1]) wire_bins[batches[i]/1000000-1]++;
   count++;maxgap=std::max(maxgap,int(batches[i]-batches[i-1]));
 }
 printf("%s  %d-%d us service, %d batches in 60 s, %.4f Hz, max gap %d us\n",
        count<1200?"OBSERVED":"AT TARGET",base,base+jitter,count,count/60.,maxgap); int worst=9999,best=0;
 int low=100,wphase=-1,wsec=-1,below=0;for(int phase=0; phase<40000; phase+=100){
   int bins[60]={};int changes=0;auto previous=std::upper_bound(batches.begin(),batches.end(),960000+phase);
   for(unsigned render=1000000+phase;render<61000000;render+=40000){
     auto last=std::upper_bound(batches.begin(),batches.end(),render);
     if(last!=previous && pressures[(last-batches.begin())-1]!=pressures[(previous-batches.begin())-1] && *(last-1)>=1000000) {changes++; bins[render/1000000-1]++;}
     previous=last;
   }

   for(int i=0;i<60;++i){
     if(bins[i]<low){low=bins[i];wphase=phase;wsec=i;}
     if(bins[i]<20)below++;
   }
   worst=std::min(worst,changes);best=std::max(best,changes);
 }
 printf("TEST %d %d %d %d %d %d %d %d %d %d\n",base,base+jitter,duplicates,low,wphase,wsec,below,worst,best,*std::min_element(wire_bins,wire_bins+60));
 if(testPeriod==32 && base==4970){
    for(size_t i=0;i<batches.size();i++)
      printf("WIRE %llu %zu %d %llu\n",(unsigned long long)batches[i],i,pressures[i],(unsigned long long)sources[i]);
 }
 if(testPeriod==50 && base==5050) assert(best<1200);
 printf("40 ms ideal renderer, distinct pressure updates in 60 s across 400 phase choices: %d-%d, %.3f-%.3f Hz\n",worst,best,worst/60.,best/60.);

}
"""
    dash = (e9/"display/dash/dash.h").read_text()
    assert dash.count("rev1_put_u16(msg+8,32)") == 1
    (tmp/"dash.h").write_text(dash.replace("rev1_put_u16(msg+8,32)", "rev1_put_u16(msg+8,testPeriod)"))
    compile_probe(tmp / "rate", rate_program,
                  [protocol / name for name in ("endpoint.cpp", "live.cpp", "frame.cpp")], includes)
    import sys,csv,bisect
    sys.path.insert(0,str(e9/'bench/first-article'))
    from inspect_run import display_acceptance,D
    scenarios=[(1000,1000),(950,1050),(1000,1300),(3000,3000),(5050,5050),(1000,5050)]
    grid=[(i,i) for i in range(3600,5050,10)]
    data=[]
    for period in (50,32):
        for a,b in scenarios+(grid if period==32 else []):
            output=subprocess.check_output([tmp/"rate",str(a),str(b-a),str(period)],text=True)
            stats,=[list(map(int,row.split()[1:])) for row in output.splitlines() if row.startswith("TEST ")]
            data.append([period,*stats])
            if period==32:
                assert not stats[2] and stats[3]>=20 and stats[-1]>=20 and stats[6]==0,stats
                if a==4970:
                    wire=[dict(zip(('t_us','id','pressure_Pa','source_us'),row.split()[1:]))
                          for row in output.splitlines() if row.startswith('WIRE ')]
                    timeline=[int(r['t_us']) for r in wire]
                    frames=[]
                    for t in range(960050,61040000,40000):
                        r=wire[bisect.bisect_right(timeline,t-8)-1]
                        frames.append(dict(frame=len(frames),id=r['id'],glyph_psi=format(int(r['pressure_Pa'])/6894.757,'.1f'),t_us=t))
                    # Blind first pass obtains summaries. Reapply the inspector with
                    # those declarations, using the same samples as the bench path.
                    inputs=dict(window_us=[1000000,61000000],concurrent_load=True,time_error_us=4)
                    summary={}
                    display_acceptance(wire,frames,summary,inputs,derive=True)
                    result=display_acceptance(wire,frames,summary,inputs)
                    print('PASS 4970 us UART replay through A06',result)
    for stall in (3000,6000,50000):
        output=subprocess.check_output([tmp/'rate','1000','0','32',str(stall)],text=True)
        stats,=[list(map(int,row.split()[1:])) for row in output.splitlines() if row.startswith('TEST ')]
        occupied,=[int(row.split()[2]) for row in output.splitlines() if row.startswith('LOAD ')]
        print('CPU hold us per 100 ms',stall,'with storage changes, logger UART occupied %',round(occupied/610000,3),
              'minimum wire and visible',stats[-1],stats[3],'repeats',stats[2])
        if stall<50000:assert not stats[2] and stats[3]>=20 and stats[-1]>=20
        else:assert stats[3]<20  # excessive stalls must be distinguishable
    with (e9/'checks/234/display.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('period_ms min_service_us max_service_us repeats visible_min worst_phase_us worst_second sub20_bins min_changes max_changes wire_min'.split())
        w.writerows(data)
    print('PASS 145 intervals + 6 fixed and jitter controls x 400 phases x 60 s, minimum visible',
          min(r[4] for r in data if r[0]==32),'wire',min(r[-1] for r in data if r[0]==32),'no repeats. Retained six 50 ms controls.')

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("E9",type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        run(args.E9.resolve(),Path(d))
