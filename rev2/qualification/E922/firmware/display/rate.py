"""Exercise the actual UART service, oil fault state and receiving dash.

The grid assumes a 1 ms oil task even if the display port is delayed. CPU
blackouts and screen resets have separate reports. All conversion values,
UART, frame timing and draw times are synthetic, including resets with zero
boot time. A06 on the assembled pair is still required.

In scratch, display.csv exercises port delays without obstructing oil,
oil_stalls.csv compares blocked CPU and frozen publication, rejoin.csv
contains the phase sweep, and display_controls.csv preserves the two
originally unpaired E9.6 counterexamples. reset_phase_ms is -2 for no
reset, -1 at HELLO, 0 on the first following sample or a positive offset
from HELLO. wire_min counts distinct changes in accepted batches only.
reset_to_valid_us measures decoded receipt. reset_to_draw_upper_us is
the worst scheduled draw over the phase grid plus timing uncertainty.
span20_us covers every sliding second. Require the slowest 20 changes
to fit even after a 26 ms scan phase allowance and paired edge error.
The rate model assumes fixed draw cost and panel response. Neither
test models actual LCD light output.
"""
from pathlib import Path
import os
import sys
from concurrent.futures import ThreadPoolExecutor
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
    # per byte, no unsolicited bytes, and a 16 us driver lead and no other send or receive CPU cost.
    # Repeated polls still reserve the full receive window. Count initiated
    # sample batches after a 1 s warm-up. Seed loop timing for repeatability.
    ports = (protocol / "ports.cpp").read_text()
    globals_ = ports[ports.index("Endpoint usb("):ports.index("constexpr uart_port_t port")]
    service = ports[ports.index("void receiveWindow("):ports.index("\n}\n\nuint64_t bootIdentity")]
    ino=(src.parent/"cca_telemetry.ino").read_text()
    assert all(x in ino for x in ('OIL_SERVICE_LIMIT_US = 5000u;', 'OIL_SAMPLE_PERIOD_MS = 10u;',
                                  'g_oilPublishPeriodMs = 20;', 'g_oilServiceGap.observe(entryUs)',
                                  'due || timingFault || invalidateNow'))
    rate_program = r"""
int testPeriod=50;

#include "endpoint.h"
#include "../runtime_timing.h"
#include "../oil_fault_recovery.h"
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
#ifdef E921_ROUTES
#include "routes.h"
dashlink::Route routed;
Dash& connected=routed.wire;
std::vector<dashlink::Route> routeHistory;
bool receipt(const FrameView& m,uint64_t now,Packet& reply,unsigned used=0){
 return routed.frame(m,now,reply,used);
}
#else
Dash connected;
bool receipt(const FrameView& m,uint64_t now,Packet& reply,unsigned used=0){
 return connected.frame(m,now,reply,used);
}
#endif
Packet pending{};
bool loaded=false;
constexpr int healthy=-2, atHello=-1, firstSample=0;
int resetPhase=healthy;
uint64_t hello=0,resetAt=0,restored=0;
unsigned lost=0,invalid=0,stale=0;
unsigned minGuard=12000;

bool asserted=false;
unsigned lead=0;
int uart_set_rts(int p,int v){
 assert(p==port && (v==0 || v==1));
 if(!v) assert(!asserted && T>=busy);
 asserted=v==0;
 lead=0;
 return ESP_OK;
}
void delayMicroseconds(unsigned n){assert(asserted);lead+=n;}
int uart_wait_tx_done(int,int){return T>=busy?0:1;}
void uart_flush_input(int){}
int uart_read_bytes(int,unsigned char *dest,size_t size,int){
 if(!pending.length || T<rxReady)return 0;
 unsigned n=pending.length;
 assert(n<=size);
 std::memcpy(dest,pending.bytes,n);pending.length=0;return n;
}
Decoder decoder;
std::vector<uint64_t> batches,sources;
std::vector<int32_t> pressures;
std::vector<Dash> received;
std::vector<bool> accepted;
int uart_write_bytes(int,unsigned char*data,size_t n){
 assert(T>=busy && asserted && lead==16);
 asserted=false;
 busUs+=n*40+lead;busy=T+n*40+lead;
 FrameView msg{};
 for(size_t i=0;i<n;i++)if(decoder.feed(data[i],msg)){
   // Reset either at a HELLO, before its next sample, or between frames.
   // Reboot duration is zero, so these are protocol-only recovery times.
   if(resetPhase!=healthy && !hello && busy>=31000000 && msg.type==REV1_HELLO)
     hello=busy;
   if(hello && !resetAt &&
      (resetPhase==atHello || (resetPhase==firstSample && msg.type==REV1_SAMPLE_BATCH) ||
       (resetPhase>0 && busy>=hello+resetPhase*1000))){
     resetAt=resetPhase>0 ? hello+resetPhase*1000 : busy;
     connected=Dash{};
     assert(!connected.valid(2,resetAt/1000));
   }
   Packet response{};
   if(receipt(msg,busy/1000,response,1500) && loaded){
     unsigned grant=rev1_get_u32(msg.payload+8);
     unsigned duration=response.length*40;
     assert(!pending.length && 1500+240+duration+400<grant);
     pending=response;rxReady=busy+1500+240+duration;
     replyUs+=duration;
     minGuard=std::min({minGuard,240u-8,grant-1500-240-duration-8});
   }
   if(msg.type!=REV1_SAMPLE_BATCH)continue;
#ifdef E921_ROUTES
   assert(rev1_get_u16(msg.payload)==8);
   routeHistory.push_back(routed);
#else
   assert(rev1_get_u16(msg.payload)==6);
#endif
   assert(rev1_get_u16(msg.payload+4)==REV1_CH_OIL_PRESSURE);
   const auto age=rev1_get_u32(msg.payload+12);
   const auto pressure=rev1_get_i32(msg.payload+8);
   const bool valid=msg.payload[6]==REV1_VALID && msg.payload[7]==0 && age<=T;
   const bool seen=valid && busy-T+age+8<=250000 && connected.valid(2,busy/1000) &&
                   connected.data[2].at==busy/1000 && connected.data[2].value==pressure;
   if(busy>=1000000 && busy<61000000){
     invalid+=!valid;
     stale+=msg.payload[6]==REV1_STALE;
   }
   if(resetAt && !restored){
     if(seen) restored=busy;
     else ++lost;
   }
   accepted.push_back(seen);
   received.push_back(connected);
   pressures.push_back(pressure);
   batches.push_back(busy);
   sources.push_back(age<=T ? T-age : 0);
 }
 return n;
}

""" + service + r"""
#ifdef E921_ROUTES
#include "optical.h"
#endif
int main(int argc, char**argv){
 assert(argc==14);
 const bool cpu=atoi(argv[10]),freeze=atoi(argv[12]);
 resetPhase=atoi(argv[11]);
 const unsigned period=atoi(argv[5]),late=atoi(argv[6]),every=atoi(argv[7]),age=atoi(argv[8]);
 const bool changing=atoi(argv[9]);testPeriod=atoi(argv[3]);printf("period %d: ",testPeriod);
 int base=atoi(argv[1]),jitter=atoi(argv[2]); std::mt19937 prng(878);
 Packet packet{},resp{}; Decoder d{},recv{}; FrameView msg{},reply{};
 uint8_t status[32]={1,2},lap[28]={};State state{123,0,nullptr,lap,status};
 display.attach();rsReady=true;announced=true;nextPoll=50000;
 assert(display.next(0,state,packet));
 for(size_t i=0;i<packet.length;i++) if(d.feed(packet.bytes[i],msg)) receipt(msg,0,resp);
 assert(display.poll(++pollId,0,packet));
 for(size_t i=0;i<packet.length;i++)if(d.feed(packet.bytes[i],msg)) assert(receipt(msg,0,resp));
 for(size_t i=0;i<resp.length;i++)if(recv.feed(resp.bytes[i],reply))display.command(reply,state);
 assert(display.replyPending());
 // The E9.6 counterexamples started with a separate, unpaired receiver
 // after the logger had negotiated a subscription. Preserve that phase.
 if(atoi(argv[13]))connected=Dash{};
 const unsigned stall=atoi(argv[4]);
 loaded=age!=0;
 uint64_t stallAt=100000;
 timing::ServiceGapMonitor monitor(5000);
 timing::PeriodicSchedule sample,publish;
 oil::FaultRecovery recovery;
 oil::Reading reading{};
 uint32_t acquired=1,skipped=0;
 unsigned clears=0,clean=0,lastFault=0;
 // Prime the warmup. The pressure staircase is a transport stimulus. Ideal
 // clean ADC conversions isolate the 5 ms service watchdog and recovery.
 update(REV1_CH_OIL_PRESSURE,6895,1);
 auto serviceOil=[&](uint32_t now){
   bool overrun=monitor.observe(now);
   if(overrun){
     reading.flags|=1u<<7;
     reading=recovery.apply(reading,now-age);
     lastFault=now; clean=0; acquired=0;
   }
   if(sample.due(now/1000,10,skipped)){
     acquired=now-age;
     reading=recovery.apply(oil::Reading{},acquired);
     if(lastFault && now>lastFault){
       if(++clean<3)assert(reading.flags);
       else {assert(!reading.flags); ++clears; lastFault=0;}
     }
   }
   if(publish.due(now/1000,20,skipped) || overrun){
     if(freeze && now>=31000000 && now<31500000)return;
     update(REV1_CH_OIL_PRESSURE,(now/20000%100+1)*6895,acquired,
            reading.flags ? REV1_SENSOR_FAULT : REV1_VALID);
   }
 };
 uint64_t nextOil=0;
 for(T=1000;T<61000000;T+=base+prng()%(jitter+1)){
   if(changing && T>=10000){
     const uint16_t rpm=2500+(T/10000)%500;
     const uint8_t can[8]={0,0,uint8_t(rpm),uint8_t(rpm>>8)};
     pidmaps::observeVehicleFrame(&pidmaps::GR86_2022,true,0x040,false,false,can,8,T/10000*10000);
     rev1_put_u32(lap+4,T/250000);
   }
   if(stall && T>=stallAt){
     T+=stall;stallAt+=100000;
     if(T>=61000000)break;
     const auto delayed=T/20000;
     status[1]=2+(delayed/5)%2; // force an additional storage state packet
   }
   if(cpu)serviceOil(T); // oil and display blocked together
   else while(nextOil<=T){serviceOil(nextOil);nextOil+=1000;} // independent oil task
   displayService(T,state);
 }
 assert(batches.size()>1 && batches.front()<1000000);
 assert(busUs+replyUs<61000000ULL*55/100);
 if(loaded)assert(connected.joined && minGuard>=200 && replyUs>0);
 if(resetPhase!=healthy)assert(restored>resetAt && resetAt);
#ifdef E921_ROUTES
 assert(testPeriod==32 && changing && loaded && !stall && resetPhase==healthy);
 optical(period,late,every);
#endif
 printf("\nLINK %llu %u %d\n",(unsigned long long)replyUs,loaded?minGuard:0,int(loaded));
 printf("LOAD %u %llu\n",stall,(unsigned long long)busUs);
 int count=0,maxgap=0,duplicates=0,wire_bins[60]={},rejected=0;
 size_t previous=batches.size();
 for(size_t i=0;i<batches.size();i++){
   if(batches[i]>=61000000)break;
   bool inWindow=batches[i]>=1000000;
   if(inWindow)++count;
   if(!accepted[i]){rejected+=inWindow;continue;}
   if(previous==batches.size()){previous=i;continue;}
   assert(sources[i]>=sources[previous]);
   bool repeat=sources[i]==sources[previous];
   assert(!repeat || pressures[i]==pressures[previous]);
   if(inWindow){
     duplicates+=repeat;
     if(!repeat && pressures[i]!=pressures[previous])wire_bins[batches[i]/1000000-1]++;
     maxgap=std::max(maxgap,int(batches[i]-batches[previous]));
   }
   previous=i;
 }
 printf("OIL %u %llu %u %d %u %u %d\n",monitor.maximumUs(),
      (unsigned long long)monitor.violations(),clears,count,invalid,stale,rejected);
 printf("WIRE_GAP %d\n",maxgap);
 int worst=9999,best=0;
 unsigned gap=0,latency=0,maxRecovery=0,peakDrawAge=0,suppressed=0,peakRequestAge=0;
 // For any sliding window use the longest span to the 20th change,
 // including both ends of the observation, independent of bin alignment.
 unsigned span20=0,minSpacing=61000000;
 int low=100,wphase=-1,wsec=-1,below=0;
 auto wake=[&](unsigned t){return t+((t/period)%every==0?late:0);};
 for(unsigned phase=0;phase<period;phase+=100){
   int bins[60]={};int changes=0;
   unsigned history[20]={};
   unsigned first=1000000+phase;
   if(wake(first-period)>=1000000)first-=period;
   auto previous=std::upper_bound(batches.begin(),batches.end(),wake(first-period));
   unsigned prior=1000000,firstValid=0;
   size_t shown=previous-batches.begin()-1;
   while(shown && !accepted[shown])--shown;
   if(!accepted[shown])shown=batches.size();
   for(unsigned nominal=first;wake(nominal)<61000000;nominal+=period){
     const unsigned render=wake(nominal);
     auto last=std::upper_bound(previous,batches.end(),render);
     size_t i=last-batches.begin()-1;
     bool preReset=resetAt && render>=resetAt && batches[i]<resetAt;
     if(!preReset && accepted[i] && received[i].valid(2,render/1000)){
       const auto& oil=received[i].data[2];
       peakRequestAge=std::max(peakRequestAge,unsigned(std::max(oil.age,received[i].pressureAge)+(render/1000-oil.at)*1000));
       if(!received[i].pressureVisible(render/1000))++suppressed;
     }
     if(!preReset && accepted[i] && render-sources[i]+8<=250000 && received[i].pressureVisible(render/1000)){
       const auto& oil=received[i].data[2];
       peakDrawAge=std::max(peakDrawAge,unsigned(std::max(oil.age,received[i].pressureAge)+(render/1000-oil.at)*1000));
       if(resetAt && render>=resetAt && !firstValid)firstValid=render;
       if(shown<batches.size() && sources[i]!=sources[shown] && pressures[i]!=pressures[shown] && batches[i]>=1000000){
         if(changes)minSpacing=std::min(minSpacing,render-prior);
         if(changes>=19)span20=std::max(span20,render-(changes==19 ? 1000000u : history[changes%20]));
         history[changes%20]=render;
         changes++;bins[render/1000000-1]++;
         gap=std::max(gap,render-prior+8);prior=render;
         latency=std::max(latency,unsigned(render-sources[i]+8));
       }
       shown=i;
     }
     previous=last;
   }
   if(resetAt){
     assert(firstValid>=restored);
     maxRecovery=std::max(maxRecovery,unsigned(firstValid-resetAt+8));
   }
   span20=std::max(span20,changes>=20 ? 61000000-history[changes%20] : 60000000u);
   gap=std::max(gap,61000000-prior+8);
   for(int i=0;i<60;++i){
     if(bins[i]<low){low=bins[i];wphase=phase;wsec=i;}
     if(bins[i]<20)below++;
   }
   worst=std::min(worst,changes);best=std::max(best,changes);
 }
 printf("RECOVERY %u %llu %u\n",lost,(unsigned long long)(restored-resetAt),maxRecovery);
 printf("POLICY %u %u %u %u %u %u\n",Dash::pressureDrawUs,peakDrawAge,suppressed,peakRequestAge,span20,minSpacing);
 printf("BOUND %u %u\n",gap,latency);
 printf("TEST %d %d %d %d %d %d %d %d %d %d\n",base,base+jitter,duplicates,low,wphase,wsec,below,worst,best,*std::min_element(wire_bins,wire_bins+60));
 if(testPeriod==32 && base==4970 && !loaded){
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
    sys.path.insert(0,str(e9.with_name('E921').resolve()/'tools'))
    import bench
    station=bench.scope['stage'](tmp/'E921')
    sys.path.insert(0,str(station))
    from inspect_run import display_acceptance,D
    scenarios=[(1000,1000),(950,1050),(1000,1300),(3000,3000),(5050,5050),(1000,5050)]
    grid=[(i,i) for i in range(3600,5050,10)]
    data=[]
    evidence=tmp/'reports'
    evidence.mkdir(parents=True,exist_ok=True)
    columns=('service_us jitter_us subscription_ms hold_us render_us delay_us every adc_age_us rpm '
             'repeats visible_min phase_us second sub20_bins min_changes max_changes wire_min '
             'max_gap_us max_latency_us logger_bus_us reply_bus_us guard_lower_us loaded '
             'oil_gap_us violations cleared batches invalid stale rejected '
             'lost reset_to_valid_us reset_to_draw_upper_us draw_limit_us peak_draw_age_us suppressed_draws peak_request_age_us span20_us min_spacing_us').split()
    sketch=(e9/'display/dash/dash.ino').read_text()
    assert all(x in sketch for x in ('pdMS_TO_TICKS(30)','delayMicroseconds(240)','response.length*40+400',
                                      'late>1500','if(dash.pressureVisible(t))','NO PRESSURE DATA','SENSOR FAULT'))
    def test(a,b,sub=32,hold=0,period=30000,late=0,every=2,age=0,rpm=0,negative=False,
             cpu=False,reset=-2,freeze=False,unpaired=False):
        args=[a,b-a,sub,hold,period,late,every,age,rpm]
        out=subprocess.check_output([tmp/'rate',*map(str,[*args,int(cpu),reset,int(freeze),int(unpaired)])],text=True)
        def line(label):
            row,=[list(map(int,s.split()[1:])) for s in out.splitlines() if s.startswith(label+' ')]
            return row
        stats=line('TEST')
        gap,latency=line('BOUND')
        values=[*args,*stats[2:],gap,latency,line('LOAD')[1],*line('LINK'),*line('OIL'),*line('RECOVERY'),*line('POLICY')]
        r=dict(zip(columns,values,strict=True))
        assert r['peak_draw_age_us']<=r['draw_limit_us']==106000
        ok=(not r['violations'] and not r['rejected'] and min(r['visible_min'],r['wire_min'])>=20 and
            not r['sub20_bins'] and r['min_changes']>=1200 and max(latency,gap)<=250000)
        if sub==32 and (reset==-2 or negative):assert ok!=negative,r
        if sub==32 and period==30000 and reset==-2 and not negative:
            assert not r['suppressed_draws'] and r['peak_draw_age_us']==r['peak_request_age_us'],r
            assert r['min_spacing_us']>=28000 and r['span20_us']+26000+8<=1000000,r
        r.update(oil_task='shared' if cpu else 'independent',freeze_ms=500*int(freeze),
                 initially_paired=int(not unpaired),reset_phase_ms=reset,
                 result='reject' if negative else 'recovery' if reset!=-2 else 'legacy' if sub!=32 else 'pass')
        data.append(r)
        return out
    for a,b in scenarios:test(a,b,50,period=40000)
    for a,b in scenarios+grid:test(a,b)
    test(5040,5040,period=40000,late=1000,negative=True)
    assert [data[-1][k] for k in ('visible_min','phase_us','second','sub20_bins')]==[19,39000,11,2]
    print('REJECT original 40 ms alternate wake',data[-1])
    for tick in [3850,4710,4720,4740,4760,4770,4850,*range(4920,5060,10)]:
        for delay in (0,500,1000,2000):
            for every in (2,5):
                test(tick,tick,late=delay,every=every,age=5500,rpm=1)
    for hold in (3000,6000,50000):
        test(1000,1000,hold=hold,late=1000,age=5500,rpm=1,negative=hold==50000)
        print('port hold',hold,'us per 100 ms, visible, wire',data[-1]['visible_min'],data[-1]['wire_min'])
    def save(name,rows):
        with (evidence/(name+'.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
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
                assert result['changes']==1628
                for name,rows in [('wire',wire),('render',frames)]:
                    with (e9.parent/'E9'/f'checks/82e/{name}.csv').open() as f:
                        baseline=list(csv.DictReader(f))
                        if name=='wire':
                            # Same frame contents, ADC time and service tick. The
                            # E922 driver now holds DE for 16 us before each start.
                            for r in baseline:r['t_us']=str(int(r['t_us'])+16)
                        else:
                            # Exactly two frames used a sample that arrived 10 us
                            # before draw in E9. A 16 us lead places the last bit
                            # 6 us AFTER the draw. Keep the preceding valid sample.
                            for idx,old,prev,psi in [(1321,'1254','1253','29.0'),(1818,'1717','1716','73.0')]:
                                sample,=[w for w in wire if w['id']==old]
                                assert baseline[idx]['id']==old and int(sample['t_us'])==int(baseline[idx]['t_us'])+6
                                baseline[idx].update(id=prev,glyph_psi=psi)
                        actual=[{k:str(v) for k,v in row.items()} for row in rows]
                        assert actual==baseline,(name,next(((a,b) for a,b in zip(actual,baseline) if a!=b),(len(actual),len(baseline))))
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
    save('display',data)
    print('PASS fixed grid 145 + 6 controls, alternate wake and loaded sweep, 100 us phases')
    data.clear()
    for hold in (0,3000,4000,4001,6000,50000):
        test(1000,1000,hold=hold,late=1000,age=5500,rpm=1,cpu=True,negative=hold>4000)
        row=data[-1]
        assert row['oil_gap_us']==1000+hold
        if hold>4000:
            assert row['violations'] and row['invalid']==row['rejected']>0 and row['cleared']
        print('CPU hold',hold,'gap',row['oil_gap_us'],'invalid',row['invalid'],
              'of',row['batches'],'visible, wire',row['visible_min'],row['wire_min'],row['result'])
    test(1000,1000,late=1000,age=5500,rpm=1,freeze=True,negative=True)
    assert data[-1]['stale'] and data[-1]['max_gap_us']>250000
    save('oil_stalls',data)
    data.clear()
    for tick in (1000,4970,5040):
        for phase in (-1,0,1,250,500,750,990):
            test(tick,tick,late=1000,age=5500,rpm=1,reset=phase)
            r=data[-1]
            assert r['lost']==r['rejected'] and not r['invalid']
            if phase==0:
                assert r['wire_min']<20 and r['visible_min']<20 and r['max_gap_us']>250000
                print('First-sample reset, service',tick,'lost',r['lost'],
                      'valid',r['reset_to_valid_us'],'draw',r['reset_to_draw_upper_us'])
    save('rejoin',data)
    print('PASS separate CPU faults, stale source and 21 reset cases')
    data.clear()
    test(1000,1000,hold=6000,late=1000,age=5500,rpm=1,cpu=True,negative=True,unpaired=True,reset=-1)
    a=data[-1]
    assert a['rejected']==754 and (a['invalid'],a['batches'])==(754,1875) and a['visible_min']<20 and a['wire_min']<20,a
    test(4970,4970,late=1000,age=5500,rpm=1,reset=0,unpaired=True)
    b=data[-1]
    assert b['rejected']==32 and (b['lost'],b['reset_to_valid_us'])==(32,1003940) and b['wire_min']<20 and b['visible_min']<20,b
    save('display_controls',data)
    print('PASS previous unpaired controls, 754 invalid and 32 unaccepted batches excluded')
    routed(e9,tmp,rate_program,protocol,includes,grid,scenarios)

def routed(e9,tmp,program,protocol,includes,grid,scenarios):
    import csv,io
    src=e9/'dash-link/dash_link'
    # Build before including any modified test header. This test has no
    # period override. It uses the integrated eight-channel subscription.
    build=tmp/'integrated'
    build.mkdir()
    compile_probe(build/'route','#define E921_ROUTES\n'+program,
        [*(protocol / name for name in ('endpoint.cpp','live.cpp','frame.cpp')),
         *(src / name for name in ('routes.cpp','lap_timer.cpp','monitor_text.cpp'))],
        [*includes,src,e9/'display'])
    def check(args):
        a,b,render,delay,every=args
        answer=subprocess.check_output([build/'route',*map(str,(
            a,b-a,32,0,render,delay,every,5500,1,0,-2,0,0))],text=True)
        line,=[l.split()[1:] for l in answer.splitlines() if l.startswith('OPTICAL ')]
        fields='phases rpm_min oil_min rpm_20_us oil_20_us max_age_us invalid skew'.split()
        return dict(service_us=a,worst_us=b,render_us=render,delay_us=delay,every=every,
                    **dict(zip(fields,map(int,line),strict=True)))
    jobs=[(a,b,30000,0,2)for a,b in scenarios+grid]
    jobs+=[(a,a,30000,d,e)for a in (1000,3850,4710,4970,5040,5050)for d in (500,1000,2000)for e in (2,5)]
    jobs.extend([(4970,4970,60000,0,2),(5040,5040,40000,1000,2)])
    with ThreadPoolExecutor(max_workers=int(os.getenv('GR86_THREADS','4'))) as ex:
        table=list(ex.map(check,jobs))
    def ok(r):
        return (not r['invalid'] and not r['skew'] and min(r['rpm_min'],r['oil_min'])>=20 and
                max(r['rpm_20_us'],r['oil_20_us'])+26008<=1000000 and r['max_age_us']<=250000)
    for i,r in enumerate(table):
        r['case']='challenge' if i>=len(table)-2 else 'service'
        r['result']='meets' if ok(r) else 'miss'
    s=io.StringIO()
    writer=csv.DictWriter(s,list(table[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(table)
    target=e9/'display/route-rate-HOLD.csv'
    failures=[r for r in table if r['result']=='miss' and r['case']=='service']
    print('Eight-channel display timing',len(table),'cases',len(failures),'service misses',failures[:1])
    if sys.argv[1:]==['--write']:target.write_text(s.getvalue())
    assert s.getvalue()==target.read_text()
    assert not ok(table[-2]) and not failures

if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    with tempfile.TemporaryDirectory() as d:
        run(Path(__file__).resolve().parents[1],Path(d))
