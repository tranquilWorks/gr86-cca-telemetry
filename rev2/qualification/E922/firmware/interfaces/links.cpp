// Real FIFO, service pump, file worker, COBS framing and both endpoints.
// Stand in for the electrical pins, UART FIFO, RTOS, SD and USB controller.
#include <vector>
#include <algorithm>
#include "frame.h"
#define INPUT_PULLDOWN 3
#define TUSB_DESC_CONFIG_ATT_SELF_POWERED 0x40
static bool dtr=false,connected=false,ready=false;
static unsigned connects=0,disconnects=0;
static size_t room=64;
static std::deque<uint8_t> rx;
static std::vector<uint8_t> tx;
struct USBCDC{
 explicit USBCDC(int i){assert(i==0);}
 void enableReboot(bool v){assert(!v);}
 void setRxBufferSize(int n){assert(n==512);}
 void begin(){}
 int available(){return rx.size();}
 int read(){assert(!rx.empty());int b=rx.front();rx.pop_front();return b;}
 int read(uint8_t* d,size_t n){int k=0;while(n-- && available())d[k++]=read();return k;}
};
struct Link{
 void usbAttributes(int n){assert(n==0x40);}
 void usbPower(int n){assert(n==2);}
 void productName(const char*){}
 bool begin(){return ready;}
} USB;
void tud_disconnect(){connected=false;++disconnects;}
void tud_connect(){assert(hostPower);connected=true;++connects;}
void tud_cdc_n_write_clear(int){}
bool tud_cdc_n_connected(int){return connected&&dtr;}
size_t tud_cdc_n_write_available(int){return room;}
size_t tud_cdc_n_write(int,const uint8_t* p,size_t n){
 assert(connected&&hostPower&&dtr&&n<=64&&n<=room);
 tx.insert(tx.end(),p,p+n);return n;
}
void tud_cdc_n_write_flush(int){}
void vTaskDelete(void*){}
void esp_fill_random(void* d,size_t n){memset(d,0x84,n);}
using uart_port_t=int;
constexpr int UART_NUM_2=2,UART_DATA_8_BITS=8,UART_PARITY_DISABLE=0,UART_STOP_BITS_1=1,
 UART_HW_FLOWCTRL_DISABLE=0,UART_SCLK_DEFAULT=0,UART_PIN_NO_CHANGE=-1,UART_MODE_RS485_HALF_DUPLEX=3;
struct uart_config_t{int baud_rate,data_bits,parity,stop_bits,flow_ctrl,source_clk;};
int uart_driver_install(int p,int a,int b,int,void*,int){assert(p==2&&a==1024&&b==1024);return ESP_OK;}
int uart_param_config(int p,uart_config_t* c){assert(p==2&&c->baud_rate==250000&&c->data_bits==8&&c->parity==0&&c->stop_bits==1);return ESP_OK;}
static bool rtsLow;
static unsigned leadUs;
static std::string trial;
static bool inject,failed,restored;
static unsigned healthyAfter;
int uart_set_rts(int p,int n){
 assert(p==2 && (n==0 || n==1));
 if(!n){
   assert(rtsLow);
   if(inject && trial=="de-fail" && !failed){failed=restored=true;return -1;}
 }
 if(n && failed && !rtsLow){assert(trial=="write-fail" && !restored);restored=true;}
 rtsLow=n==1;
 leadUs=0;
 return ESP_OK;
}
void delayMicroseconds(unsigned t){assert(!rtsLow);leadUs+=t;}
int uart_set_pin(int p,int a,int b,int c,int d){
 assert(p==2&&a==35&&b==36&&c==21&&d==-1);
#ifndef PREVIOUS_LINK
 assert(rtsLow);
#endif
 return ESP_OK;
}
int uart_set_mode(int p,int m){assert(p==2&&m==3);return ESP_OK;}
static uint64_t stop=0,releaseAt=0,endRx=0,minGuard=UINT64_MAX;
static unsigned polls=0,batches=0;
static std::deque<uint8_t> bus;
int uart_wait_tx_done(int,int){return uint64_t(esp_timer_get_time())>=stop?ESP_OK:-1;}
int uart_read_bytes(int,uint8_t* d,size_t n,int){
 int k=0;
 if(uint64_t(esp_timer_get_time())>=endRx)while(n-- && !bus.empty()){d[k++]=bus.front();bus.pop_front();}
 return k;
}
int uart_flush_input(int){bus.clear();return ESP_OK;}
int uart_write_bytes(int,const uint8_t* d,size_t n){
 const uint64_t directionAt=esp_timer_get_time();
#ifndef PREVIOUS_LINK
 assert(!rtsLow && leadUs==16);
 assert(directionAt>=stop && directionAt>=releaseAt);
 if(inject && trial=="write-fail" && !failed){failed=true;return -1;}
 if(failed){assert(restored);++healthyAfter;}
 rtsLow=true;
#endif
 const uint64_t t=directionAt+leadUs;
 assert(t>=stop && t>=releaseAt);
 if(releaseAt){minGuard=std::min(minGuard,directionAt-releaseAt);releaseAt=0;}
 stop=t+40*n;
 wired::Decoder dec; wired::FrameView frame{};
 for(size_t i=0;i<n;++i)assert(dec.feed(d[i],frame)==(i+1==n));
 if(frame.type==REV1_SAMPLE_BATCH)++batches;
 if(frame.type==REV1_COMMAND){
   assert(frame.length==16 && rev1_get_u16(frame.payload+4)==REV1_POLL && rev1_get_u32(frame.payload+8)==12000);
   ++polls;
   uint8_t payload[12]{};
   memcpy(payload,frame.payload,6);
   const unsigned copies=polls==3?2:1; // unexpected reply
   for(unsigned k=0;k<copies;++k){
     wired::Packet packet;
     assert(wired::encode(packet,{REV1_ACK,REV1_FLAG_RESPONSE,polls,stop+240,payload,12}));
     bus.insert(bus.end(),packet.bytes,packet.bytes+packet.length);
   }
   endRx=stop+240+40*bus.size();releaseAt=endRx+4;
 }
 return n;
}
extern "C" DIR* __real_opendir(const char*);
extern "C" DIR* __wrap_opendir(const char* p){assert(!strcmp("/sdcard",p));return __real_opendir(".");}
#include "protocol/ports.cpp"

static void sendRequest(int token,unsigned op,bool partial=false){
 uint8_t payload[24]={1,uint8_t(op)};
 uint8_t type=0x31;
 size_t n=24;
 if(op==2)memcpy(payload+8,"AABBCCDD.GR1",12);
 if(op==4){type=REV1_COMMAND;n=8;memset(payload,0,8);rev1_put_u16(payload+4,REV1_GET_STATUS);}
 rev1_put_u32(payload+(op==4?0:4),token);
 wired::Packet packet;
 assert(wired::encode(packet,{type,REV1_FLAG_REQUEST_REPLY,uint32_t(token),0,payload,uint16_t(n)}));
 rx.insert(rx.end(),packet.bytes,packet.bytes+(partial?12:packet.length));
}
static void cycle(){
 const uint8_t monitor[28]{};
 wired::servicePorts(monitor,1,0,42);
}
static int restore;
static bool unplugged;
void observe(){
 if(now()>1480 && now()%140==0 && activeSession())single();
 if(now()==1100){assert(!connected);hostPower=true;ready=true;cycle();callback(nullptr);}
 if(now()==1105){assert(connected&&connects==1);dtr=true;}
 if(now()==1300)sendRequest(1,4);
 if(now()==1550){inject=true;sendRequest(2,2);}
 if(now()==1800){
   assert(activeSession()==1&&activeMark().first);
   printf("FIRST,");for(auto b:tx)printf("%02x",b);puts("");
   tx.clear();
   if(trial=="fragment")sendRequest(3,2,true);
   else sendRequest(3,2);
   cycle();
   if(trial!="fragment")assert(exchangeFile.phase.load()==1);
 }
 if(now()==1800 && trial=="late")return;
 if(now()==1801 && trial=="partial-tx")room=11;
 if(!unplugged && now()>=1800 && (trial!="partial-tx" || (tx.size()&&exchangeFile.phase.load()==0))){
   if(trial=="vbus")hostPower=false;
   else dtr=false;
   cycle();
   if(trial=="vbus")assert(!connected);
   tx.clear();room=64;unplugged=true;
   restore=now()+(trial=="fast"?0:35);
 }
 if(unplugged && now()==unsigned(restore)){
   hostPower=true;dtr=true;
   if(trial=="slow")sendRequest(5,4);
   else sendRequest(4,0);
 }
 if(trial=="slow"){
   if(now()==2110)assert(rx.empty() && exchangeFile.phase.load()==1); // status during stalled read
   if(now()==2200)sendRequest(4,0);
 }else if(now()==2020)sendRequest(5,4);
 if(now()==2310)sendRequest(6,2);
 cycle();
 if(now()==2420){
   printf("SECOND,");for(auto b:tx)printf("%02x",b);puts("");
   assert(unplugged&&activeSession()==1&&!writeErrors&&polls>=20&&batches>=40&&minGuard>=200);
   assert(wired::unexpectedReplies==1 && connects==(trial=="vbus"?2U:1U));
   if(trial=="de-fail" || trial=="write-fail")assert(failed && restored && healthyAfter>=25);
   printf("UART,%u,%u,%llu,%u\n",polls,batches,(unsigned long long)minGuard,wired::unexpectedReplies);
   throw Finished{};
 }
}
int main(int argc,char** argv){
 assert(argc==2);
 trial=argv[1];scenario=trial=="slow"?"slow":"transfer";drop=3200;rise=3220;
 wired::beginPorts();
 recording::identify(0x123456,0xabcdef,5);
 recording::begin();
 try{callback(nullptr);return 2;}catch(const Finished&){}
}
