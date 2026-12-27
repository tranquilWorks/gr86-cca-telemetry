"""Run the worker against a stuck-high CLK, disabled clock and held-PG adapter."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import recovery as r
from prior import pre_park

here=Path(__file__).resolve().parent
a=r.d.adapter.split("int main(int argc")[0]
def change(old,new):
    global a
    assert a.count(old)==1,old
    a=a.replace(old,new)

change('std::string scenario;', '''std::string scenario;
unsigned latency=0,tripMs=0,released=0,unheld=0,setupPull=0,parkCount=0;
bool tripped=false,latched=false;
void latch(const char*);
void release();
std::string point;
bool force(const char* name){return point==name;}''')
change('bool pg(){return now()<drop || now()>=rise;}','bool pg(){return !latched;}')
change('void checkAccess(const char* kind){','''
void latch(const char* point){
 if(!force(point) || tripped)return;
 assert(socketPower && pg());
 tripMs=now();tripped=latched=true;
 edge();
 tick(latency);
 assert(!pg());
}
void release(){
 if(latched){
   assert(socketPower);
   latched=false;
   released=now();
 }
}
void checkAccess(const char* kind){''')
change('   if(now()==drop ||','''   if(socketPower && now()>=hotSince+1)latch("ramp");
   if(now()==drop ||''')
change('if(socketPower){offAt=now();eventLog("off");}','''if(socketPower){offAt=now();eventLog("off");}
 release();''')
change('assert(!socketPower && pg() && media::stable() && !media::valid() && digitalRead(board::sdArmed)==LOW', '''if(powerUps && tripped)assert(now()>=released+180);
#ifndef GR86_SD_CLOCK_PARK
 ++unheld; // high-Z stub challenge. No claim of an observed glitch.
#else
 assert(lowClock && !clkLatch && !pulls);
#endif
 assert(!socketPower && pg() && media::stable() && !media::valid() && digitalRead(board::sdArmed)==LOW''')
change(' if(!SD_MMC.begin(path,true,false,h->max_freq_khz))return 1;', ''' if(!SD_MMC.begin(path,true,false,h->max_freq_khz))return 1;
#ifndef GR86_SD_CLOCK_PARK
 ++setupPull; // original IDF gpio_reset_pin enables a pull-up at this step
#endif
''')
change(' media::gr86_sd_pin_reset(39);\n assert(lowClock', ''' if(!force("missing-remap"))media::gr86_sd_pin_reset(39);
 if(force("routed-strength"))strengths[1]=3;
 assert(lowClock''')
change('   lowClock=true;', '''   if(!socketPower)++parkCount;
   if(force("direction"))return 1;
   lowClock=true;''')
change(' clkLatch=level;', ''' if(force("latch"))return 1;
 clkLatch=level;''')
change(' *d=strengths[pin-38];', ''' if(force(("read-"+std::to_string(pin)).c_str()))return 1;
 *d=strengths[pin-38];''')
change(' strengths[pin-38]=d;', ''' if(force(("drive-"+std::to_string(pin)).c_str()))return 1;
 strengths[pin-38]=force(("weak-"+std::to_string(pin)).c_str())?0:d;''')
change(' assert(pin==39 && lowClock && !clkLatch && !(pulls&2));',''' assert(pin==39 && lowClock && !clkLatch && !(pulls&2));
 if(!socketPower && force("stuck"))return 1;
 if(socketPower && mountAttempts<powerUps && force("dwell-high"))return 1;
 if(socketPower && mountAttempts==powerUps && force("handoff-high"))return 1;
 if(!socketPower && force("park-pg") && parkCount==1)pgLoss(nullptr);
 if(!socketPower && force("park-cd") && parkCount==1)cdLoss(nullptr);''')
change(' assert(mode==GPIO_FLOATING);',''' assert(mode==GPIO_FLOATING);
 if(!socketPower && force("pull"))return 1;''')
change(' checkAccess("slot320");',' checkAccess("slot320");latch("setup");')
change(' checkAccess("init80");',' checkAccess("init80");latch("probe");')
change('   if(media::activeKHz!=320 && scenario=="clock-in-flight")','''   if(media::activeKHz==320)latch("command");else latch("data");
   if(media::activeKHz!=320 && scenario=="clock-in-flight")''')
change(' checkAccess("open");++openAttempts;', ' checkAccess("open");++openAttempts;latch("open");')
change(' checkAccess("write");++writeCount;', ''' checkAccess("write");++writeCount;
 latch(session.load()?"write":"header");''')
change('++syncCount;\n if(scenario=="in-sync"', '''++syncCount;
 latch(session.load()?"sync":"metadata");
 if(scenario=="in-sync"''')
change(' if(fifo.empty()){tick(ticks);return 0;}', ' if(fifo.empty()){latch("idle");tick(ticks);return 0;}')
change('   if(now()>5300)', '   if(now()>6200)')
a+=r"""
int main(int argc,char** argv){
 assert(argc==3);setvbuf(stdout,nullptr,_IONBF,0);
 scenario="parking";point=argv[1];latency=std::stoul(argv[2]);
 recording::identify(0x123456,0xaaaaaf,4);
 recording::begin();
 assert(pgLoss && cdLoss && callback);
 try {callback(nullptr);return 2;} catch(const Finished&){}
 assert(clockMs<started);
 const bool early=force("latch")||force("pull")||force("direction")||force("stuck")
   || point.rfind("drive-",0)==0 || point.rfind("weak-",0)==0 || point.rfind("read-",0)==0;
 const bool late=force("dwell-high")||force("handoff-high")||force("routed-strength")||force("missing-remap");
 if(early || late){
   assert(!healthyUs && !session.load() && !socketPower && !media::valid() && writeErrors==1);
   assert(powerUps==(early?0u:2u));
#ifdef GR86_SD_CLOCK_PARK
   assert(!lowClock && !pulls);
#endif
 }else{
   assert(healthyUs && healthyUs<5000000 && session.load() && media::valid());
   if(force("clean"))assert(powerUps==1 && !tripped);
   else if(force("park-pg") || force("park-cd"))assert(parkCount==2 && powerUps==1);
   else{
     assert(tripped && !latched && released>=tripMs+latency && released<=tripMs+latency+20);
     assert(powerUps==2 && media::trips.load()==1 && attempts[0].sync==0);
   }
 }
#ifdef GR86_SD_CLOCK_PARK
 assert(!unheld && !setupPull);
#else
 assert(unheld==powerUps && setupPull==mountAttempts);
#endif
 printf("RESULT,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",powerUps,mountAttempts,parkCount,
          unheld,setupPull,tripMs,released,released-tripMs,healthyUs.load(),writeErrors.load());
}
"""

stages=("ramp","setup","probe","command","data","open","header","metadata","write","sync","idle")
tests=[("clean",0)]+[(name,lag) for name in stages for lag in ((0,) if name in ("ramp","idle") else (0,20,100,620))]
guard=[(scenario,0) for scenario in ("pull","latch","direction","stuck","park-pg","park-cd","dwell-high",
          "handoff-high","routed-strength","missing-remap")]+[(name+"-"+str(pin),0)
          for name in ("drive","read","weak")for pin in (38,39,41)]
if __name__=='__main__':
    result=io.StringIO()
    writer=csv.writer(result,lineterminator="\n")
    writer.writerow(("input_sha256 stage injected_stall_ms enables mounts parks exposed_stub model_pullups "
                     "trip_ms released_ms to_release_ms first_sync_us errors").split())
    for prev in (True,False):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            tree=pre_park(root)if prev else r.d.F
            sha=json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]
            # The historical control predates GPIO47 on the retained latch.
            historical = a.replace("if(pin==board::sdArmed)return socketPower?HIGH:LOW;", "").replace(
                " && media::stable() && !media::valid() && digitalRead(board::sdArmed)==LOW", " && media::valid()")
            assert "sdArmed" not in historical
            r.build(root,historical if prev else a,tree)
            group=tests if prev else tests+guard
            for name,ms in group:
                folder=root/f"{name}-{ms}"
                folder.mkdir()
                run=subprocess.run([root/"worker",name,str(ms)],cwd=folder,capture_output=True,text=True,timeout=10)
                assert run.returncode==0,(name,ms,run.stderr,run.stdout[-140:])
                line,=[w for w in run.stdout.splitlines() if w.startswith("RESULT,")]
                values=[int(v) for v in line.split(",")[1:]]
                assert len(values)==10
                writer.writerow([sha,name,ms,*values])
            print(sha[:16],len(group),"worker startup and held-PG controls")
    path=here/"parking-HOLD.csv"
    if sys.argv[1:]:
        path.write_text(result.getvalue())
    assert path.read_text()==result.getvalue()
    print("PASS host clock precharge and finite-driver release. No hardware or task-hang bound. HOLD.")
