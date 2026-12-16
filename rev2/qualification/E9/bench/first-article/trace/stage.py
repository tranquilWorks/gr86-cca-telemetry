"""Generate the bench sketch from the frozen dashboard. No source-tree writes."""
from pathlib import Path
import hashlib
import shutil
import sys

here=Path(__file__).resolve().parent
root=here.parents[2]


def stage(destination):
    src=root/'display/dash'
    protocol=root/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
    destination.mkdir()
    for p in (src/'dash.h',src/'glyphs.h',protocol/'frame.h',protocol/'frame.cpp',
              protocol/'rev1_wire.h',here/'recorder.h',here/'target.h'):
        shutil.copyfile(p,destination/p.name)
    raw=(src/'dash.ino').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='66f5fb0e5c45d0d6367dde936ca49a54f4b04f4064a41d2f6bb5b667ec291119':
        raise ValueError('re-review observer hooks for this dashboard')
    code=raw.decode()
    for old,new in [
        ('#include "glyphs.h"', '#include "glyphs.h"\n#include "target.h"'),
        ('6144,nullptr,1,nullptr,0);','6144,nullptr,1,nullptr,0);\n bench::arm();'),
        ('void loop(){', '''void loop(){
 if(!bench::armed){delay(100);return;}
 if(bench::capture.complete){bench::exportAfterStop(decoder.errors());return;}'''),
        ('if(decoder.feed(byte,msg) && !skip && dash.frame(msg,millis(),response,micros()-t+late)){',
         '''const bool decoded=decoder.feed(byte,msg);
   if(decoded && skip)++bench::capture.header.skipped;
   if(decoded && !skip){
     const uint64_t call=esp_timer_get_time();
     const uint32_t now=millis();
     const bool reply=bench::Capture::deliver(dash,msg,response,call,now,t,late);
     uint32_t txBegin=0,txEnd=0;
     if(reply){'''),
        ('Serial1.write(response.bytes,response.length);Serial1.flush();',
         '''txBegin=micros();
       Serial1.write(response.bytes,response.length);Serial1.flush();
       txEnd=micros();'''),
        ('   if(byte==0){skip=false;', '''     bench::capture.save(msg,dash,call,now,t,late,reply,txBegin,txEnd,[](){return micros();});
   }
   if(byte==0){skip=false;'''),
        ('xQueueOverwrite(frames,&dash);}', 'xQueueOverwrite(frames,&dash);}\n   if(bench::capture.complete)return;')]:
        if code.count(old)!=1:
            raise ValueError('ambiguous receiver hook')
        code=code.replace(old,new)
    (destination/(destination.name+'.ino')).write_text(code)


if __name__=='__main__':
    stage(Path(sys.argv[1]))
