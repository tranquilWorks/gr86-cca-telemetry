// Real worker, real CAN receive & lifecycle, mapper, event group codec,
// storage heartbeat, wired endpoint and BOX. Only emulate peripherals,
// scheduler, physical traffic, phone admission decision and host clock.
#include "../config.h"
#include "driver_loss.h"
#include <cstdio>
#include <stdexcept>
namespace vehicle_test {
enum { TWAI_MODE_LISTEN_ONLY=4, TWAI_STATE_STOPPED=0,TWAI_STATE_RUNNING,TWAI_STATE_BUS_OFF,
       ESP_ERR_TIMEOUT=45,TWAI_ALERT_BUS_OFF=1,TWAI_ALERT_RX_QUEUE_FULL=2,
       TWAI_ALERT_ERR_PASS=4,TWAI_ALERT_BUS_RECOVERED=8,TWAI_ALERT_RECOVERY_IN_PROGRESS=16,
       TWAI_ALERT_ABOVE_ERR_WARN=32,TWAI_ALERT_TX_FAILED=64,TWAI_ALERT_ARB_LOST=128 };
struct twai_general_config_t { int tx,rx,mode,tx_queue_len=3,rx_queue_len=12; unsigned alerts_enabled=0; };
struct twai_status_info_t { unsigned state,msgs_to_rx,rx_missed_count,rx_overrun_count; };
using twai_timing_config_t=unsigned;
using twai_filter_config_t=unsigned;
#define TWAI_GENERAL_CONFIG_DEFAULT(a,b,c) twai_general_config_t{a,b,c}
#define TWAI_TIMING_CONFIG_500KBITS() 500000
#define TWAI_FILTER_CONFIG_ACCEPT_ALL() 1
bool sleepPin=true,installed=false,running=false,subscribed=false;
bool g_profileEnabled=true;
unsigned g_canFilteredCount=0,g_canQueueHighWater=0;
unsigned offers=0,sent=0,busStops=0,attempt=0;
unsigned rxOverruns=0,missed=0,alerts=0,enabledAt=0;
bool readError=false;
std::deque<twai_message_t> inputs;
struct Log : Print { void println(const char*){}; } g_log;
// Explicit output matrix, separate enable bit and pad voltage. Driver
// installation reclaims the TX output on every recovery attempt.
enum : uint32_t { GPIO_FUNC5_OUT_SEL_CFG_REG=10, GPIO_ENABLE_REG=11, GPIO_FUNC5_OUT_SEL_M=0x1ff,
  GPIO_FUNC5_OEN_SEL=1024, GPIO_FUNC5_OEN_INV_SEL=2048, GPIO_FUNC5_OUT_INV_SEL=512, SIG_GPIO_OUT_IDX=256 };
constexpr int GPIO_MODE_INPUT=::GPIO_MODE_INPUT;
uint32_t txRoute=256,txEnabled=0;
bool forced=false;
int digitalRead(int pin){
    assert(pin==15);
    if((scenario=="standby" && now()==1) || (scenario=="standby-after" && attempt==1 && running))return LOW;
    return sleepPin?HIGH:LOW;
}
int gpio_reset_pin(int p){
    assert(p==5 && installed && sleepPin);
    if(scenario=="pin-reset" && attempt==1)return 1;
    txEnabled=0;return ESP_OK;
}
int gpio_set_direction(int p,int mode){
    assert(p==5 && mode==GPIO_MODE_INPUT && sleepPin);
    return scenario=="pin-dir" && attempt==1 ? 1 : ESP_OK;
}
void delayMicroseconds(unsigned n){assert(n==5 && sleepPin);}
int gpio_get_level(int p){assert(p==5);return !(scenario=="tx-low" && attempt==1);}
uint32_t REG_READ(uint32_t a){
    assert(a==GPIO_FUNC5_OUT_SEL_CFG_REG||a==GPIO_ENABLE_REG);
    return a==GPIO_FUNC5_OUT_SEL_CFG_REG?txRoute:txEnabled;
}
void REG_WRITE(uint32_t a,uint32_t v){
    assert(a==10 && v==1280 && sleepPin && installed && !running);
    txRoute=v;
    if(attempt==1){
        if(scenario=="pin-enable")txEnabled=32;
        if(scenario=="pin-oe")txRoute^=2048;
        if(scenario=="pin-data")txRoute^=512;
        if(scenario=="pin-route")txRoute=116;
        if(scenario=="pin-drive")txRoute=256;
    }
}
void digitalWrite(int pin,int v){
    assert(pin==15 && v==int(bool(v)));
    sleepPin=v;
    if(!v){
        assert(installed && running && !txEnabled && txRoute==1280 && gpio_get_level(5)==1);
        if(!enabledAt)enabledAt=now();
    }
}
int twai_driver_install(twai_general_config_t* g,unsigned* freq,unsigned* all){
    assert(sleepPin && !running && g->mode==TWAI_MODE_LISTEN_ONLY && *freq==500000 && *all==1);
    assert(g->tx==5 && g->rx==4 && !g->tx_queue_len && g->rx_queue_len==128);
    ++attempt;
    txRoute=116;txEnabled=32;
    if(scenario=="stale" && attempt==1){installed=true;return ESP_ERR_INVALID_STATE;}
    if(scenario=="retry" && attempt==1)return 47;
    assert(!installed);installed=true;rxOverruns=missed=0;return ESP_OK;
}
int twai_start(){
    assert(installed && sleepPin && !running);
    assert(txRoute==1280 && !txEnabled);
    if(scenario=="reattach" && attempt==1)txRoute=116;
    if(scenario=="start" && attempt==1)return 49;
    running=true;return ESP_OK;
}
int twai_stop(){assert(sleepPin);running=false;++busStops;return ESP_OK;}
int twai_driver_uninstall(){
    assert(!running && sleepPin && installed);
    inputs.clear();installed=false;return ESP_OK;
}
int twai_get_status_info(twai_status_info_t* status){
    assert(installed);
    if(readError){readError=false;return 1;}
    *status={running?TWAI_STATE_RUNNING:TWAI_STATE_STOPPED,unsigned(inputs.size()),missed,rxOverruns};
    return ESP_OK;
}
int twai_read_alerts(uint32_t* value,unsigned wait){
    assert(!wait && installed);
    *value=alerts;alerts=0;return *value?ESP_OK:ESP_ERR_TIMEOUT;
}
int twai_receive(twai_message_t* v,unsigned wait){
    assert(!wait && running && !sleepPin);
    if(inputs.empty())return ESP_ERR_TIMEOUT;
    *v=inputs.front();inputs.pop_front();return ESP_OK;
}
struct RouteDecision{bool allowed;};
RouteDecision routeDecision(unsigned id){++offers;return {subscribed && id==0x40};}
void cacheCanFrame(uint32_t id,bool extended,const uint8_t* data,uint8_t n,uint32_t t){
    assert(id==0x40 && !extended && n==8 && data && subscribed && t==millis());++sent;
}
namespace gjp{constexpr int packetId=0x720;bool selected(){return false;}}
uint32_t micros(){return uint32_t(esp_timer_get_time());}
#include "lifecycle.inc"
unsigned firstCan=0,lastCan=0;
void runBus(unsigned tick,bool cold){
    // Explicitly challenge bus-off during PG loss and queued loss on stop.
    serviceCanStart(millis());
    if(tick%1000==1 && running){
        missed+=2;rxOverruns+=1;
        alerts|=TWAI_ALERT_RX_QUEUE_FULL;
    }
    if(!cold && (tick==6001 || tick==12501)){
        assert(running);
        inputs.push_back({});inputs.push_back({});
        if(tick==6001)alerts|=TWAI_ALERT_BUS_OFF;else readError=true;
    }
    if(scenario=="live-remap" && tick==4510){txRoute=116;forced=true;}
    serviceCanHealth(millis());
    if(scenario=="live-remap" && tick==4510)assert(sleepPin&&!running);
    assert(sleepPin==!g_canRunning);
    subscribed=(scenario=="phone" || (scenario!="alone" && tick%12000>=3000 && tick%12000<8000));
    if(!running){
        uint8_t s[12]{};wired::sample(REV1_CH_RPM,esp_timer_get_time(),s);
        assert(s[2]!=REV1_VALID);
        return;
    }
    if(tick%10==0){
        twai_message_t m{};
        m.identifier=0x40;
        m.data_length_code=8;
        unsigned rpm=1200+(tick/10)%5500;
        rev1_put_u16(m.data+2,rpm);
        // Independent source ordinal for offline recovery.
        rev1_put_u32(m.data+4,tick);
        inputs.push_back(m);
        if(tick%100==0){
            m.identifier=0x710;m.data[0]=42;inputs.push_back(m);
            m.identifier=0x779;inputs.push_back(m);
            m.identifier=0x1ff00;m.extd=1;inputs.push_back(m);
            m.extd=0;m.rtr=1;m.identifier=0x456;inputs.push_back(m);
            m.rtr=0;m.data_length_code=11;inputs.push_back(m);
        }
    }
    serviceCanReceive(millis());
    assert(inputs.empty());
    if(tick%10==0){
        uint8_t s[12]{};
        wired::sample(REV1_CH_RPM,esp_timer_get_time(),s);
        assert(s[2]==REV1_VALID && rev1_get_u32(s+4)==1200+(tick/10)%5500);
        if(!firstCan)firstCan=tick;
        lastCan=tick;
    }
}
}
using namespace vehicle_test;
bool kind(const char* prefix){return scenario.rfind(prefix,0)==0;}
bool isDetect(){return false;}
bool openNow(){return false;}

unsigned duration=0;
unsigned counts=0;
bool oldFile=false;
ConfirmedFixes late;
void observe(){
    unsigned t=now();
    bool cold=scenario!="joined";
    runBus(t,cold);
    if(t%100==0){
        gps::RmcData fix{};
        fix.valid=fix.has_time=fix.has_date=fix.has_latitude=fix.has_longitude=true;
        fix.year=2026;fix.month=8;fix.day=10;
        fix.hour=t/3600000;fix.minute=(t/60000)%60;
        fix.second=(t/1000)%60;fix.millis=t%1000;
        fix.latitude_deg=33.5;fix.longitude_deg=-111.8;
        fix.speed_kmh=95.;fix.course_deg=90.;
        uint64_t at=esp_timer_get_time();
        Record a[3]={utcRecord(at,fix,t/100),positionRecord(at,fix,t/100),
                     velocityRecord(at,fix,t/100)};
        auto lease=captureFix(a);
        PendingFix event;
        event.begin(a[0]);
        Record decision;
        assert(event.finish(at+5,t%1700!=0,decision));
        captureDisposition(decision,lease);
        if(decision[3] && lease)late.remember(decision,lease);
        if(t%4700==200 && t>=4900 && (t-100)%1700){
            Record retract;
            uint32_t mount=0;
            if(late.withdraw(fix,t-100,at+8,retract,mount))captureDisposition(retract,mount);
        }
    }
    if(t%1000==0){
        capture(ppsRecord(esp_timer_get_time(),t>1000?1000000:0,1,t/1000,t>2000));
        captureCan1Diagnostics(esp_timer_get_time(),g_canRxMissedCount.total(),
                     g_canRxOverrunCount.total(),g_canRxDiscardedCount,g_canStatusReadFailures);
    }
    if(t%20==0){
        flex_input::Edge e{uint64_t(esp_timer_get_time()),t/20-1,t==20?0u:20000u,1,0,(t/20)%2==1};
        capture(flexEdgeRecord(e));
    }
    if(t%50==0 && t>=3000){
        uint8_t hb[32]{};
        storageStatus(hb,42);
        if(t>=drop && t<rise)assert(!activeSession());
        if(t>=15000 && !cold)assert(rev1_get_u32(hb+8)>0);
        ++counts;
    }
    if(t==4500){
        // Read an existing closed file concurrently with CAN and streaming.
        uint8_t request[24]{1,2};memcpy(request+8,"AABBCCDD.GR1",12);
        assert(requestFile(request,sizeof request));
    }
    if(t>4500 && !oldFile){
        uint8_t reply[256]{};
        size_t length=collectFile(reply);
        if(length){
            assert(length==40 && !reply[1] && !memcmp(reply+24,"prior-file-proof",16));
            oldFile=true;
        }
        assert(t<4800);
    }
    if(t>=duration && activeSession() && activeMark().first)throw Finished{};
    assert(t<duration+2000);
}
int main(int argc,char** argv){
    assert(argc==3);
    started=clockMs=200;
    scenario=argv[1];duration=std::stoul(argv[2]);
    drop=scenario=="joined"?5993:duration+4000;rise=drop+114;
    identify(0x123456,0xabcdef,5);
    recording::begin();
    assert(callback);
    try{callback(nullptr);return 2;}catch(const Finished&){}
    assert((capacity==16384)==(scenario=="long"));
    assert(firstCan<=1800 && firstCan>0 && lastCan>=duration-12);
    assert(!g_canSlotEvictions && !g_canStaleDropCount);
    assert(offers>0 && g_canFilteredCount>0 && g_canInvalidDlcCount && g_canRtrCount);
    assert(g_virtualIdCollisionCount==2*g_canRtrCount);
    assert(sent==0 ? scenario=="alone" : scenario!="alone");
    assert(g_canRxMissedCount.total()>0 && g_canRxOverrunCount.total()>0);
    assert(!overflow && oldFile && healthyUs && healthyUs<=5000000 && counts>20);
    if(scenario=="live-remap")assert(forced && busStops==1 && g_canFaultCount==1);
    if(scenario=="joined"){
        assert(sessions==2 && offlineAfterStart>0 && g_canBusOffCount==1 && g_canStatusReadFailures==1);
        assert(g_canRxDiscardedCount==4 && busStops==2 && activeMark().first<=(rise+200+5000ULL)*1000);
    }else assert(sessions==1 && !offlineAfterStart && !unconfirmed && !abandoned);
    uint8_t h[32]{};storageStatus(h,42);
    present(rev1_get_u32(h+8),scenario=="joined",true);
    printf("RESULT,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%llu\n",now(),sessions,firstCan,
          enabledAt,attempt,g_canRxCount,g_canFilteredCount,sent,healthyUs.load(),offlineAfterStart,
          overflow,abandoned.load(),unconfirmed.load(),rev1_get_u32(h+8),(unsigned long long)activeMark().first);
}
