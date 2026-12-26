"""Generate the bench sketch from the pinned dashboard. No source-tree writes."""
from pathlib import Path
import hashlib
import shutil
import sys

here=Path(__file__).resolve().parent
root=here.parent
before=root.with_name('E9')/'bench/first-article/trace'
pins={'identify.py':'fbcde4a8e067f909105aaf661e4a26696124f890462f7ca4c1d1fe19f49c1398',
      'target.h':'bb3320df69fe2a8aea4dea42b62e0de75aa46fbf677c2cc34bc2d6cb9b0d310a',
      'recorder.h':'b52311567b4a68fdd67b0839e6a16b6812333bf448b14c98cb6ef49d1e12d3b3'}


def stage(destination):
    src=root/'display/dash'
    protocol=root/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
    assert __debug__ and not destination.resolve().is_relative_to(root.parents[2])
    assert all(hashlib.sha256((before/k).read_bytes()).hexdigest()==v for k,v in pins.items())
    old=(root.with_name('E9')/'display/dash/dash.ino').read_bytes()
    current=(src/'dash.ino').read_bytes()
    assert old[old.index(b'void setup('):]==current[current.index(b'void setup('):]
    destination.mkdir()
    for p in (src/'dash.h',src/'glyphs.h',protocol/'frame.h',protocol/'frame.cpp',
              protocol/'rev1_wire.h',before/'recorder.h',before/'target.h'):
        shutil.copyfile(p,destination/p.name)
    raw=(src/'dash.ino').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='5e3dafd0dd31d85db20819d026b2afde973afa1d80dfe764f03c05c824a07b0c':
        raise ValueError('re-review observer hooks for this dashboard')
    code=raw.decode()
    for old,new in [
        ('#include "glyphs.h"', '#include "glyphs.h"\n#include "target.h"'),
        ('6144,nullptr,1,nullptr,0);','6144,nullptr,1,nullptr,0);\n bench::arm();'),
        ('void loop(){', '''void loop(){
 if(!bench::armed){delay(100);return;}
 if(bench::capture.complete){bench::exportAfterStop(decoder.errors());return;}'''),
        ('if(decoded && !skip && dash.frame(msg,millis(),response,micros()-t+late)){',
         '''if(decoded && skip)++bench::capture.header.skipped;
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
