"""Probe an omitted status frame on the pinned E9.20 logger and E9 display.

Run python3 -B /path/to/dash_probe.py from rev2/qualification/E920 or from
the repository root. Requires the same Linux, g++, Python 3 and UBSan setup
as recorder/recovery.py. All executables and GR1 output go to a temp folder.
This checks the display's choice of text, not the physical panel or link.
"""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__ or len(sys.argv) != 1:
    raise SystemExit("Use python3 -B without further arguments, with assertions enabled.")
here = Path.cwd()
if (here/'rev2/qualification/E920').is_dir():
    here /= 'rev2/qualification/E920'
if not (here/'recorder/recovery.py').is_file():
    raise SystemExit("Run from the repo root or rev2/qualification/E920.")
sys.path.insert(0,str(here/'recorder'))
import recovery as r

sketch=(r.display/'dash.ino').read_text()
status=sketch[sketch.index(' const char* states[]'):sketch.index(' draw(30,373')]
src=r.adapter.split('void observe(){')[0]
src+="""
const char* actual_display(const Dash& dash,uint32_t t){
"""+status+"""
 return states[s];
}
Dash control;
wired::Endpoint linkTest(true);
wired::Decoder decoder;
void observe(){
 if(now()<1771)return;
 if(now()==1771){linkTest.attach();storageHeartbeat();}
 uint8_t h[32]{};
 storageStatus(h,42);
 wired::State state{bootToken,0,nullptr,nullptr,h};
 wired::Packet p,reply;
 wired::FrameView msg{};
 if(linkTest.next(1000ULL*now(),state,p)){
    unsigned count=0;
    for(size_t i=0;i<p.length;++i)count+=decoder.feed(p.bytes[i],msg);
    assert(count==1 && !decoder.errors());
    if(msg.type==REV1_HELLO || msg.type==0x30){
       const bool dropFrame=msg.type==0x30 && msg.payload[1]==4 && !injected;
       control.frame(msg,now(),reply);
       if(dropFrame){injected=true;printf("DROP,%u\\n",now());}
       else screen.frame(msg,now(),reply);
    }
 }
 if(now()==1772 || now()==2272 || now()==2871 || now()==3120){
    printf("AGE,%u,%u,%u,%u,%s,%s\\n",now(),h[1],rev1_get_u32(h+4),rev1_get_u32(h+28),
           actual_display(screen,now()),actual_display(control,now()));
 }
 if(now()==3121)throw Finished{};
}
int main(){
 scenario="quiet";drop=rise=0;
 recording::identify(0x123456,0xabcdef,5);
 recording::begin();
 try{callback(nullptr);return 2;}catch(const Finished&){}
}
"""
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    r.build(root,src)
    (root/"AABBCCDD.GR1").write_bytes(b"prior")
    result=subprocess.check_output([root/"worker"],cwd=root,text=True,timeout=10)
    hb=r.StorageHeartbeat()
    out=[]
    dropped=[]
    for row in csv.reader(result.splitlines()):
        if row[0]=='BLE':
            hb.accept(int(row[1]),bytes.fromhex(row[2]),1.772)
        elif row[0]=='DROP':
            dropped.append(int(row[1]))
        elif row[0]=='AGE':
            when,state,sync,progress=map(int,row[1:5])
            out.append((when,state,sync,progress,row[5],row[6],hb.latest(when/1000)['state']))
    print("Dropped one storage transition at worker ms",dropped)
    print("worker_ms source_state sync_age_ms progress_age_ms dash_one_drop dash_clean BLE_aged")
    for sample in out:
        print(*sample)
    assert dropped==[2110] and len(out)==4
    assert out[0][1:]==(2,2,863,'RECORDING','RECORDING',2)
    assert [s[3] for s in out[1:3]]==[1363,1962]
    assert all(s[1]==4 and s[4:]==('RECORDING','DEGRADED',4) for s in out[1:3])
    assert out[-1][4:]==('DEGRADED','DEGRADED',4)
    print("REPRODUCED E9.20. A corrected candidate should degrade both display paths locally.")
