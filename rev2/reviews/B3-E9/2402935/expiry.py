"""Run from E9. Compile the issued view(), frame processing and age logic on host.
Stub the queue, glyph calls and LCD. Use ideal periodic ticks and zero scanout time.
The expiry gate receives synthetic observations only. No device or acceptance credit.
"""
import sys, tempfile, subprocess
from pathlib import Path
sys.path[:0] = [str(Path(s).resolve()) for s in ('bench/first-article','desktop','station')]
from box_runs import recovery
from box_test import return_run

src=Path('firmware-source/firmware/rev1/cca_telemetry/src/protocol')
dash=Path('display/dash')
ino=(dash/'dash.ino').read_text()
assert 'pdMS_TO_TICKS(30)' in ino and 'view(millis())' in ino
view=ino[ino.index('void view('):ino.index('void setup(')]
code=r"""
#include "dash.h"
#include <cstdio>
#include <cassert>
#include <cstring>
#include <string>
uint16_t pixels[800*480];
int frames=0,panel=0;
constexpr int pdTRUE=1;
bool queued=false;
Dash d{};
int xQueueReceive(int,Dash* dest,int){
  if(!queued)return 0;
  *dest=d; queued=false;return 1;
}
std::string pressure;
void draw(int,int y,int,const char* txt,uint16_t){if(y==82||y==100)pressure=txt;}
void esp_lcd_panel_draw_bitmap(int,int,int,int,int,uint16_t*){}
""" + view + r"""
int main(){
  wired::Packet reply{};
  uint8_t hello[16]={};
  rev1_put_u64(hello,456);
  rev1_put_u32(hello+8,REV1_SCHEMA_ID);
  rev1_put_u16(hello+12,REV1_SCHEMA_REVISION);
  rev1_put_u16(hello+14,31);
  d.frame({REV1_HELLO,0,0,700000,hello,sizeof hello},702,reply,380);
  uint8_t sample[4+12*6]={};
  rev1_put_u16(sample,6);
  const unsigned ids[]={2,1,3,4,9,30}, vals[]={206843,4200,8700,8700,12500,3};
  for(unsigned j=0;j<6;j++){
    auto p=sample+4+j*12;
    rev1_put_u16(p,ids[j]);
    p[2]=REV1_VALID;
    rev1_put_u32(p+4,vals[j]);
    rev1_put_u32(p+8,5000);
  }
  constexpr uint64_t start=1000000;
  wired::FrameView f{REV1_SAMPLE_BATCH,0,1,start+5000,sample,sizeof sample};
  wired::Packet out{};
  assert(wired::encode(out,f));
  const auto rx=f.timeUs+40*out.length+80;
  // 300 us loop interval and 80 us service, as in the host replay.
  d.frame(f,rx/1000,reply,380);
  printf("Sample bytes %zu, RX %llu us after source, decoded age %u us\n",out.length,(unsigned long long)(rx-start),d.data[2].age);
  for(unsigned phase=0;phase<30;phase++){
    // One isolated run per phase. Replace queue contents with final snapshot.
    queued=true;
    int ms=phase;
    while(ms<10)ms+=30;
    int live=-1;
    for(;ms<=400;ms+=30){
      pressure.clear();
      view(start/1000+ms);
      if(pressure=="STALE")break;
      assert(pressure.find("30.0")!=std::string::npos);
      live=ms;
    }
    assert(live>=10 && pressure=="STALE");
    printf("%u %d %d\n",phase,live,ms);
  }
}"""
with tempfile.TemporaryDirectory() as t:
    exe=Path(t)/'probe'
    subprocess.run(['c++','-std=c++17','-I'+str(src),'-I'+str(dash),str(src/'frame.cpp'),'-x','c++','-','-o',exe],input=code,text=True,check=True)
    result=subprocess.check_output([exe],text=True).splitlines()
print(result[0])
def gate(changes):
    scope=dict(capture_id='X',logger_boot='000000000000002A',time_error_us=4,bus_edge_error_us=14)
    cycles=[return_run('X',n) for n in (0,1)]
    cycles[0].update(changes)
    try:
        recovery(cycles,scope,3)
    except ValueError as err:
        assert str(err)=='issued stale display or missing expiry',err
        return 'REJECT'
    return 'ADMIT'
assert gate({})=='ADMIT'
print('Synthetic reference row',gate({}),'same row with DARK',gate(dict(expired_glyph='DARK')))

cut = dict(last_live_us=99980,expired_us=100100)
print('Cut at 100000 us, last live at 99980, first invalid at 100100. STALE',gate(cut),'DARK',gate(dict(cut,expired_glyph='DARK')))
print('phase_ms last_numeric_draw_ms first_stale_draw_ms A06_decision')
times=[]; decisions=[]
for line in result[1:]:
    p,live,expired=map(int,line.split())
    # Translate relative ages only into the stock A06 reference timeline.
    verdict=gate(dict(last_live_us=50000+live*1000,expired_us=50000+expired*1000))
    print(p,live,expired,verdict)
    times.append(expired)
    decisions.append(verdict)
assert len(times)==30
print(f'First STALE draw {min(times)} to {max(times)} ms after source. {sum(t>250 for t in times)}/30 strictly later than 250 ms.')
print(f'{decisions.count("ADMIT")}/30 admitted by A06 with 8 us combined uncertainty. No render or scanout delay included.')
