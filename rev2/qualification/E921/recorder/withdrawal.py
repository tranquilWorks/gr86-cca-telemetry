"""Exercise CLK withdrawal and nonrecoverable GPIO/driver cleanup from the worker."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import parking
from parking import r, here
from prior import pre_withdraw

adapter=parking.a.split('int main(int argc')[0]


def change(old,new):
    global adapter
    assert adapter.count(old)==1,old
    adapter=adapter.replace(old,new)


change('bool tripped=false,latched=false;',r'''
bool tripped=false,latched=false;
std::string fault;
unsigned lowBefore=0,highZBefore=0,verified=0,readback=0,failed=0,afterPulse=0;
unsigned observe=0,removals=0,offCount=0;
bool preload=false,selected=false;
bool bad(const std::string& name){
 if(fault!=name || failed)return false;
 ++failed;return true;
}''')
# A real PG edge and a complete remove/reseat occur while the controller
# is retired. Neither is a replacement for a safe driver cleanup.
change('   if(now()>6200)',r'''
   if(released && fault!="none"){
     if(now()==released+600){pgLoss(nullptr);++afterPulse;}
     if(now()==released+750){removed=true;cdLoss(nullptr);++removals;}
     if(now()==released+1400)removed=false;
   }
   if(now()>6200)''')
change(' if(force("latch"))return 1;',''' if(socketPower){
   if(bad("withdraw-level"))return 1;
   preload=true;
 }
 if(force("latch"))return 1;''')
change('   if(!socketPower)++parkCount;',r'''
   if(socketPower){
     assert(preload);
     if(bad("withdraw-enable"))return 1;
     selected=true;
   }
   if(!socketPower)++parkCount;''')
change('   if(pin==39)lowClock=false;',r'''
   if(!socketPower && released && bad("release-"+std::to_string(pin)))return 1;
   if(pin==39)lowClock=false;''')
change(' if(!socketPower && force("pull"))return 1;',r'''
 if(socketPower && bad("withdraw-pull"))return 1;
 if(!socketPower && released && bad("float-"+std::to_string(pin)))return 1;
 if(!socketPower && force("pull"))return 1;''')
change(' if(!socketPower && force("stuck"))return 1;',r'''
 if(!socketPower && selected){
   assert(verified==readback+1);
   ++readback;
   if(bad("withdraw-sense"))return 1;
 }
 if(!socketPower && force("stuck"))return 1;''')
change(' if(!socketPower){assert(us==10 && lowClock);return;}',r'''
 if(!socketPower){
   assert(us==10 && lowClock);
   if(selected)++verified;
   return;
 }''')
change('   if(socketPower)assert(socketRequested && lowClock && !clkLatch && !pulls);',r'''
   if(socketPower){
     assert(socketRequested && !clkLatch && !pulls);
     assert(lowClock==bool(!failed));
   }''')
change('if(socketPower){offAt=now();eventLog("off");}',r'''
   if(socketPower){
     assert(!media::armed.load());
     ++offCount;
     if(lowClock)++lowBefore;else ++highZBefore;
     offAt=now();eventLog("off");
   }''')
change('\n  if(pin==39)lowClock=false;',r'''
  if(pin==39){
     if(selected){
       assert(!socketPower && verified==readback && readback);
       selected=false;
     }
     lowClock=false;preload=false;
  }''')
change(' assert(bound.do_transaction(1,nullptr)==ESP_ERR_INVALID_STATE);\n#ifdef GR86_SD_CLOCK_PARK',r'''
 assert(bound.do_transaction(1,nullptr)==ESP_ERR_INVALID_STATE);
 if(bad("unmount-early"))return 1;
#ifdef GR86_SD_CLOCK_PARK''')
change(' SD_MMC.end();return ESP_OK;',r'''
 SD_MMC.end();
 if(bad("unmount"))return 1;
 return ESP_OK;''')
adapter+=r'''
int main(int argc,char** argv){
 assert(argc==3);setvbuf(stdout,nullptr,_IONBF,0);
 point=argv[1];fault=argv[2];scenario="withdrawal";
 recording::identify(0x123456,0x2022112,4);
 recording::begin();
 assert(pgLoss && cdLoss && callback);
 try{callback(nullptr);return 2;}catch(const Finished&){}
 assert(tripped && released && !latched && !setupPull && !unheld && offCount==1);
 assert(verified==readback && afterPulse==removals);
 assert((fault=="none")==!failed);
 uint8_t status[32];storageStatus(status,0);
 uint8_t logging=0,sd=0;uint32_t loss=0,freeKiBnow=0;
 const bool sent=wireStatus(logging,sd,loss,freeKiBnow);
 if(fault=="none"){
    assert(!failed && healthyUs && healthyUs<5000000 && session.load());
    assert(media::valid() && powerUps==2 && writeErrors==0);
 }else{
    assert(failed==1 && !socketPower && powerUps==1 && !media::usable);
    assert(removals==1 && !removed && pg() && !media::valid() && !session.load());
    assert(!hasSync.load() && !hasProgress.load() && !attempts[0].sync.load());
    assert(!healthyUs.load() && fifo.empty());
 }
#ifdef GR86_SD_WITHDRAW_CLOCK
 const bool fallback=fault=="withdraw-pull"||fault=="withdraw-level"||fault=="withdraw-enable";
 assert(lowBefore==unsigned(!fallback) && highZBefore==unsigned(fallback));
 assert(verified==lowBefore);
 if(failed){
    assert(cardState==REV1_SD_IO_ERROR && lastMediaError==ENOTRECOVERABLE && writeErrors==1);
    assert(status[1]==7 && status[2]==REV1_SD_IO_ERROR && status[3]==ENOTRECOVERABLE);
    assert(sent && logging==REV1_LOG_ERROR && sd==REV1_SD_IO_ERROR && loss==rev1_get_u32(status+8));
    assert(!recovering.load() && !seatedRetries.load());
    assert(attemptCount==1 && !lowClock && !pulls);
 }
#else
 assert(highZBefore==1 && !verified && !lowBefore);
 if(failed){
   assert(cardState==probing && !sent && !writeErrors && attemptCount>8);
 }
#endif
 printf("OFF,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",powerUps,attemptCount.load(),
        offCount,lowBefore,highZBefore,readback,failed,afterPulse,removals,unsigned(sent),
        unsigned(status[1]),unsigned(status[2]),unsigned(writeErrors.load()),rev1_get_u32(status+8));
}
'''


def main():
    output=io.StringIO()
    writer=csv.writer(output,lineterminator="\n")
    writer.writerow(("source stage injection requests attempts off low high_z verified faults pg_again "
                     "removals wired_status storage_state sd_state errors losses").split())
    for before in (True,False):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            tree=pre_withdraw(root)if before else r.d.F
            sha=json.loads((tree/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]
            r.build(root,adapter,tree)
            cases=[(stage,"none")for stage in parking.stages]
            for stage in ("open","header","metadata","write","sync","idle"):
                faults=["unmount","unmount-early"]
                faults.extend(f"{kind}-{pin}" for kind in ("release","float")for pin in (38,39,41))
                cases.extend((stage,fault)for fault in faults)
            if not before:
                for stage in parking.stages:
                    cases.extend((stage,"withdraw-"+s)for s in ("pull","level","enable","sense"))
            for stage,fault in cases:
                work=root/f"{stage}-{fault}"
                work.mkdir()
                proc=subprocess.run([root/"worker",stage,fault],cwd=work,capture_output=True,text=True,timeout=10)
                assert proc.returncode==0,(stage,fault,proc.stderr,proc.stdout[-170:])
                row,=[l.split(',')[1:]for l in proc.stdout.splitlines()if l.startswith('OFF,')]
                assert len(row)==14
                writer.writerow([sha,stage,fault,*row])
            print(sha[:16],len(cases),"worker withdrawal challenges")
    path=here/"withdrawal-HOLD.csv"
    if sys.argv[1:]:
        path.write_text(output.getvalue())
    assert path.read_text()==output.getvalue()
    print("PASS low release, fallback, terminal host state across removal and PG. HOLD.")


if __name__=='__main__':
    main()
