"""Instrument the issued C++ port service, encoder, receiver and dashboard.

Only the host UART, scheduler, input values and camera are simulated.
Generate the entire analyzer record on the fly, independently of link_test.
"""
from pathlib import Path
import bisect
from decimal import Decimal, ROUND_FLOOR
import hashlib
import subprocess
import tempfile

from inspect_run import display_acceptance,root

PROGRAM=r'''
#include "endpoint.h"
#include "live.h"
#include "dash.h"
#include <cassert>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <initializer_list>
using namespace wired;
constexpr int port=0, ESP_OK=0;
GLOBALS
uint64_t T,busy,rxReady,hello;
Packet pending{};
Dash dash;
Decoder driver;
unsigned late=300,service=80;
bool ended=false;
int uart_wait_tx_done(int,int){return T>=busy?0:1;}
void uart_flush_input(int){}
int uart_read_bytes(int,unsigned char* dest,size_t n,int){
 if(!pending.length||T<rxReady)return 0;
 assert(n>=pending.length);
 size_t used=pending.length;
 std::memcpy(dest,pending.bytes,used);
 pending.length=0;
 return int(used);
}
void logWire(const char* dir,uint64_t t,const uint8_t* data,size_t n) {
 printf("%s %llu %zu ",dir,(unsigned long long)t,n);
 for (size_t i=0;i<n;++i)printf("%02x",data[i]);
 puts("");
}
int uart_write_bytes(int,unsigned char* data,size_t n) {
 assert(!pending.length && T>=busy);
 busy=T+n*40;
 logWire("logger",T,data,n);
 FrameView msg{};
 int decoded=0;
 for(size_t i=0;i<n;++i)decoded+=driver.feed(data[i],msg);
 assert(decoded==1);
 Packet reply{};
 const unsigned rx=unsigned(busy)+service;
 bool tx=dash.frame(msg,rx/1000,reply,late+service);
 if(msg.type==REV1_HELLO)hello=rx;
 if(msg.type==REV1_SAMPLE_BATCH) {
   const auto* oil=msg.payload+4;
   assert(rev1_get_u16(oil)==2 && dash.valid(2,rx/1000) && dash.pressureVisible(rx/1000) && dash.data[2].at==rx/1000);
   printf("sample %u %u %u %u %d %u %u %u %u %u\n",msg.sequence,
     unsigned(msg.timeUs-rev1_get_u32(oil+8)),rx,unsigned(hello),dash.data[2].value,
     dash.data[2].age,unsigned(oil[2]),unsigned(oil[3]),unsigned(dash.boot),rev1_get_u16(msg.payload));
 }
 if(tx){
   assert(msg.type==REV1_COMMAND);
   printf("poll %u\n",rev1_get_u32(msg.payload));
   pending=reply;
   logWire("display",rx+240,pending.bytes,pending.length);
   rxReady=rx+240+pending.length*40;
   assert(rxReady+400<busy+12000);
   if(T>61200000)ended=true;
 }
 return n;
}
SERVICE
int main() {
 uint8_t lap[28]={},storage[32]={1,2};
 State state{123,31,nullptr,lap,storage};
 display.attach();rsReady=true;
 pollId=0xfffffffc;
 for(T=1000;T<62000000;T+=1000){
   if(T%20000==0 || T==1000)update(2,(T/20000%100+1)*6895,T>5500?T-5500:1);
   if(T%10000==0)update(1,2500+(T/10000)%500,T);
   rev1_put_u32(lap+4,T/250000);
   storage[1]=2+((T/500000)%2);
   const bool done=ended && T>=rxReady;
   displayService(T,state);
   if(done && phase==Sending)break;
 }
 assert(ended && dash.joined && unexpectedReplies==0 && !driver.errors());
}
'''


def compiled():
    protocol=root/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
    code=(protocol/'ports.cpp').read_text()
    src=PROGRAM.replace('GLOBALS',code[code.index('Endpoint usb('):code.index('constexpr uart_port_t port')])
    src=src.replace('SERVICE',code[code.index('void receiveWindow('):code.index('\n}\n\nuint64_t bootIdentity')])
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'capture'
        subprocess.run(['c++','-std=c++17','-O2','-I'+str(protocol),'-I'+str(root/'display/dash'),
                        *[protocol/p for p in ('endpoint.cpp','frame.cpp','live.cpp')],
                        '-x','c++','-','-o',exe],input=src,text=True,check=True)
        return subprocess.check_output([exe],text=True)


def capture():
    bus=[]
    turns=[]
    wire=[]
    rx=[]
    for line in compiled().splitlines():
        tag,*args=line.split()
        if tag=='sample':
            seq,source,at,hello,pressure,age,valid,quality,boot,count=map(int,args)
            assert count==6 and valid==1 and not quality
            key=str(len(rx))
            wire.append(dict(t_us=bus[-1]['t_us'],id=key,pressure_Pa=pressure,source_us=source,
                             validity='1',quality='0',sequence=seq))
            rx.append(dict(t_us=at,id=key,pressure_Pa=pressure,boot=f'{boot:016X}',accepted=1,
                           validity=valid,quality=quality,hello_us=hello,age_us=age,oil_gap_upper_us=1000,
                           sequence=seq,frame_sha256=hashlib.sha256(bytes.fromhex(bus[-1]['frame_hex'])).hexdigest()))
        elif tag=='poll':
            turns.append(dict(t_us=bus[-1]['t_us'],poll=int(args[0])))
        else:
            start,n,data=int(args[0]),int(args[1]),args[2]
            end=start+n*40
            logger=tag=='logger'
            if not logger:
                assert tag=='display'
                turns[-1].update(start_us=start,end_us=end)
            elif turns and 'resume_us' not in turns[-1]:
                turns[-1]['resume_us']=start
            bus.append(dict(t_us=end,start_us=start,direction=tag,byte_count=n,frame_hex=data,
                            rx_us=end+80 if logger else '',late_us=300 if logger else '',
                            service_us=80 if logger else ''))
    # A synthetic 30 ms view schedule. This is no evidence of panel output.
    times=[row['t_us'] for row in rx]
    frames=[]
    for stamp in range(980050,61030000,30000):
        r=rx[bisect.bisect_right(times,stamp-8)-1]
        frames.append(dict(t_us=stamp,frame=len(frames),id=r['id'],
                           glyph_psi=f"{r['pressure_Pa']/6894.757:.1f}"))
    return dict(analyzer=bus,receiver=rx,bus_turns=turns,display_wire=wire,presentation=frames)


def check_loaded(trial):
    case=capture()
    window=dict(window_us=[1000000,61000000],time_error_us=4,concurrent_load=True)
    bounds={}
    summary=display_acceptance(case['display_wire'],case['presentation'],bounds,window,derive=True)
    previous={k:trial.run[k] for k in ('window_us','display_epoch_us','bus_edge_error_us')}
    try:
        trial.run.update(window_us=window['window_us'],display_epoch_us=0,bus_edge_error_us=4)
        rates={k:float(v) for k,v in bounds.items()}
        for key in ('visible_Hz','rs485_wire_Hz'):
            rates[key]=float(Decimal(bounds[key]).quantize(Decimal('.001'),rounding=ROUND_FLOOR))
        from box_test import with_observer
        with_observer(trial,case)
        trial('D1 compiled loaded sender, receiver, service and camera schedule',changes=case,
              rs485_min_guard_us=312,**rates)
        print('E99 | D1 compiled 60 s',len(case['analyzer']),'frames',len(case['bus_turns']),
              'turns',summary['wire_changes'],'wire',summary['changes'],'visible')
        case['receiver'][1000]['age_us']-=1
        trial('D1 compiled frame age 1 us short','decoder age',case,rs485_min_guard_us=312,**rates)
    finally:
        trial.run.update(previous)
