"""Inject GPIO faults through the real E9 worker and its bound SD host callback."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

E=Path(__file__).resolve().parents[1]
F=E/'firmware-source/firmware/rev1'
sys.path.insert(0,str(F/'tests'))
import test_storage_worker as storage

if not __debug__ or sys.argv[1:] not in ([],['--write']):
    raise SystemExit('Enable assertions. Use --write only to refresh traces.')

# The acquisition stub supplies fresh samples for every mount. Keep the actual
# worker, producer, clock qualifier, interrupt functions and transaction port.
adapter=storage.FIXTURE
def edit(key,value):
    global adapter
    assert adapter.count(key)==1,key
    adapter=adapter.replace(key,value)

edit("sdmmc_dev_t SDMMC={};","""sdmmc_dev_t SDMMC={};
extern unsigned clockRequest;
extern bool injected;
void edge();
void checkAccess(const char*);""")
edit('int sdmmc_host_do_transaction(int,sdmmc_command_t*){return ESP_OK;}',r'''
unsigned now(){return uint32_t(clockMs-started);}
unsigned drop, rise, fell=0, hotSince=0, offAt=0, sessions=0;
bool injected=false;
bool pg(){return now()<drop || now()>=rise;}
void eventLog(const char* kind){
 printf("%u,%s,%u,%u,%u,%u,%u,%u\n",now(),kind,unsigned(pg()),media::trips.load(),
        media::contacts.load(),unsigned(session.load()),powerUps,healthyUs.load());
}
void edge(){
 if(scenario=="remove-event")cdLoss(nullptr);else pgLoss(nullptr);
 eventLog("loss");
 if(session.load() && scenario!="short-pulse" && scenario!="during-data"){
   const auto old=session.load();
   assert(activeSession()==0);
   uint8_t request[24]={1,0};
   assert(!requestFile(request,sizeof request));
   auto before=fifo.size(); capture(event('P',0,1));assert(fifo.size()==before);
   assert(session.load()==old);
 }
 ++fell;
}
void tick(unsigned duration){
 for(unsigned i=0;i<duration;++i){
   ++clockMs;
   if(now()==drop || (scenario=="chatter" && (now()==652 || now()==666)))edge();
   if(now()==rise)eventLog("return");
   if(now()>5300)throw Finished{};
 }
}
void checkAccess(const char* kind){
 assert(socketPower && pg() && now()>=hotSince+110 && media::valid());
 assert(!fell || now()>=rise+20);
 eventLog(kind);
}
unsigned probed=0,clockRequest=0;
int sdmmc_host_do_transaction(int slot,sdmmc_command_t* cmd){
 assert(slot==1);
 if(cmd){
   assert(clockRequest==320 && probed!=mountAttempts && cmd->opcode==0 && !cmd->arg);
   assert(cmd->flags==SCF_CMD_BC && cmd->timeout_ms==100);
   probed=mountAttempts;
   checkAccess("init80");
   if(scenario=="in-probe" && !injected){injected=true;edge();}
   if(scenario=="probe-status"){cmd->error=1;return ESP_OK;}
   if(scenario=="probe-fail")return 1;
 }else{
   assert(probed==mountAttempts);
   assert(scenario.rfind("probe-",0)!=0);
   checkAccess(media::activeKHz==320?"command":media::activeKHz==10000?"data10":"data20");
   if(media::activeKHz!=320 && scenario=="clock-in-flight")SDMMC.clock.div_factor_n=1;
   if(scenario=="in-command" && !injected){injected=true;edge();}
 }
 return ESP_OK;
}
''')
edit("return ESP_OK; // post-divider fault site",r'''
 clockRequest=khz;
 if(khz==400){
   checkAccess("slot320");
   if(scenario=="probe-slot-fast")SDMMC.clkdiv.div1=20;
   if(scenario=="probe-slot-phase")SDMMC.clock.phase_dout=0;
   if(scenario=="probe-slot-xtal")SDMMC.clock.clk_sel=0;
   if(scenario=="probe-slot-source")SDMMC.clksrc.card1=0;
   if(scenario=="in-setup" && !injected){injected=true;edge();}
 }else if(khz==320){
   checkAccess("program320");
   if(scenario=="probe-clock")return 1;
   if(scenario=="probe-xtal")SDMMC.clock.clk_sel=0;
   if(scenario=="probe-dout")SDMMC.clock.phase_dout=0;
   if(scenario=="probe-din")SDMMC.clock.phase_din=1;
   if(scenario=="probe-core")SDMMC.clock.phase_core=1;
   if(scenario=="probe-slot")SDMMC.clksrc.card1=0;
   if(scenario=="probe-duty")SDMMC.clock.div_factor_h=2;
   if(scenario=="probe-count")SDMMC.clock.div_factor_n=4;
   if(scenario=="probe-old"){
     SDMMC.clock.div_factor_n=SDMMC.clock.div_factor_l=1;
     SDMMC.clock.div_factor_h=0;SDMMC.clkdiv.div1=125;
   }
 }else{
   if(scenario=="clock-set")return 1;
   if(scenario=="clock-old"){
     SDMMC.clock.div_factor_n=SDMMC.clock.div_factor_l=1;
     SDMMC.clock.div_factor_h=0;SDMMC.clkdiv.div1=khz==10000?4:2;
   }
   if(scenario=="clock-divider")SDMMC.clkdiv.div1=1;
 }
 return ESP_OK;
''')
edit("return ESP_OK; // readback fault site",r'''
 if(clockRequest==400 && scenario=="probe-slot-rate")*khz=400;
 if(clockRequest==400 && scenario=="probe-slot-driver")return 1;
 if(clockRequest==320 && scenario=="probe-rate")*khz=400;
 if(clockRequest==320 && scenario=="probe-driver")return 1;
 if(scenario=="clock-rate" && *khz>320)*khz=320;
 return ESP_OK;
''')
edit(" if(bound.set_card_clk(1,h->max_freq_khz)!=ESP_OK)return 3;",r'''
 if(bound.set_card_clk(1,scenario=="clock-wrong"?400:h->max_freq_khz)!=ESP_OK){
   assert(bound.do_transaction(1,nullptr)==ESP_ERR_INVALID_STATE);
   return 3;
 }
 if(scenario=="clock-drift")SDMMC.clock.phase_dout=0;
''')
edit("if(bound.do_transaction(1,nullptr)!=ESP_OK)return 2;", """if(bound.do_transaction(1,nullptr)!=ESP_OK){
   // An SDIO reset failure may be ignored by the library. Its next
   // command must still be blocked for this entire mount attempt.
   assert(bound.do_transaction(1,nullptr)==ESP_ERR_INVALID_STATE);
   return 2;
 }""")
edit('if(pin==board::coreRailsGood)return HIGH;', 'if(pin==board::coreRailsGood)return pg()?HIGH:LOW;')
edit('return (scenario=="normal" ? UINT64_C(200000) : UINT64_C(0xfffe0000))','return UINT64_C(200000)')
edit('if(scenario=="e9")return 0x1234;', 'return openAttempts?0x1234+openAttempts:0xaabbccdd;')
edit(' ++powerUps;', ''' assert(!socketPower && pg() && media::stable() && !media::valid() && digitalRead(board::sdArmed)==LOW && now()>=offAt+150);
 assert(!fell || now()>=rise+20);
 hotSince=now();++powerUps;eventLog("enable");''')
edit('poweredOffAt=clockMs;', 'if(socketPower){offAt=now();eventLog("off");}poweredOffAt=clockMs;')
adapter=adapter[:adapter.index('void delay(unsigned ms){')]+'''void delay(unsigned ms){tick(ms);}
'''+adapter[adapter.index('bool MountedCard::setPins'):]
a=adapter.index(' const bool slow=mountAttempts')
b=adapter.index('void MountedCard::end()',a)
adapter=adapter[:a]+'''
 checkAccess(freq==10000?"mount10":"mount20");
 assert(freq==10000 || freq==20000);
 ++mountAttempts;
 if(scenario=="retry-failed" || (scenario=="retry-good" && mountAttempts==1))return false;
 return true;
}
'''+adapter[b:]
a=adapter.index(' assert(ticks==20);')
b=adapter.index('int xTaskCreate(',a)
adapter=adapter[:a]+'''
 assert(ticks==20);
 if(scenario=="short-pulse" && now()>=998 && now()<1000)tick(20);
 else tick(1);
 if(!media::valid())return 0;
 auto id=session.load();
 assert(id);
 if(id!=sessions){
   assert(id>sessions);sessions=id;produce=0;eventLog("generation");
   fifo.push_back(Pending{event('P',0,1),id-1});
 }
 if(produce++<50){twai_message_t can{};can.identifier=0x321;capture(can);}
 if(fifo.empty()){tick(ticks);return 0;}
 *static_cast<Pending*>(ptr)=fifo.front();fifo.pop_front();return pdTRUE;
}
'''+adapter[b:]
edit(' ++openAttempts;', ' checkAccess("open");++openAttempts;')
edit('if(fd==fdActive){++closes;', '''if(fd==fdActive){
 if(!media::valid()){
   assert(!socketPower && bound.do_transaction(1,nullptr)==ESP_ERR_INVALID_STATE);
   eventLog("close-blocked");
 }
 ++closes;''')
edit(' ++writeCount;', ''' checkAccess("write");++writeCount;
 if(scenario=="in-write" && session.load() && !injected){
   injected=true;edge();errno=EINTR;return -1;
 }''')
edit(' assert(fd==fdActive);++syncCount;', ''' assert(fd==fdActive);checkAccess(session.load()?"data-sync":"header-sync");++syncCount;
 if(scenario=="in-sync" && session.load() && !injected){injected=true;edge();}''')
adapter=adapter[:adapter.index('int main(int argc,char** argv){')]+r'''
int main(int argc,char** argv){
 assert(argc==4);
 scenario=argv[1];drop=std::stoul(argv[2]);rise=std::stoul(argv[3]);
 recording::identify(0x123456,scenario=="reboot"?0xabcdf0:0xabcdef,5);
 recording::begin();
 assert(pgLoss && cdLoss && callback);
 try {callback(nullptr);return 2;} catch(const Finished&){}
 assert(clockMs<started);
 if(scenario=="retry-failed" || scenario.rfind("probe-",0)==0 || scenario.rfind("clock-",0)==0){
   assert(mountAttempts==2 && !socketPower && writeErrors==1 && !session && !healthyUs);
   eventLog("exhausted");return 0;
 }
 assert(healthyUs && healthyUs<5000000 && session.load() && media::valid());
 assert(healthyUs.load()>=(rise+20+110+200)*1000);
 if(scenario=="in-sync" || scenario=="in-write" || scenario=="short-pulse" ||
    scenario=="remove-event" || drop==1600){
   assert(sessions==2 && !attempts[0].sync && attempts[1].sync==healthyUs);
   assert(abandoned.load()>=2);
 }
 if(scenario=="in-command" || scenario=="in-probe" || scenario=="in-setup")assert(!attempts[0].mounted && attempts[1].sync==healthyUs);
 if(scenario=="chatter")assert(fell==3);
 if(drop || scenario.rfind("in-",0)==0)assert(fell);
 eventLog("recovered");return 0;
}
'''

if __name__=='__main__':
    cases=[('normal',0,0),('before-enable',630,700),('during-ramp',640,655),('retry-good',800,940),
           ('during-data',1600,1800),('short-pulse',1000,1001),('chatter',641,642),
           ('in-command',0,0),('in-write',0,0),('in-sync',0,0),('remove-event',1000,1001),('retry-failed',0,0),('reboot',0,0),
           ('in-probe',0,0),('probe-clock',0,0),('probe-rate',0,0),('probe-fail',0,0),('probe-status',0,0)]
    cases+=[('probe-'+v,0,0)for v in ('xtal','dout','din','core','slot','duty','count','old','driver')]
    cases+=[('clock-'+v,0,0)for v in ('set','old','divider','rate','wrong','drift','in-flight')]
    cases+=[('probe-slot-'+v,0,0)for v in ('fast','phase','xtal','source','rate','driver')]
    cases+=[('in-setup',0,0)]
    def record(name,rows):
        p=Path(__file__).with_name(name)
        stream=io.StringIO()
        csv.writer(stream,lineterminator='\n').writerows(rows)
        if sys.argv[1:]:p.write_text(stream.getvalue())
        assert p.read_text()==stream.getvalue(),name

    trace=[['case','worker_ms','event','pg','pg_edges','cd_edges','generation','enable_count','first_data_sync_boot_us']]
    report=[['case','low_ms','return_ms','enables_ms','mounted_calls_ms','sync_boot_us','result']]
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        for name,source in storage.HEADERS.items():
            p=root/name
            p.parent.mkdir(exist_ok=True,parents=True)
            p.write_text(source)
        cmd=['g++','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',
             '-DGR86_E9','-DGR86_SOURCE_ID=0x'+json.loads((F/'SOURCE_MANIFEST.json').read_bytes())['input_sha256'][:16]+'ULL',
             '-I',str(root),'-I',str(storage.SRC)]
        cmd+=['-Wl,--wrap='+k for k in ('open','close','write','fsync','fopen')]
        subprocess.run(cmd+['-x','c++','-','-o',root/'worker'],input=adapter,text=True,check=True)
        for name,low,high in cases:
            w=root/('in-sync' if name=='reboot' else name)
            if name!='reboot':w.mkdir()
            before={p:p.read_bytes() for p in w.glob('*.GR1')}
            if name=='reboot':assert len(before)>=3
            prior=w/'AABBCCDD.GR1'
            if name!='reboot':prior.write_bytes(b'previous session')
            run=subprocess.run([root/'worker',name,str(low),str(high)],cwd=w,stdout=subprocess.PIPE,text=True,timeout=10)
            assert run.returncode==0,name
            assert prior.read_bytes()==b'previous session'
            assert all(p.read_bytes()==b for p,b in before.items())
            if name=='reboot':
                new,=set(w.glob('*.GR1'))-before.keys()
                assert int.from_bytes(new.read_bytes()[40:48],'little')==0xabcdf0
            rows=list(csv.reader(run.stdout.splitlines()))
            assert all(len(row)==8 for row in rows),rows[:1]
            enables=[int(r[0])for r in rows if r[1]=='enable']
            mounts=[int(r[0])for r in rows if r[1].startswith('mount')]
            if low:
                assert all(not low<=int(r[0])<high+20 for r in rows if r[1]in ('open','slot320','program320','init80','command','data10','data20','write','enable','mount10','mount20','data-sync','header-sync'))
            phases=[r[1] for r in rows if r[1] in ('slot320','program320','init80','command')]
            if name.startswith('probe-slot-'):
                assert phases==['slot320']*2
            if name=='in-setup':
                assert phases==['slot320','slot320','program320','init80','command']
            if name=='normal':
                assert phases==['slot320','program320','init80','command']
            if name.startswith('probe-'):
                assert len(mounts)==2 and not any(r[1]=='command' for r in rows)
                assert sum(r[1]=='init80' for r in rows)==(2 if name in ('probe-fail','probe-status') else 0)
            if name.startswith('clock-'):
                assert len(mounts)==2 and [r[1]for r in rows if r[1].startswith('mount')]==['mount20','mount10']
                assert sum(r[1]=='init80' for r in rows)==2 and sum(r[1]=='command' for r in rows)==2
                assert sum(r[1]in ('data10','data20')for r in rows)==(2 if name=='clock-in-flight' else 0)
                assert not any(r[1] in ('open','write','generation')for r in rows)
            if name=='in-probe':
                assert sum(r[1]=='init80' for r in rows)==2 and sum(r[1]=='command' for r in rows)==1
            if name=='normal':assert enables==[639] and mounts==[759] and int(rows[-1][-1])<5000000
            if name=='retry-good':assert len(mounts)==2 and mounts[1]>=high+130
            if name=='short-pulse':assert len(enables)==2 and rows[-1][3]=='1'
            if name=='in-sync':assert any(r[1]=='close-blocked' and int(r[-1])==0 for r in rows)
            trace.extend([name]+r for r in rows)
            report.append([name,low,high,' '.join(map(str,enables)),' '.join(map(str,mounts)),*rows[-1][-1:],rows[-1][1]])
            print(*report[-1])
    record('worker-trace-HOLD.csv',trace)
    record('worker-cases-HOLD.csv',report)
