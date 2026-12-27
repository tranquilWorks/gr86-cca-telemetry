"""Challenge the actual SD worker with card vetoes invisible to a CPU edge poll.

The adapter supplies *logic* conditions only. Crossing thresholds, latch setup,
recovery, duration, partial power and switch timing require independent proof.
"""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import parking
from parking import r, here

adapter=parking.a.split("int main(int argc")[0]


def edit(old,new):
    global adapter
    assert adapter.count(old)==1,old
    adapter=adapter.replace(old,new)


# Use an otherwise successful physical operation. This is a deliberate
# counterexample to inferring uninterrupted card power from a good return.
edit('bool tripped=false,latched=false;',r'''
bool tripped=false,latched=false;
bool fitted=true,req=false,gate=false,sticky=false,armedOnce=false;
bool storm=false;
unsigned irqLag=0,irqDue=0,delivered=0,withdrawals=0;
unsigned falls=0,preValid=0,restores=0,atShutdown=0;
int result=0;
void deliver();
void selectGate(bool);
''')
edit("bool pg(){return !latched;}",r'''
bool pg(){return !latched;}
void deliver(){
 if(!irqDue || now()<irqDue)return;
 irqDue=0;
 latchLoss(nullptr);
 ++delivered;
}
void selectGate(bool v){
 const bool falling=gate && !v;
 // U803 is clocked once by the delayed request and cleared by either monitor.
 if(!req)sticky=false;
 else if(falling && fitted)sticky=true;
 if(falling)++falls;
 gate=v && !sticky;
 if(sticky && !latched){
   latched=true;
   if(irqLag!=UINT32_MAX){
      assert(!irqDue);
      irqDue=now()+irqLag;
      deliver();
   }
 }
}
''')
i=adapter.index('void latch(const char* point){')
j=adapter.index('void checkAccess(const char* kind){',i)
adapter=adapter[:i]+r'''
void latch(const char* site){
 if(!force(site) || (tripped && !storm))return;
 assert(socketPower && pg() && req && gate);
 if(!tripped)tripMs=now();
 tripped=true;
 const auto generation=session.load();
 selectGate(false);
 assert(!gate && (latched==fitted));
 // The physical condition clears before the next cooperative poll
 // and then chatters. No ISR executes in the omitted-edge controls.
 for(unsigned i=0;i<4;++i){
   selectGate(true);
   if(fitted)assert(!gate && latched && !pg());
   else assert(gate && pg());
   if(i<3)selectGate(false);
 }
 ++withdrawals;
 tick(latency);
 assert(latched==fitted && session.load()==generation);
}
void release(){
 if(latched){
   assert(socketPower && req && sticky);
   if(!released)released=now();
   ++restores;
 }
 if(socketPower)++atShutdown;
 req=false;
 selectGate(false);
 latched=false;
 assert(!gate && !sticky && pg());
}
''' +adapter[j:]
edit('   if(socketPower && now()>=hotSince+1)latch("ramp");',r'''
   deliver();
   if(socketPower && now()==hotSince+1){
      selectGate(false);
      assert(!gate && pg());
      ++preValid;
   }
   if(socketPower && now()==hotSince+83){
      assert(req && !gate && !latched);
      selectGate(true);
      armedOnce=true;
      assert(pg() && gate);
      latch("ramp");
   }''')
edit(' hotSince=now();++powerUps;',r'''
 assert(!req && !gate && !sticky && !latched);
 req=true;
 selectGate(false);
 assert(!sticky && !gate);
 hotSince=now();++powerUps;''')
edit('if(powerUps && tripped)assert(now()>=released+180);',r'''
 if(powerUps && tripped)assert(now()>=offAt+180);''')
edit(' assert(socketPower && pg() && now()>=hotSince+110', ' assert(socketPower && pg() && req && gate && now()>=hotSince+110')
edit('   fifo.push_back(Pending{event(\'P\',0,1),id-1});','')
edit('   if(now()>6200)throw Finished{};', '   if(now()>7800)throw Finished{};')
edit(' latch(session.load()?"sync":"metadata");',r'''
 latch(session.load()?"sync":"metadata");
 if(session.load() && mountAttempts==1 && result){
   assert(force("sync") || force("after"));
   errno=result;
   return -1;
 }''')
edit(' if(fd==fdActive){\n if(!media::valid())', ''' if(fd==fdActive){
 if(force("after") && confirmedFailure && socketPower)latch("after");
 if(!socketPower)''')
edit(' latch(session.load()?"write":"header");',r'''
 latch(session.load()?"write":"header");
 if(force("write") && session.load() && mountAttempts==1 && result){
   errno=result;return -1;
 }''')
# On held PG, close is allowed for reclamation after bus isolation. A
# fault injected during close already follows its pre-call electrical
# test. The card should stay unpowered and every later call must fail.
adapter+=r'''
int main(int argc,char** argv){
 assert(argc==7);setvbuf(stdout,nullptr,_IONBF,0);
 scenario="retained";point=argv[1];latency=std::stoul(argv[2]);
 fitted=std::stoul(argv[3]);irqLag=std::stoul(argv[4]);result=std::stoi(argv[5]);
 storm=std::stoi(argv[6]);
 recording::identify(0x123456,0x20222,4);
 recording::begin();
 assert(pgLoss && cdLoss && callback);
 try {callback(nullptr);return 2;} catch(const Finished&){}
 assert(armedOnce && preValid>=1 && !media::contacts.load());
 assert(!media::trips.load() && delivered>=media::withdrawals.load() && !setupPull && !unheld);
 assert(falls>=withdrawals && restores<=atShutdown && atShutdown<=powerUps);
 auto mark=activeMark();
 assert((tripped && tripMs && withdrawals) != force("clean"));
 if(storm){
   assert(fitted && !mark.first && !healthyUs && !attempts[0].sync.load());
   assert(restores==2 && powerUps==2 && !socketPower && writeErrors==2 && seatedRetries==1);
 }else if(force("after")){
   // A confirmed error retains its media classification even if a
   // card-only loss follows before close completes.
   assert(fitted && result && !attempts[0].sync.load() && writeErrors==1);
   assert(released>=tripMs+latency && released<=tripMs+latency+20);
   if(result==ETIMEDOUT || result==EAGAIN){
     assert(seatedRetries==1 && mountAttempts==2 && slowerMountAttempts==1);
     assert(healthyUs && healthyUs<5000000 && mark.first && hotSince>=released+530);
   }else{
     assert(!healthyUs && !socketPower && !session.load() && !seatedRetries);
     assert(cardState==(result==ENOSPC?REV1_SD_FULL:REV1_SD_IO_ERROR));
     assert(powerUps==1);
   }
 }else if(fitted && tripped){
   assert(restores==1 && released>=tripMs+latency && released<=tripMs+latency+20);
   assert(!attempts[0].sync.load() && writeErrors==1 && seatedRetries==1);
   assert(media::valid() && pg() && !sticky && socketPower && mark.first);
   assert(mark.generation==session.load() && healthyUs && healthyUs<5000000);
   assert(powerUps==2 && hotSince>=released+530);
   assert(delivered==(irqLag!=UINT32_MAX));
 }else{
   assert(media::valid() && !restores && !delivered && healthyUs==attempts[0].sync.load());
   assert(healthyUs && mark.first==healthyUs && powerUps==1);
 }
 uint8_t b[32];storageStatus(b,0);
 if(fitted && (force("sync") || force("write") || force("idle") || force("after"))){
   assert(rev1_get_u32(b+8)==abandoned.load()+unconfirmed.load() && rev1_get_u32(b+8)>0);
   if(!storm && (force("sync") || force("after"))){
     // A delayed card IRQ cannot cut the subsequent lease.
     assert(powerUps<=2 && unconfirmed==50 && abandoned==0);
   }
 }
 assert(!overflow && !offlineAfterStart && !offline);
 const auto durable=recordsWritten.load()-unconfirmed.load()-awaitingSync;
 assert(durable==(mark.first?50u:0u));
 if(!storm)assert(!awaitingSync && fifo.empty() && sequence==durable+rev1_get_u32(b+8));
 printf("CARD,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",
        powerUps,atShutdown,withdrawals,restores,delivered,tripMs,released,attempts[0].sync.load(),
        healthyUs.load(),unsigned(mark.first),writeErrors.load(),seatedRetries.load(),abandoned.load(),
        unconfirmed.load(),unsigned(b[1]),unsigned(b[2]),rev1_get_u32(b+8),sequence,durable);
}
'''


# The retained low is now independent of core PG. No credit for
# a supply interrupt, an unobservable control or an early write.
edit("if(pin==board::sdArmed)return socketPower?HIGH:LOW;",
     "if(pin==board::sdArmed)return gate?HIGH:LOW;")
edit("if(pin==board::coreRailsGood)return pg()?HIGH:LOW;",
     "if(pin==board::coreRailsGood)return HIGH;")


def cases():
    for retained in (0,1):
        yield "clean",0,retained,-1,0,0
        for site in parking.stages:
            for lag in (-1,0,19,175,310,1000) if retained else (-1,):
                for delay in (0,620) if site not in ("ramp","idle") else (0,):
                    yield site,delay,retained,lag,0,0
    import errno
    for fault in (errno.EIO,errno.ENOSPC,errno.EAGAIN,errno.ETIMEDOUT):
        for site in ("sync","write","after"):
            for lag in (-1,0):
                yield site,20,1,lag,fault,0
    for site in ("ramp","command","metadata","write","sync"):
        yield site,100,1,-1,0,1


def main():
    sha=json.loads((r.d.F/"SOURCE_MANIFEST.json").read_bytes())["input_sha256"]
    result=io.StringIO()
    writer=csv.writer(result,lineterminator="\n")
    writer.writerow(("input_sha256 stage stall_ms retained irq_delay_ms errno recurrent enables off_count "
                     "card_faults latch_clears irqs trip_ms request_low_ms interrupted_stamp_us boot_stamp_us "
                     "active_stamp_us errors retries abandoned unconfirmed storage_state sd_state losses captured durable").split())
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        r.build(root,adapter)
        group=list(cases())
        assert len(group)==len(set(group))
        for i,(site,delay,fit,irq,code,storm) in enumerate(group):
            folder=root/str(i)
            folder.mkdir()
            command=(site,delay,fit,irq if irq>=0 else 2**32-1,code,storm)
            run=subprocess.run([root/"worker",*map(str,command)],cwd=folder,capture_output=True,text=True,timeout=10)
            assert run.returncode==0,(command,run.stderr,run.stdout[-380:])
            line,=[w for w in run.stdout.splitlines() if w.startswith("CARD,")]
            values=[int(v)for v in line.split(",")[1:]]
            assert len(values)==19
            writer.writerow([sha,site,delay,fit,irq,code,storm,*values])
    path=here/"card-trip-HOLD.csv"
    if sys.argv[1:]:
        path.write_text(result.getvalue())
    assert path.read_text()==result.getvalue()
    print(sha[:16],len(group),"retained card alarm, missed and delayed IRQ, driver and terminal worker cases")
    print("PASS conditional on physical latch and finite host return. No hardware credit. HOLD.")


if __name__=="__main__":
    main()
