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
#include "../../pidmaps/gr86_2022.h"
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
uint64_t T,busy,busUs,rxReady,replyUs;
Dash connected;
Packet pending{};
bool loaded=false,rejoined=false;
unsigned minGuard=12000;

int uart_wait_tx_done(int,int){return T>=busy?0:1;}
void uart_flush_input(int){}
int uart_read_bytes(int,unsigned char *dest,size_t size,int){
 if(!pending.length || T<rxReady)return 0;
 unsigned n=pending.length;
 assert(n<=size);
 std::memcpy(dest,pending.bytes,n);pending.length=0;return n;
}
Decoder decoder;
std::vector<uint64_t> batches,sources; std::vector<int32_t> pressures;
int uart_write_bytes(int,unsigned char*data,size_t n){
 assert(T>=busy);busUs+=n*40;busy=T+n*40;
 FrameView msg{};
 for(size_t i=0;i<n;i++)if(decoder.feed(data[i],msg)){
   if(loaded){
     if(!rejoined && T>=31000000 && msg.type==REV1_HELLO){
       connected=Dash{};rejoined=true;
     }
     Packet response{};
     if(connected.frame(msg,busy/1000,response,1500)){
       unsigned grant=rev1_get_u32(msg.payload+8);
       unsigned duration=response.length*40;
       assert(!pending.length && 1500+240+duration+400<grant);
       pending=response;rxReady=busy+1500+240+duration;
       replyUs+=duration;
       minGuard=std::min({minGuard,240u-8,grant-1500-240-duration-8});
     }
   }
   if(msg.type!=REV1_SAMPLE_BATCH)continue;
   assert(rev1_get_u16(msg.payload)==6);
   assert(rev1_get_u16(msg.payload+4)==REV1_CH_OIL_PRESSURE);
   assert(msg.payload[6]==REV1_VALID && msg.payload[7]==0);
   pressures.push_back(rev1_get_i32(msg.payload+8));
   batches.push_back(busy); sources.push_back(T-rev1_get_u32(msg.payload+12));
 }
 return n;
}

""" + service + r"""
int main(int argc, char**argv){
 assert(argc==10);
 const unsigned period=atoi(argv[5]),late=atoi(argv[6]),every=atoi(argv[7]),age=atoi(argv[8]);
 const bool changing=atoi(argv[9]);testPeriod=atoi(argv[3]);printf("period %d: ",testPeriod);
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
 const unsigned stall=atoi(argv[4]);
 loaded=age!=0;
 uint64_t stallAt=100000;
 for(T=1000;T<61000000;T+=base+prng()%(jitter+1)){
   // Synthetic pressure updated every 20 ms, 1 psi step, 1..100 psi
   const uint64_t src=T/20000;
   if(changing && T>=10000){
     const uint16_t rpm=2500+(T/10000)%500;
     const uint8_t can[8]={0,0,uint8_t(rpm),uint8_t(rpm>>8)};
     pidmaps::observeVehicleFrame(&pidmaps::GR86_2022,true,0x040,false,false,can,8,T/10000*10000);
     rev1_put_u32(lap+4,T/250000);
   }
   update(REV1_CH_OIL_PRESSURE, (src%100+1)*6895, src ? src*20000-age : 1);
   if(stall && T>=stallAt){
     T+=stall;stallAt+=100000; // periodic CPU blackout, source resumes on next tick
     if(T>=61000000)break;
     const auto delayed=T/20000;
     update(REV1_CH_OIL_PRESSURE,(delayed%100+1)*6895,delayed*20000-age);
     status[1]=2+(delayed/5)%2; // force an additional storage state packet
   }
   displayService(T,state);
 }
 assert(batches.size()>1 && batches.front()<1000000);
 assert(busUs+replyUs<61000000ULL*55/100);
 if(loaded)assert(rejoined && connected.joined && minGuard>=200 && replyUs>0);
 printf("\nLINK %llu %u %d\n",(unsigned long long)replyUs,loaded?minGuard:0,int(rejoined));
 printf("\nLOAD %u %llu\n",stall,(unsigned long long)busUs);
 int count=0,maxgap=0,duplicates=0,wire_bins[60]={};
 for(size_t i=1;i<batches.size();i++)if(batches[i]>=1000000 && batches[i]<61000000){
   if(sources[i]==sources[i-1])duplicates++;
   if(batches[i]<61000000 && pressures[i]!=pressures[i-1]) wire_bins[batches[i]/1000000-1]++;
   count++;maxgap=std::max(maxgap,int(batches[i]-batches[i-1]));
 }
 printf("%s  %d-%d us service, %d batches in 60 s, %.4f Hz, max gap %d us\n",
        count<1200?"OBSERVED":"AT TARGET",base,base+jitter,count,count/60.,maxgap); int worst=9999,best=0;
 unsigned gap=0,latency=0;
 int low=100,wphase=-1,wsec=-1,below=0;
 auto wake=[&](unsigned t){return t+((t/period)%every==0?late:0);};
 for(unsigned phase=0;phase<period;phase+=100){
   int bins[60]={};int changes=0;
   unsigned first=1000000+phase;
   if(wake(first-period)>=1000000)first-=period;
   auto previous=std::upper_bound(batches.begin(),batches.end(),wake(first-period));
   unsigned prior=1000000;
   for(unsigned nominal=first;wake(nominal)<61000000;nominal+=period){
     const unsigned render=wake(nominal);
     auto last=std::upper_bound(previous,batches.end(),render);
     size_t i=last-batches.begin()-1;
     if(last!=previous && pressures[i]!=pressures[(previous-batches.begin())-1] && batches[i]>=1000000) {
       changes++;bins[render/1000000-1]++;
       gap=std::max(gap,render-prior+8);prior=render;
       latency=std::max(latency,unsigned(render-sources[i]+8));
     }
     previous=last;
   }
   gap=std::max(gap,61000000-prior+8);
   for(int i=0;i<60;++i){
     if(bins[i]<low){low=bins[i];wphase=phase;wsec=i;}
     if(bins[i]<20)below++;
   }
   worst=std::min(worst,changes);best=std::max(best,changes);
 }
 printf("BOUND %u %u\n",gap,latency);
 printf("TEST %d %d %d %d %d %d %d %d %d %d\n",base,base+jitter,duplicates,low,wphase,wsec,below,worst,best,*std::min_element(wire_bins,wire_bins+60));
 if(testPeriod==32 && base==4970){
    for(size_t i=0;i<batches.size();i++)
      printf("WIRE %llu %zu %d %llu\n",(unsigned long long)batches[i],i,pressures[i],(unsigned long long)sources[i]);
 }
 if(period==40000 && testPeriod==50 && base==5050) assert(best<1200);
 printf("distinct pressure updates in 60 s: %d-%d, %.3f-%.3f Hz\n",worst,best,worst/60.,best/60.);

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
    evidence=e9/'checks/82e'
    sketch=(e9/'display/dash/dash.ino').read_text()
    assert all(x in sketch for x in ('pdMS_TO_TICKS(30)','delayMicroseconds(240)','response.length*40+400','late>1500'))
    def test(a,b,sub=32,hold=0,period=30000,late=0,every=2,age=0,rpm=0,negative=False):
        args=[a,b-a,sub,hold,period,late,every,age,rpm]
        out=subprocess.check_output([tmp/'rate',*map(str,args)],text=True)
        def line(label):
            row,=[list(map(int,s.split()[1:])) for s in out.splitlines() if s.startswith(label+' ')]
            return row
        stats=line('TEST')
        gap,latency=line('BOUND')
        data.append([*args,*stats[2:],gap,latency,line('LOAD')[1],*line('LINK')])
        ok=stats[3]>=20 and stats[-1]>=20 and stats[6]==0 and stats[7]>=1200 and max(latency,gap)<=250000
        if sub==32:assert ok!=negative,data[-1]
        return out
    for a,b in scenarios:test(a,b,50,period=40000)
    for a,b in scenarios+grid:test(a,b)
    test(5040,5040,period=40000,late=1000,negative=True)
    assert data[-1][10:14]==[19,39000,11,2]
    print('REJECT original 40 ms alternate wake',data[-1])
    for tick in [3850,4710,4720,4740,4760,4770,4850,*range(4920,5060,10)]:
        for delay in (0,500,1000,2000):
            for every in (2,5):
                test(tick,tick,late=delay,every=every,age=5500,rpm=1)
    for hold in (3000,6000,50000):
        test(1000,1000,hold=hold,late=1000,age=5500,rpm=1,negative=hold==50000)
        print('loaded hold',hold,'us per 100 ms, visible, wire',data[-1][10],data[-1][16])
    def save(name,rows):
        with (evidence/(name+'.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    for changing,period in ((0,40000),(1,40000),(1,30000)):
        out=test(4970,4970,period=period,rpm=changing)
        wire=[dict(zip(('t_us','id','pressure_Pa','source_us'),s.split()[1:]),validity='1',quality='0')
              for s in out.splitlines() if s.startswith('WIRE ')]
        timeline=[int(r['t_us']) for r in wire]
        frames=[]
        for t in range(1000050-period,61000000+period,period):
            r=wire[bisect.bisect_right(timeline,t-8)-1]
            frames.append(dict(frame=len(frames),id=r['id'],glyph_psi=format(int(r['pressure_Pa'])/6894.757,'.1f'),t_us=t))
        inputs=dict(window_us=[1000000,61000000],concurrent_load=True,time_error_us=4)
        summary={}
        display_acceptance(wire,frames,summary,inputs,derive=True)
        result=display_acceptance(wire,frames,summary,inputs)
        print('PASS production A06, 4970 us, changing RPM',changing,'render',period,result)
        assert result['repeats']==98*changing
        if changing:
            assert result['acquisitions']==1759
            if period==40000:assert result['changes']==1393
            else:
                save('wire',wire)
                save('render',frames)
                save('source',[dict(t_us=i*20000,pressure_Pa=(i%100+1)*6895) for i in range(1,3050)])
            prev,r=next((x,y) for x,y in zip(wire,wire[1:]) if x['source_us']==y['source_us'])
            for key,bad in [('pressure_Pa',str(int(r['pressure_Pa'])+1)),('id',prev['id']),
                            ('source_us',str(int(r['source_us'])-1)),('source_us',str(int(r['t_us'])-250000)),
                            ('quality','1'),('validity','0')]:
                old=r[key]
                r[key]=bad
                try:display_acceptance(wire,frames,summary,inputs)
                except ValueError as exc:print('REJECT',key,exc)
                else:raise AssertionError(key)
                r[key]=old
    with (evidence/'display.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('service_us jitter_us subscription_ms hold_us render_us delay_us every adc_age_us rpm repeats visible_min phase_us second sub20_bins min_changes max_changes wire_min max_gap_us max_latency_us logger_bus_us reply_bus_us guard_lower_us reconnected'.split())
        w.writerows(data)
    print('PASS fixed grid 145 + 6 controls, alternate wake and loaded sweep, 100 us phases')

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        run(Path(__file__).resolve().parents[1],Path(d))
