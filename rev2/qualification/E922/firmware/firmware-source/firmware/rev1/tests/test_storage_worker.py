"""Exercise the production card worker with a deterministic adapter and real host files."""
import contextlib
import io
import json
import struct
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "cca_telemetry/src"
HEADERS = {
    "soc/gpio_reg.h": """
#pragma once
#include <cassert>
#include <cstdint>
enum {GPIO_PIN38_REG,GPIO_PIN41_REG,IO_MUX_GPIO38_REG,IO_MUX_GPIO41_REG,
      GPIO_FUNC179_IN_SEL_CFG_REG,GPIO_FUNC213_IN_SEL_CFG_REG};
constexpr uint32_t GPIO_PIN38_SYNC1_BYPASS_M=0x18,GPIO_PIN38_SYNC2_BYPASS_M=3,
                   GPIO_PIN41_SYNC1_BYPASS_M=0x18,GPIO_PIN41_SYNC2_BYPASS_M=3,
                   GPIO_PIN38_SYNC1_BYPASS_S=3,GPIO_PIN38_SYNC2_BYPASS_S=0;
uint32_t inputRegs[]={0x2004,0x10800,0x1200,0x1200,0x80|38,0x80|41};
unsigned rxWrites[2]={};
unsigned fakeAPB=80000000;
void (*onRxWrite)(int)=nullptr;
uint32_t REG_READ(unsigned reg){assert(reg<6);return inputRegs[reg];}
void REG_WRITE(unsigned reg,uint32_t val){
 assert(reg<2);
 ++rxWrites[reg];
 inputRegs[reg]=val;
 if(onRxWrite)onRxWrite(reg);
}
""",
    "soc/io_mux_reg.h": """
#pragma once
constexpr uint32_t MCU_SEL_M=0x7000,MCU_SEL_S=12,FILTER_EN=0x8000,FUN_IE=0x200,PIN_FUNC_GPIO=1;
""",
    "soc/gpio_sig_map.h": """
#pragma once
constexpr unsigned SDHOST_CCMD_IN_2_IDX=179,SDHOST_CDATA_IN_20_IDX=213;
""",
    "esp_private/esp_clk.h": """
#pragma once
int esp_clk_apb_freq(){return int(fakeAPB);}
""",
    "Arduino.h": """
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LOW 0
#define HIGH 1
class Print {public:template<typename... Args>void printf(const char*,Args...){}};
uint32_t millis();
void delay(unsigned ms);
void pinMode(int,int);
void digitalWrite(int,int);
int digitalRead(int);
""",
    "driver/gpio.h": """
#pragma once
#define IRAM_ATTR
using portMUX_TYPE=int;
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL_ISR(x) ((void)(x))
#define portEXIT_CRITICAL_ISR(x) ((void)(x))
#define portENTER_CRITICAL(x) ((void)(x))
#define portEXIT_CRITICAL(x) ((void)(x))
#define ARDUINO_ISR_FLAG 0
using gpio_num_t=int;
using esp_err_t=int;
enum {GPIO_FLOATING=0,GPIO_MODE_INPUT_OUTPUT=3,GPIO_MODE_INPUT=1};
using gpio_drive_cap_t=int;
constexpr int GPIO_DRIVE_CAP_2=2;
int gpio_set_drive_capability(int,int);
int gpio_get_drive_capability(int,int*);
int gpio_set_pull_mode(int,int);
int gpio_set_level(int,int);
int gpio_set_direction(int,int);
int gpio_get_level(int);
int gpio_reset_pin(int);
enum {ESP_ERR_INVALID_STATE=17,GPIO_INTR_NEGEDGE=2,GPIO_INTR_POSEDGE=1};
inline int gpio_install_isr_service(int){return ESP_ERR_INVALID_STATE;}
int gpio_set_intr_type(int,int);
int gpio_isr_handler_add(int,void(*)(void*),void*);
""",
    "driver/sdmmc_host.h": """
#pragma once
#include <SD_MMC.h>
struct sdmmc_card_t {};
struct sdmmc_command_t {unsigned opcode,arg;int flags,error;unsigned timeout_ms;};
enum {SCF_CMD_BC=32,SCF_RSP_R0=0};
int sdmmc_host_set_card_clk(int,unsigned);
int sdmmc_host_get_real_freq(int,int*);
struct sdmmc_host_t {unsigned flags,max_freq_khz; int(*do_transaction)(int,sdmmc_command_t*); int slot=1; int(*set_card_clk)(int,uint32_t);};
struct sdmmc_slot_config_t {int width,clk,cmd,d0;};
struct esp_vfs_fat_sdmmc_mount_config_t {bool format_if_mount_failed; int max_files;};
#define SDMMC_HOST_DEFAULT() {}
#define SDMMC_SLOT_CONFIG_DEFAULT() {}
enum {SDMMC_HOST_FLAG_1BIT=1,SDMMC_HOST_FLAG_DEINIT_ARG=2};
int sdmmc_host_do_transaction(int,sdmmc_command_t*);
int esp_vfs_fat_sdmmc_mount(const char*,sdmmc_host_t*,sdmmc_slot_config_t*,esp_vfs_fat_sdmmc_mount_config_t*,sdmmc_card_t**);
int esp_vfs_fat_sdcard_unmount(const char*,sdmmc_card_t*);
""",
    "soc/clk_tree_defs.h": "enum soc_periph_sdmmc_clk_src_t {SDMMC_CLK_SRC_PLL160M=6};\n",
    "esp_rom_sys.h": "void esp_rom_delay_us(unsigned);\n",
    "soc/sdmmc_struct.h": """
struct sdmmc_hw_cmd_t {uint32_t card_num=0,update_clk_reg=0,wait_complete=0,volt_switch=0;};
struct sdmmc_dev_t {
 struct {uint32_t val;} clkena;
 union {struct {uint32_t phase_dout:3,phase_din:3,phase_core:3,div_factor_h:4,div_factor_l:4,div_factor_n:4,pad:2,clk_sel:1;};uint32_t val;} clock;
 union {struct {uint32_t card0:2,card1:2;};uint32_t val;} clksrc;
 union {struct {uint32_t div0:8,div1:8;};uint32_t val;} clkdiv;
};
extern sdmmc_dev_t SDMMC;
""",
    "sdmmc_cmd.h": "",
    "sd_protocol_defs.h": "#define MMC_GO_IDLE_STATE 0\n",
    "driver/twai.h": """
#pragma once
#include <cstdint>
struct twai_message_t {uint32_t identifier; unsigned extd,rtr,data_length_code;uint8_t data[8];};
""",
    "SD_MMC.h": """
#pragma once
enum {CARD_NONE=0};
struct MountedCard {
 bool setPins(int,int,int);
 bool begin(const char*,bool,bool,unsigned);
 unsigned cardType(){return 1;}
 void end();
};
extern MountedCard SD_MMC;
""",
    "esp_heap_caps.h": """
#pragma once
#include <cstddef>
#define MALLOC_CAP_SPIRAM 4
#define MALLOC_CAP_8BIT 8
void* heap_caps_malloc(size_t,unsigned);
void heap_caps_free(void*);
""",
    "esp_random.h": "#include <cstdint>\nuint32_t esp_random();\n",
    "esp_timer.h": "#include <cstdint>\nint64_t esp_timer_get_time();\n",
    "esp_vfs_fat.h": "#include <cstdint>\n#define ESP_OK 0\nint esp_vfs_fat_info(const char*,uint64_t*,uint64_t*);\n",
    "freertos/queue.h": """
#pragma once
#include <cstddef>
using QueueHandle_t=void*;
struct StaticQueue_t {};
QueueHandle_t xQueueCreateStatic(unsigned,size_t,uint8_t*,StaticQueue_t*);
unsigned uxQueueMessagesWaiting(QueueHandle_t);
constexpr int pdTRUE=1,pdPASS=1;
inline unsigned pdMS_TO_TICKS(unsigned ms){return ms;}
QueueHandle_t xQueueCreate(unsigned,size_t);
void vQueueDelete(QueueHandle_t);
int xQueueSend(QueueHandle_t,const void*,unsigned);
int xQueueReceive(QueueHandle_t,void*,unsigned);
unsigned uxQueueSpacesAvailable(QueueHandle_t);
int xTaskCreate(void(*callback)(void*),const char*,unsigned,void*,int,void*);
"""
}

FIXTURE = r'''
#include <array>
#include <cassert>
#include <deque>
#include <string>
#include <sys/stat.h>
#include "recording/recorder.cpp"
#include "recording/can2_record.h"

struct Finished {};
std::string scenario;
bool rolling(){return scenario.rfind("roll-",0)==0;}
using namespace recording;
std::deque<Pending> fifo;
unsigned capacity=0;
void* backing=nullptr;
void* heap_caps_malloc(size_t size,unsigned flags) {
 assert(size==16384*sizeof(Pending) && flags==(MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT));
 if(scenario!="psram" && scenario!="no-worker")return nullptr;
 backing=malloc(size);return backing;
}
void heap_caps_free(void* p){if(p){assert(p==backing);free(p);backing=nullptr;}}
QueueHandle_t xQueueCreateStatic(unsigned n,size_t size,uint8_t* p,StaticQueue_t* control){
 assert(n==16384 && size==sizeof(Pending) && p==backing && control);
 capacity=n;return &fifo;
}
unsigned uxQueueMessagesWaiting(QueueHandle_t){return fifo.size();}
void (*callback)(void*)=nullptr;
uint32_t clockMs=0xfffffe00,started=clockMs;
unsigned bulkDequeued=0,largest=0;
bool quietFlush=false,shortBulk=false;
unsigned closes=0,openAttempts=0,syncCount=0,writeCount=0,powerCycles=0,produce=0;
int fdActive=-1,socketPower=0;
unsigned powerUps=0,mountAttempts=0;
uint32_t poweredOffAt=0,poweredOnAt=0;
unsigned releasedPins=0;
bool removed=false,interrupted=false;
MountedCard SD_MMC;
#ifdef GR86_E9
void (*latchLoss)(void*)=nullptr,(*pgLoss)(void*)=nullptr,(*cdLoss)(void*)=nullptr;
int gpio_set_intr_type(int pin,int sense){
 assert(((pin==48 || pin==47) && sense==GPIO_INTR_NEGEDGE)||(pin==10 && sense==GPIO_INTR_POSEDGE));
 return ESP_OK;
}
int gpio_isr_handler_add(int pin,void(*handler)(void*),void*){
 (pin==48?pgLoss:(pin==47?latchLoss:cdLoss))=handler;return ESP_OK;
}
#ifdef GR86_SD_CLOCK_PARK
bool lowClock=false,clkLatch=true;
unsigned pulls=0,handovers=0;
int strengths[]={3,3,3,3};
int gpio_set_drive_capability(int pin,int d){
 assert(!socketPower && (pin==38 || pin==39 || pin==41) && d==2);
 strengths[pin-38]=d;return ESP_OK;
}
int gpio_get_drive_capability(int pin,int* d){
 assert(pin==38 || pin==39 || pin==41);
 *d=strengths[pin-38];return ESP_OK;
}
int gpio_set_pull_mode(int pin,int mode){
 assert(mode==GPIO_FLOATING);
 pulls&=~(1u<<(pin-38));
 return ESP_OK;
}
int gpio_set_level(int pin,int level){
 if(pin==board::sdEnable){assert(!socketPower && level==0);return ESP_OK;}
#ifdef GR86_SD_WITHDRAW_CLOCK
 assert(pin==39 && level==0 && (!socketPower || (socketRequested && !media::armed.load())));
#else
 assert(pin==39 && !socketPower && level==0);
#endif
 clkLatch=level;
 return ESP_OK;
}
int gpio_set_direction(int pin,int mode){
 if(mode==GPIO_MODE_INPUT_OUTPUT){
#ifdef GR86_SD_WITHDRAW_CLOCK
   assert(pin==39 && !clkLatch && !(pulls&2) && (!socketPower || (socketRequested && !media::armed.load())));
#else
   assert(pin==39 && !socketPower && !clkLatch && !(pulls&2));
#endif
   lowClock=true;
 }else{
   assert(mode==GPIO_MODE_INPUT);
   if(pin==39)lowClock=false;
 }
 return ESP_OK;
}
int gpio_get_level(int pin){
 if(pin==47)return digitalRead(pin);
 assert(pin==39 && lowClock && !clkLatch && !(pulls&2));
 return 0;
}
int gpio_reset_pin(int pin){
 assert(socketPower && (pin==38 || pin==41));
 pulls|=1u<<(pin-38);return ESP_OK;
}
#endif
sdmmc_dev_t SDMMC={};
extern "C" void gr86_native_sdmmc_dividers(uint32_t khz,int* h,int* d,soc_periph_sdmmc_clk_src_t* src){
 assert(khz==320 || khz==10000 || khz==20000 || khz==400);
 *src=SDMMC_CLK_SRC_PLL160M;
 *h=khz==20000?8:khz==400?10:2;
 *d=khz==320?125:khz==10000?4:khz==400?20:0;
}
#ifdef GR86_SD_PHASE_BARRIER
extern "C" esp_err_t gr86_native_sdmmc_start(int slot,sdmmc_hw_cmd_t cmd,uint32_t arg){
 assert(slot==1 && !arg && cmd.card_num==1 && cmd.update_clk_reg && cmd.wait_complete);
 return ESP_OK;
}
void esp_rom_delay_us(unsigned us){
#ifdef GR86_SD_CLOCK_PARK
 if(!socketPower){assert(us==10 && lowClock);return;}
#endif
 assert(us==10 && (SDMMC.clkena.val&0xffff)==0 && SDMMC.clock.phase_dout==4);
}
int updateBarrier(int slot){
 sdmmc_hw_cmd_t cmd{};
 cmd.card_num=slot;cmd.update_clk_reg=1;cmd.wait_complete=1;
 return sdmmc_host_start_command(slot,cmd,0);
}
#endif
int sdmmc_host_set_card_clk(int slot,unsigned khz){
 assert(slot==1 && socketPower && (khz==400 || khz==320 || khz==10000 || khz==20000));
#ifdef GR86_SD_PHASE_BARRIER
 SDMMC.clkena.val&=~2u;
 if(updateBarrier(slot)!=ESP_OK)return 1;
#endif
 int h=0,d=0;soc_periph_sdmmc_clk_src_t source;
 sdmmc_host_get_clk_dividers(khz,&h,&d,&source);
 const bool slow=khz==320 || khz==400;
 assert(source==SDMMC_CLK_SRC_PLL160M && h==(slow?10:khz==10000?16:8) && d==(slow?25:0));
 SDMMC.clock.val=0;
 SDMMC.clock.clk_sel=1; SDMMC.clock.phase_dout=1;
 SDMMC.clock.div_factor_n=SDMMC.clock.div_factor_l=h-1;
 SDMMC.clock.div_factor_h=h/2-1;
 SDMMC.clksrc.card1=1;SDMMC.clkdiv.div1=d;
#ifdef GR86_SD_PHASE_BARRIER
 if(updateBarrier(slot)!=ESP_OK)return 1;
 SDMMC.clkena.val|=0x20002;
 if(updateBarrier(slot)!=ESP_OK)return 1;
 assert(SDMMC.clock.phase_dout==(khz==20000?4u:1u));
#endif
 return ESP_OK; // post-divider fault site
}
int sdmmc_host_get_real_freq(int slot,int* khz){
 assert(slot==1 && socketPower && SDMMC.clksrc.card1==1);
 int h=SDMMC.clock.div_factor_l+1,d=SDMMC.clkdiv.div1;
 *khz=160000/h/(d?2*d:1);
 return ESP_OK; // readback fault site
}
int sdmmc_host_do_transaction(int,sdmmc_command_t*){return ESP_OK;}
sdmmc_host_t bound{};
int esp_vfs_fat_sdmmc_mount(const char* path,sdmmc_host_t* h,sdmmc_slot_config_t* s,
 esp_vfs_fat_sdmmc_mount_config_t* cfg,sdmmc_card_t** card){
 static sdmmc_card_t storage;
 assert(h->flags==3 && s->width==1 && cfg->max_files==5 && !cfg->format_if_mount_failed);
 assert(SD_MMC.setPins(s->clk,s->cmd,s->d0));
 bound=*h;
 if(!SD_MMC.begin(path,true,false,h->max_freq_khz))return 1;
#ifdef GR86_SD_CLOCK_PARK
 assert(lowClock && !(pulls&2));
 media::gr86_sd_pin_reset(39);
 assert(lowClock && !(pulls&2));
 lowClock=false;
 ++handovers;
 media::gr86_sd_pin_reset(38);
 media::gr86_sd_pin_reset(41);
#endif
 if(sdmmc_host_set_card_clk(1,400)!=ESP_OK)return 1;
 if(bound.do_transaction(1,nullptr)!=ESP_OK)return 2;
 if(bound.set_card_clk(1,h->max_freq_khz)!=ESP_OK)return 3;
 if(bound.do_transaction(1,nullptr)!=ESP_OK)return 4;
 *card=&storage;return ESP_OK;
}
int esp_vfs_fat_sdcard_unmount(const char*,sdmmc_card_t*){
 assert(bound.do_transaction(1,nullptr)==ESP_ERR_INVALID_STATE);
#ifdef GR86_SD_CLOCK_PARK
 media::gr86_sd_pin_reset(39);
 media::gr86_sd_pin_reset(38);
 media::gr86_sd_pin_reset(41);
 assert(!lowClock && !pulls);
#endif
 SD_MMC.end();return ESP_OK;
}
#endif
uint32_t millis(){return clockMs;}
int64_t esp_timer_get_time(){return (scenario=="normal" ? UINT64_C(200000) : UINT64_C(0xfffe0000))+uint32_t(clockMs-started)*1000ULL;}
uint32_t esp_random(){if(scenario=="e9")return 0x1234;if(scenario.rfind("seated-",0)==0)return 0x1234+openAttempts;return openAttempts ? 0x1234 : 0xaabbccdd;}
int esp_vfs_fat_info(const char*,uint64_t* total,uint64_t* free){*total=4096*1024;*free=1024*1024;return 0;}
int digitalRead(int pin){
 if(pin==board::sdArmed)return socketPower?HIGH:LOW;
 if(pin==board::coreRailsGood)return HIGH;
 assert(pin==board::sdDetectN);
 const uint32_t elapsed=clockMs-started;
 if(scenario=="retry-removed" && mountAttempts==1 && !socketPower && uint32_t(clockMs-poweredOffAt)>=15 && uint32_t(clockMs-poweredOffAt)<75)return HIGH;
 if(scenario=="detect-bounce" && elapsed>=607 && elapsed<643)return HIGH;
 if(scenario=="power-bounce" && elapsed>=647 && elapsed<682)return HIGH;
 return removed?HIGH:LOW;
}
void digitalWrite(int pin,int v){assert(pin==board::sdEnable);if(v==HIGH){
 assert(releasedPins==7 && uint32_t(clockMs-poweredOffAt)>=150 && uint32_t(clockMs-started)>=630);
#ifdef GR86_SD_CLOCK_PARK
 assert(lowClock && !clkLatch && !pulls);
#endif
 poweredOnAt=clockMs;
 ++powerUps;
 }else {assert(releasedPins==7);
#ifdef GR86_SD_WITHDRAW_CLOCK
   if(socketPower)assert(socketRequested && lowClock && !clkLatch && !pulls);
#endif
   poweredOffAt=clockMs;}socketPower=v;}
void pinMode(int pin,int mode){
 if(mode==INPUT){
#ifdef GR86_SD_CLOCK_PARK
  if(pin==39)lowClock=false;
  if(pin==39 || pin==38 || pin==41)pulls&=~(1u<<(pin-38));
#endif
  if(pin==board::sdClock)releasedPins|=1;
  if(pin==board::sdCommand)releasedPins|=2;
  if(pin==board::sdData0)releasedPins|=4;
 }
}
void delay(unsigned ms){
#ifdef GR86_E9
 // A task delay can lose the first partial millisecond. Exercise that
 // uncertainty at the end of a long power-on dwell. The worker still
 // has to observe its complete programmed minimum before first access.
 if(socketPower && ms==5 && uint32_t(clockMs-poweredOnAt)==110)--ms;
#endif
 clockMs+=ms;
 if(scenario=="retry-failed" && mountAttempts==2 && ms==100)throw Finished{};
 if(scenario.rfind("seated-",0)==0){
   if(powerCycles>=2 && (ms==100 || ms==150))throw Finished{};
   return;
 }
 if((powerCycles || mountAttempts) && openAttempts && (ms==100 || ms==150))throw Finished{};
}
bool MountedCard::setPins(int a,int b,int c){return a==39&&b==38&&c==41;}
bool MountedCard::begin(const char* path,bool oneBit,bool format,unsigned freq){
 assert(std::string(path)=="/sdcard"&&oneBit&&!format&&socketPower);
 const bool slow=mountAttempts==1 && (scenario.rfind("seated-",0)==0 || scenario=="retry-good" || scenario=="retry-failed");
 assert(freq==(slow?10000u:20000u));
 if(slow && scenario.rfind("seated-",0)==0)assert(uint32_t(clockMs-poweredOffAt)>=500);
 ++mountAttempts;
#ifdef GR86_E9
 // Reserve nonzero bus time for the synthetic preamble and enumeration.
 // No physical SD latency claim is made by this fixture.
 ++clockMs;
#endif
 if(scenario=="retry-failed" || (scenario.rfind("retry-",0)==0 && mountAttempts==1))return false;
 if(scenario=="detect-bounce")assert(uint32_t(clockMs-started)>=643+50);
 if(scenario=="power-bounce")assert(uint32_t(clockMs-started)>=682+50);
 return true;
}
void MountedCard::end(){++powerCycles;}
QueueHandle_t xQueueCreate(unsigned n,size_t size){assert(n==256&&size==sizeof(Pending));capacity=n;return &fifo;}
void vQueueDelete(QueueHandle_t){}
unsigned uxQueueSpacesAvailable(QueueHandle_t){return capacity-fifo.size();}
int xQueueSend(QueueHandle_t,const void* sample,unsigned ticks){
 assert(!ticks);if(fifo.size()>=capacity)return 0;
 fifo.push_back(*static_cast<const Pending*>(sample));return pdTRUE;
}
int xQueueReceive(QueueHandle_t,void* ptr,unsigned ticks){
 if(!ticks){
   assert(!session.load());
   if(fifo.empty())return 0;
   *static_cast<Pending*>(ptr)=fifo.front();fifo.pop_front();return pdTRUE;
 }
 assert(ticks==20);
 if(scenario=="roll-bulk"){
   if(bulkDequeued==166 && !quietFlush){clockMs+=150;quietFlush=true;return 0;}
   if(++bulkDequeued%16==0)++clockMs;
 }else ++clockMs;
 if(rolling()){
   if(fifo.empty()){clockMs+=150;removed=true;return 0;}
   *static_cast<Pending*>(ptr)=fifo.front();fifo.pop_front();return pdTRUE;
 }
 assert(session.load()!=0);
 if(!produce)fifo.push_back(Pending{event('P',0,1),99}); // Earlier mount's queued item.
 if(produce<(scenario.rfind("seated-",0)==0 ? (mountAttempts==1 ? 25u : 65u) : scenario=="aligned" ? 70u : 20u)){
   twai_message_t can{};can.identifier=0x321;can.data_length_code=2;
   can.data[0]=produce;can.data[1]=0x86;capture(can);++produce;
 }
 if(scenario=="remove" && produce==5)removed=true;
 if(fifo.empty()){
   clockMs+=ticks;
   if(scenario.rfind("seated-",0)==0){if(mountAttempts>=2 && uint32_t(clockMs-started)>3500)removed=true;}
   else if(uint32_t(clockMs-started)>1800)removed=true;
   return 0;
 }
 *static_cast<Pending*>(ptr)=fifo.front();fifo.pop_front();return pdTRUE;
}
int xTaskCreate(void(*entry)(void*),const char*,unsigned,void*,int,void*){if(scenario=="no-worker")return 0;callback=entry;return pdPASS;}
extern "C" int __real_open(const char*,int,...),__real_close(int),__real_fsync(int);
extern "C" ssize_t __real_write(int,const void*,size_t);
extern "C" int __wrap_open(const char* path,int flags,...){
 assert(std::strncmp(path,"/sdcard/",8)==0 && (flags&(O_CREAT|O_EXCL))==(O_CREAT|O_EXCL));
 ++openAttempts;
 if(scenario=="roll-nospace" && std::string(path).substr(16)==".001"){errno=ENOSPC;return -1;}
 int fd=__real_open(path+8,flags,0600);if(fd>=0)fdActive=fd;return fd;
}
extern "C" int __wrap_close(int fd){
 if(fd==fdActive){++closes;fdActive=-1;}
 const int rc=__real_close(fd);
 if(scenario=="roll-close" && closes==1){errno=EIO;return -1;}
 return rc;
}
extern "C" int __wrap_fsync(int fd){
 assert(fd==fdActive);++syncCount;
 if(scenario=="roll-bulk")clockMs+=11;
 if((scenario=="roll-sync" && syncCount==2)||(scenario=="roll-header" && syncCount==3)){
   errno=EIO;return -1;
 }
 if(scenario=="seated-sync" && mountAttempts==1 && syncCount==2){errno=ETIMEDOUT;return -1;}
 if((scenario=="sync" && syncCount==2)||(scenario=="header" && syncCount==1)){errno=EIO;return -1;}
 return __real_fsync(fd);
}
extern "C" ssize_t __wrap_write(int fd,const void* p,size_t size){
 if(fd!=fdActive)return __real_write(fd,p,size);
 ++writeCount;
 if((scenario=="seated-data" && mountAttempts==1 && writeCount==3) ||
    (scenario=="seated-persistent" && lseek(fd,0,SEEK_CUR)>=32)){
   errno=ETIMEDOUT;return -1;
 }
 if(scenario=="roll-bulk"){
   const off_t pos=lseek(fd,0,SEEK_CUR);
   assert(size<=4096);
   if(size>512 && !shortBulk){
     assert(pos%512==0 && size%512==0);
     if(!interrupted){clockMs+=19;interrupted=true;errno=EINTR;return -1;}
     clockMs+=9;largest=size;shortBulk=true;return __real_write(fd,p,79);
   }
   // writeAll retries the 79-byte prefix at the exact remainder offset.
   if(pos%32==15)assert(shortBulk && size==largest-79);
   else if(size>512){assert(pos%512==0);largest=std::max<unsigned>(largest,size);}
 }
 if(scenario=="aligned"){
   const off_t position=lseek(fd,0,SEEK_CUR);
   assert(position>=0 && (position%512)+size<=512);
   if(position>=32 && position<2048)assert((position%512)+size==512);
 }
 if(scenario=="short"){
   if(!interrupted){interrupted=true;errno=EINTR;return -1;}
   size=std::min<size_t>(size,7);
 }
 if(scenario=="roll-zero" && lseek(fd,0,SEEK_CUR)>=32){errno=ENOSPC;return 0;}
 if(scenario=="full" || scenario=="roll-torn"){
   off_t pos=lseek(fd,0,SEEK_CUR);
   if(pos>=72){errno=ENOSPC;return -1;}
   size=std::min<size_t>(size,72-pos);
 }
 return __real_write(fd,p,size);
}
extern "C" FILE* __real_fopen(const char*,const char*);
extern "C" FILE* __wrap_fopen(const char* path,const char* mode){
 assert(!strncmp(path,"/sdcard/",8) && !strcmp(mode,"rb"));
 return __real_fopen(path+8,mode);
}
int main(int argc,char** argv){
 assert(!FileExchange::legal("000000AA.GR1",170));
 assert(!FileExchange::legal("000000AA.001",170));
 assert(!FileExchange::legal("../000AA.GR1",0));
 assert(FileExchange::legal("000000AB.100",170));
 auto savedState=cardState.load();uint8_t hb[32];
 cardState=REV1_SD_READY;storageStatus(hb,0);assert(hb[1]==1);
 hasSync=hasProgress=true;synced=advanced=checkedSpace=clockMs;freeKiB=123;
 clockMs+=600;storageStatus(hb,42);assert(hb[1]==2 && rev1_get_u32(hb+24)==42);
 clockMs+=801;storageStatus(hb,42);assert(hb[1]==4);
 recovering=true;storageStatus(hb,0);assert(hb[1]==3);
 clockMs=started;hasSync=hasProgress=recovering=false;freeKiB=UINT32_MAX;
 cardState=savedState;
 assert(argc==2);scenario=argv[1];recording::begin();
 if(scenario=="no-worker"){assert(!callback&&!backing&&!queue&&!queueDepth&&writeErrors==1);return 0;}
 assert(callback);
#ifdef GR86_E9
 assert(pgLoss && cdLoss);
 if(scenario=="e9" || scenario=="capacity" || scenario=="psram"){
   // Isolated file and capacity fixtures bypass the worker.
   assert(latchLoss && !socketPower && !media::arm());
   socketPower=HIGH;
   assert(media::arm());
 }
#endif
 if(scenario=="e9"){
    assert(board::pcbProfile==7);
    recording::identify(0x123456,0xabcdef,5);
    uint32_t family=0,seed=123;
    int fd=createFile(family);
    assert(fd>=0 && family==0x1234 && writeHeader(fd,10000,seed,family));
    analog::Sample sig{},ref{};
    sig.present=ref.present=true;sig.startUs=10000;ref.startUs=10100;sig.code=123;ref.code=234;
    OilInputs sampled={12000,11,sig,ref,49.5f,false};
    sig.startUs=14000;sig.code=345;
    Record group[3];sampled.describe(group,.2f);
    group[2]=oilRecord(15500,0,480,sampled.age(sampled.signal,15500),0x612);
    for(unsigned i=0;i<3;i++){
       rev1_put_u32(group[i].data()+4,i);seed=sealChained(group[i],seed);
       assert(writeAll(fd,group[i].data(),32));
    }
    assert(nextSegment(fd,family,1,10000,seed));assert(!close(fd));
    uint8_t cmd[24]={1,2},reply[256];
    memcpy(cmd+8,"00001234.GR1",12);
    session=5;
    assert(requestFile(cmd,24));exchangeFile.handle(5,0x1234);
    assert(collectFile(reply)==24 && reply[1]==1);
    assert(requestFile(cmd,24));exchangeFile.handle(5,0x2345);
    assert(collectFile(reply)==184 && reply[1]==0 && !memcmp(reply+24,"GH2",3));
    assert(requestFile(cmd,24));exchangeFile.handle(5,0x2345);session=6;
    assert(collectFile(reply)==24 && reply[1]==1);
    return 0;
 }

 twai_message_t offlineCan{};capture(offlineCan);assert(offline==1);
 if(scenario=="capacity" || scenario=="psram"){
   assert(queueDepth==(scenario=="psram"?16384u:256u));
   Record fix[3]{};
   assert(!captureFix(fix));
   session.store(6);
   assert(captureFix(fix)==6 && fifo.size()==3);
   session.store(7);
   captureDisposition(fix[0],6);
   captureDisposition(fix[0],0);
   assert(fifo.size()==3);
   assert(captureFix(fix)==7);
   captureDisposition(fix[0],7);
   assert(fifo.size()==7 && fifo.back().session==7);
   fifo.clear();
   Record group[7]{};for(unsigned i=0;i<capacity-6;++i)capture(event('P',0,1));
   captureCan2Group(group,7);
   assert(overflow==7&&fifo.size()==capacity-6);
   fifo.pop_front();const uint32_t first=sequence;captureCan2Group(group,7);
   assert(fifo.size()==capacity&&overflow==7);
   for(unsigned i=0;i<7;++i){
     auto& item=fifo[capacity-7+i];assert(item.session==7 && rev1_get_u32(item.sample.data()+4)==first+i);
   }
   return 0;
 }
 if(scenario=="roll-can-diagnostics"){
   uint32_t family=0;int file=createFile(family);assert(file>=0 && writeHeader(file,1234567,initialChainSeed(family,1234567)));
   const uint64_t missed=UINT64_C(0x100000002);
   captureCan1Diagnostics(100,missed,0,0,1);assert(fifo.empty());
   session.store(7);
   captureCan1Diagnostics(150,0,0,0,0);assert(fifo.empty());
   captureCan1Diagnostics(200,missed,0,0,1);assert(fifo.size()==2);
   captureCan1Diagnostics(250,missed,0,0,1);assert(fifo.size()==2);
   unsigned depth=capacity;capacity=2;
   captureCan1Diagnostics(300,missed,9,5,1);assert(overflow==2 && fifo.size()==2);
   capacity=depth;
   captureCan1Diagnostics(400,missed,9,5,1);assert(fifo.size()==4);
   assert(writeSession(file,7,family,1234567));assert(recordsWritten==4);
   assert(::close(file)==0);session.store(0);removed=false;
   session.store(8);captureCan1Diagnostics(500,missed,9,5,1);
   assert(fifo.size()==4 && fifo.front().session==8);
   return 0;
 }
 if(scenario=="calibration-capacity"){
   session.store(7);oil::Calibration cal{};
   for(unsigned i=0;i<capacity-2;++i)capture(event('P',0,i));
   auto oilSample=oilRecord(42,32,UINT16_MAX,123,0);
   captureOil(oilSample,cal,1);
   assert(overflow==5 && fifo.size()==capacity-1 && fifo.back().sample[1]=='O');
   fifo.clear();
   captureOil(oilSample,cal,1);assert(fifo.size()==6 && fifo.front().sample[1]=='K');
   captureOil(oilSample,cal,1);assert(fifo.size()==7 && fifo.back().sample[1]=='O');
   session.store(8);captureOil(oilSample,cal,1);assert(fifo.size()==13 && fifo[7].sample[1]=='K');
   for(unsigned i=7;i<13;++i)assert(fifo[i].session==8);
   return 0;
 }
 if(scenario=="roll-calibration"){
   uint32_t family=0;int file=createFile(family);assert(file>=0 && writeHeader(file,1234567,initialChainSeed(family,1234567)));
   session.store(7);oil::Calibration cal{};
   captureOil(oilRecord(45,32,UINT16_MAX,123,0),cal,1);
   cal.crc=0xcafefade;cal.deviceId=42;
   for(auto* channel:{&cal.signal,&cal.excitation}){
     channel->points=3;channel->raw[1]=4;channel->volts[1]=5;channel->maxError=.01f;
   }
   cal.signal.volts[0]=.125f;
   assert(!oil::ready(cal)); // Previous arbitrary snapshot is invalid for the E922 front end.
   cal.signal={{.29761905f,2.67857143f},{.5f,4.5f},.0025f,3};
   cal.excitation={{2.91975f,3.03275f},{4.905f,5.095f},.0025f,3};
   assert(oil::ready(cal));
   cal.pressurePoints=3;cal.ratio0=.085f;cal.ratio150=.915f;
   captureOil(oilRecord(49,0,425,125,cal.crc),cal,2);
   captureOil(oilRecord(60,0,435,130,cal.crc),cal,2);
   assert(writeSession(file,7,family,1234567,10));assert(close(file)==0);
   assert(!abandoned && !overflow && recordsWritten==13);
   return 0;
 }
 if(scenario=="roll-bulk"){
   uint32_t family=0;int file=createFile(family);
   assert(file>=0 && writeHeader(file,1234567,initialChainSeed(family,1234567)));
   session.store(7);capacity=600;
   for(unsigned i=0;i<553;++i){twai_message_t f{};f.identifier=0x321;f.data_length_code=2;
     f.data[0]=i&255;f.data[1]=i>>8;capture(f);}
   assert(writeSession(file,7,family,1234567,255) && close(file)==0);
   assert(!overflow && !abandoned && recordsWritten==553 && writeErrors==0);
   assert(quietFlush && shortBulk && interrupted && largest==4096);
   assert(maxWriteUs==28000 && maxSyncUs==11000);
   return 0;
 }
 if(rolling()){
   uint32_t family=0;int file=createFile(family);
   assert(file>=0 && family==0x1234 && writeHeader(file,1234567,initialChainSeed(family,1234567)));
   session.store(7);
   auto classical=[](unsigned i){twai_message_t f{};f.identifier=0x321;f.data_length_code=1;f.data[0]=i;capture(f);};
   const unsigned before=scenario=="roll-exact" ? 10 : 14;
   for(unsigned i=0;i<before;++i)classical(i);
   Can2Frame frame{};frame.id=0x318;frame.flags=fdFormat|bitRateSwitch;frame.dlc=15;frame.size=64;
   for(unsigned i=0;i<64;++i)frame.data[i]=i;
   Record encoded[7];
   unsigned n=can2Records(frame,1234,1,false,encoded);assert(n==7);captureCan2Group(encoded,n);
   for(unsigned i=0;i<14;++i)classical(before+i);
   const bool ok=writeSession(file,7,family,1234567,18);
   const int failure=errno;
   assert(session==7);
   session.store(0);
   Pending pending;
   while(xQueueReceive(queue,&pending,0)==pdTRUE)++abandoned;
   if(file>=0)assert(close(file)==0);
   assert(fdActive==-1);
   if(scenario=="roll-normal" || scenario=="roll-exact"){
     assert(ok && !abandoned && recordsWritten==before+21);
   }else{
     assert(!ok && abandoned+recordsWritten==before+21);
     assert(recordsWritten==((scenario=="roll-zero" || scenario=="roll-torn") ? 0u : before));
     const int expected=scenario=="roll-collision"?EEXIST:(scenario=="roll-nospace" || scenario=="roll-torn")?ENOSPC:EIO;
     assert(failure==expected);
   }
   return 0;
 }
 try{callback(nullptr);return 2;}catch(const Finished&){}
 if(scenario.rfind("seated-",0)==0){
   assert(seatedRetries==1 && slowerMountAttempts==1 && mountAttempts==2);
   assert(!socketPower && !session.load() && closes==2);
   assert(lastMediaError==ETIMEDOUT && writeErrors==(scenario=="seated-persistent"?2u:1u));
   return 0;
 }
 if(scenario.rfind("retry-",0)==0){
   const bool removedDuringDischarge=scenario=="retry-removed";
   assert(!socketPower && !session.load() && powerUps==2 && powerCycles==2 && mountAttempts==2);
   assert(slowerMountAttempts==(removedDuringDischarge?0u:1u));
   assert(interruptedInsertions==(removedDuringDischarge?1u:0u));
   assert(lastMountClockKHz==(removedDuringDischarge?20000u:10000u));
   if(scenario=="retry-failed"){
     assert(mountFailures==2 && writeErrors==1 && cardState==REV1_SD_IO_ERROR && !openAttempts);
   }else{
     assert(attemptCount==2 && attempts[0].access && !attempts[0].mounted && !attempts[0].data && attempts[1].mounted);
     assert(mountFailures==1 && !writeErrors && openAttempts==2 && closes==1 && recordsWritten==20);
   }
   return 0;
 }
 assert(!slowerMountAttempts && !mountFailures && lastMountClockKHz==20000);
 assert(!socketPower && session.load()==0 && closes==1 && openAttempts==2 && mountAttempts==1);
 assert(powerUps==(scenario=="power-bounce"?2u:1u) && powerCycles==powerUps);
 if(scenario=="power-bounce" || scenario=="detect-bounce"){
   assert(interruptedInsertions==1 && !writeErrors && recordsWritten==20);
 }else assert(!interruptedInsertions);
 if(scenario=="full")assert(cardState==REV1_SD_FULL && abandoned==produce+1 && recordsWritten==0 && writeErrors==1);
 if(scenario=="header")assert(cardState==REV1_SD_IO_ERROR && !produce && recordsWritten==0);
 if(scenario=="normal" || scenario=="sync" || scenario=="header"){
   assert(workerUs && enableUs && cardUs);
   if(scenario=="header")assert(!dataUs);
   if(scenario!="normal")assert(!healthyUs);
   else {
     assert(workerUs==200000 && enableUs>=workerUs+634000 && cardUs>=enableUs+22000);
     const auto& a=attempts[0];
     assert(attemptCount==1 && a.detect>=workerUs+604000 && a.enable>=a.detect+32000);
     assert(a.access>=a.enable+22000 && a.mounted==cardUs && a.data==dataUs && a.sync==healthyUs);
     printf("worker,detect,enable,access,mount,write,sync\n%u,%u,%u,%u,%u,%u,%u\n",
       workerUs.load(),a.detect.load(),a.enable.load(),a.access.load(),a.mounted.load(),a.data.load(),a.sync.load());
     assert(dataUs && healthyUs>dataUs && dataUs>=cardUs && healthyUs<5000000);
   }
 }
 if(scenario=="sync")assert(cardState==REV1_SD_IO_ERROR && recordsWritten==20 && syncCount==2);
 if(scenario=="normal" || scenario=="short" || scenario=="aligned")assert(removed && !writeErrors && abandoned==1 && recordsWritten==(scenario=="aligned" ? 70u : 20u) && syncCount>=2);
 if(scenario=="short")assert(interrupted && writeCount>90);
 if(scenario=="remove")assert(!writeErrors && abandoned==6 && recordsWritten==0);
}
'''


class StorageWorker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        for name, source in HEADERS.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source)
        cls.exe = root / "worker"
        args = ["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                "-DGR86_LEGACY_BASE", "-DGR86_SOURCE_ID=0x8601ULL", "-I", str(root), "-I", str(SRC)]
        args.extend("-Wl,--wrap=" + fn for fn in ("open", "close", "write", "fsync","fopen"))
        subprocess.run(args + ["-x", "c++", "-", "-o", str(cls.exe)], input=FIXTURE.encode(), check=True)

        cls.e9=root/"e9"
        args[args.index("-DGR86_LEGACY_BASE")]="-DGR86_E9"
        subprocess.run(args+["-x","c++","-","-o",str(cls.e9)],input=FIXTURE.encode(),check=True)

    def test_e9_header_offload_and_oil_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([self.e9,"e9"],cwd=tmp,check=True,timeout=8)
            path=Path(tmp)/"00001234.GR1"
            result=subprocess.run([sys.executable,str(BASE/"tools/read_session.py"),"--family",str(path)],
                                  capture_output=True,check=True)
            header,identity,row=map(json.loads,result.stdout.splitlines())
            part=subprocess.run([sys.executable,str(BASE/'tools/read_session.py'),str(path.with_suffix('.001'))],
                                capture_output=True,check=True)
            _,continuation=map(json.loads,part.stdout.splitlines())
            self.assertEqual(continuation['boot'],identity['boot'])
            self.assertEqual(header["board_profile"],7)
            self.assertEqual(identity["boot"],"0000000000abcdef")
            self.assertEqual(continuation["segment"],1)
            self.assertEqual(row["filter"]["signal_code"],123)
            self.assertEqual(row["inputs"]["signal_us"],10000)
            self.assertEqual(row["adc_age_us"],5500)
            self.assertEqual(row["filter"]["raw_psi"],49.5)
            self.assertEqual(row["psi"],48)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_can_driver_counts_survive_queue_pressure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([self.exe, "roll-can-diagnostics"], cwd=root, check=True, timeout=8)
            path, = root.glob("*.GR1")
            command = [sys.executable, str(BASE / "tools/read_session.py"), str(path), "--family"]
            result = subprocess.run(command, check=True, capture_output=True)
            rows = [json.loads(line) for line in result.stdout.splitlines()][1:]
            self.assertEqual([(row["counter"], row["boot_total"], row["mono_us"]) for row in rows],
                             [("rx_missed", 2**32 + 2, 200), ("status_read_failures", 1, 200),
                              ("fifo_overrun", 9, 400), ("restart_discarded", 5, 400)])
            timing = json.loads(subprocess.run(command + ["--timing"], check=True, capture_output=True).stdout)
            self.assertEqual(timing["sequence_gap_events"], 1)
            self.assertEqual(timing["can1_driver_counters"]["rx_missed"]["last_boot_total"], 2**32 + 2)
            good = path.read_bytes()
            for offset, value in ((3, 4), (24, 1), (3, 3)):
                row = bytearray(good[32:64])
                row[offset] = value
                struct.pack_into("<I", row, 28, zlib.crc32(good[4:8] + row[:28]))
                path.write_bytes(good[:32] + row)
                self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)

    def test_calibration_snapshots_and_recovery(self):
        sys.path.insert(0, str(BASE / "tools"))
        import read_session
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([self.exe, "calibration-capacity"], cwd=root, check=True, timeout=5)
            (root / "AABBCCDD.GR1").write_bytes(b"previous session")
            subprocess.run([self.exe, "roll-calibration"], cwd=root, check=True, timeout=5)
            first, second = (root / "00001234.GR1"), (root / "00001234.001")
            self.assertEqual((first.stat().st_size, second.stat().st_size), (7*32, 8*32))
            output = io.StringIO()
            with first.open("rb") as source:
                self.assertEqual(read_session.read_family(first, source, None, output), 0)
            rows = [json.loads(line) for line in output.getvalue().splitlines()]
            self.assertEqual([row["kind"] for row in rows], ["header", "oil_calibration", "oil",
                                                            "oil_calibration", "oil", "oil"])
            empty, fitted = rows[1], rows[3]
            self.assertFalse(empty["device_bound"] or empty["ready"])
            self.assertEqual(empty["signal"]["max_error_V"], -1)
            self.assertTrue(fitted["ready"] and fitted["device_bound"])
            self.assertEqual(fitted["signal_points"], 3)
            self.assertEqual(fitted["model_version"], 7)
            def single(value):
                return struct.unpack("<f", struct.pack("<f", value))[0]
            self.assertEqual(fitted["signal"], dict(adc_V=[single(.29761905), single(2.67857143)],
                             connector_V=[.5, 4.5], max_error_V=single(.0025)))
            self.assertEqual(fitted["excitation"], dict(adc_V=[single(2.91975), single(3.03275)],
                             connector_V=[single(4.905), single(5.095)], max_error_V=single(.0025)))
            self.assertAlmostEqual(fitted["ratio_150_psi"], .915)
            self.assertEqual(fitted["calibration_crc32"], rows[4]["calibration_crc32"])
            for reading, preceding in ((rows[2], empty), (rows[4], fitted), (rows[5], fitted)):
                self.assertEqual(reading["calibration_snapshot"],
                                 {key: preceding[key] for key in ("calibration_crc32", "sequence", "mono_us", "ready")})
            raw = second.read_bytes()
            samples = raw[-2 * 32:]

            def read_oils(stream, family=None):
                data = io.StringIO()
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(read_session.read(io.BytesIO(stream), None, data, family=family), 0)
                return [item for item in map(json.loads, data.getvalue().splitlines()) if item["kind"] == "oil"]

            def continuation(body, seed):
                # Construct a valid independent continuation so a deliberately
                # omitted calibration can exercise the coefficient lookup.
                head = bytearray(raw[:32])
                struct.pack_into("<I", head, 4, seed)
                struct.pack_into("<I", head, 28, zlib.crc32(head[:28]))
                data = bytearray(head)
                for offset in range(0, len(body), 32):
                    payload = body[offset:offset+28]
                    seed = zlib.crc32(struct.pack("<I", seed) + payload)
                    data += payload + struct.pack("<I", seed)
                return bytes(data)

            standalone = read_oils(continuation(samples, 1234))
            self.assertEqual([item["calibration_snapshot"] for item in standalone], [None, None])
            self.assertEqual(standalone[0]["psi"], rows[4]["psi"])
            state = read_session.FamilyState()
            read_oils(first.read_bytes(), state)
            self.assertIsNone(read_oils(continuation(samples, state.chain), state)[0]["calibration_snapshot"])
            state = read_session.FamilyState()
            read_oils(raw[:-32], state)
            linked, = read_oils(continuation(samples[-32:], state.chain), state)
            self.assertEqual(linked["calibration_snapshot"], rows[4]["calibration_snapshot"])
            with contextlib.redirect_stderr(io.StringIO()):
                for cut in range(33, 6*32):
                    prefix = io.BytesIO()
                    self.assertEqual(read_session.read(io.BytesIO(raw[:cut]), prefix, None), 1)
                    self.assertEqual(prefix.getvalue(), raw[:32])
                for field in (0, 3, 4, 8, 28):
                    damaged = bytearray(raw)
                    index = 64
                    damaged[index+field] ^= 1
                    if field != 28:
                        struct.pack_into("<I", damaged, index+28, zlib.crc32(raw[index-4:index] + damaged[index:index+28]))
                    prefix = io.BytesIO()
                    self.assertEqual(read_session.read(io.BytesIO(damaged), prefix, None), 1)
                    self.assertEqual(prefix.getvalue(), raw[:32])

    def test_backlogged_multisector_writes_and_rollover(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([self.exe, "roll-bulk"], cwd=root, check=True, timeout=8)
            first, = root.glob("*.GR1")
            segments = [first] + sorted(root.glob("*.0*"))
            self.assertEqual([p.stat().st_size // 32 for p in segments], [255, 255, 46])
            result = subprocess.run([sys.executable, str(BASE / "tools/read_session.py"),
                                     str(first), "--family"], capture_output=True, check=True)
            rows = [json.loads(line) for line in result.stdout.splitlines()][1:]
            self.assertEqual([r["sequence"] for r in rows], list(range(1, 554)))
            self.assertEqual([r["data_hex"] for r in rows],
                             [i.to_bytes(2, "little").hex() for i in range(553)])

    def test_chained_sector_replacement_and_continuation(self):
        sys.path.insert(0, str(BASE / "tools"))
        import read_session
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([self.exe, "roll-bulk"], cwd=root, check=True, timeout=8)
            first, = root.glob("*.GR1")
            second = first.with_suffix(".001")
            a, b = first.read_bytes(), second.read_bytes()
            self.assertEqual(a[:3], b"GH2")
            self.assertEqual(b[4:8], a[-4:])
            # Distinct valid sectors from this very file cannot change places.
            for replacement in (a[1024:1536], b[512:1024]):
                corrupted = a[:512] + replacement + a[1024:]
                prefix = io.BytesIO()
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(read_session.read(io.BytesIO(corrupted), prefix, None), 1)
                self.assertEqual(prefix.getvalue(), a[:512])
            # A separately valid header declaring a different predecessor must
            # end the family's recovered prefix at the last complete segment.
            header = bytearray(b[:32])
            header[4] ^= 1
            struct.pack_into("<I", header, 28, zlib.crc32(header[:28]))
            second.write_bytes(header+b[32:])
            prefix = io.BytesIO()
            with first.open("rb") as f, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(read_session.read_family(first, f, prefix, None), 1)
            self.assertEqual(prefix.getvalue(), a)
            # A substituted valid legacy CAN sector at the start of a .GR1
            # cannot downgrade the normal single-file CLI to headerless mode.
            plain = a[32:60]
            legacy = plain + struct.pack("<I", zlib.crc32(plain))
            command = [sys.executable, str(BASE / "tools/read_session.py")]
            first.write_bytes(legacy)
            rejected = subprocess.run(command+[str(first)], capture_output=True)
            self.assertEqual(rejected.returncode, 1)
            self.assertFalse(rejected.stdout)
            gc1 = first.with_suffix(".GC1")
            gc1.write_bytes(legacy)
            allowed = subprocess.run(command+[str(gc1)], capture_output=True, check=True)
            self.assertEqual(json.loads(allowed.stdout)["kind"], "can1")

    def test_segment_rotation(self):
        modes = ("roll-normal", "roll-exact", "roll-collision", "roll-nospace", "roll-close",
                 "roll-sync", "roll-header", "roll-torn", "roll-zero")
        for mode in modes:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "AABBCCDD.GR1").write_bytes(b"previous session")
                collision = root / "00001234.001"
                if mode == "roll-collision":
                    collision.write_bytes(b"existing segment")
                subprocess.run([self.exe, mode], cwd=root, check=True, timeout=5)
                self.assertEqual((root / "AABBCCDD.GR1").read_bytes(), b"previous session")
                ordered = [root / "00001234.GR1"]
                if mode == "roll-collision":
                    self.assertEqual(collision.read_bytes(), b"existing segment")
                else:
                    ordered.extend(sorted(root.glob("00001234.0*")))
                rows = []
                for file in ordered:
                    self.assertLessEqual(file.stat().st_size, 18 * 32)
                    result = subprocess.run([sys.executable, str(BASE / "tools/read_session.py"), str(file)],
                                            capture_output=True, check=False, timeout=5)
                    self.assertEqual(result.returncode, int(mode == "roll-torn"), result.stderr)
                    decoded = [json.loads(row) for row in result.stdout.splitlines()]
                    self.assertEqual(decoded[0]["kind"], "header")
                    rows.extend(decoded[1:])
                if mode in ("roll-normal", "roll-exact"):
                    before = 10 if mode == "roll-exact" else 14
                    self.assertEqual([f.stat().st_size // 32 for f in ordered],
                                     [18, 15] if mode == "roll-exact" else [15, 18, 5])
                    self.assertEqual(rows[before]["kind"], "can2")
                    self.assertEqual(rows[before]["data_hex"], bytes(range(64)).hex())
                    self.assertEqual([row["sequence"] for row in rows],
                                     list(range(1, before + 2)) + list(range(before + 8, before + 22)))
                else:
                    count = 0 if mode == "roll-zero" else 1 if mode == "roll-torn" else 14
                    self.assertEqual([row["sequence"] for row in rows], list(range(1, count + 1)))

    def test_recover_segment_family(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AABBCCDD.GR1").write_bytes(b"previous session")
            subprocess.run([self.exe, "roll-normal"], cwd=root, check=True, timeout=5)
            first = root / "00001234.GR1"
            cmd = [sys.executable, str(BASE / "tools/read_session.py"), str(first), "--family"]
            recovered = root / "recovered.GR1"
            result = subprocess.run(cmd + ["--recover", str(recovered)], capture_output=True, check=True)
            self.assertFalse(result.stderr)
            rows = [json.loads(row) for row in result.stdout.splitlines()]
            self.assertEqual(len(rows), 30)
            self.assertEqual(sum(r["kind"] == "header" for r in rows), 1)
            mid, last = root / "00001234.001", root / "00001234.002"
            self.assertEqual(recovered.read_bytes(), first.read_bytes() + mid.read_bytes()[32:] + last.read_bytes()[32:])
            standalone = subprocess.run(cmd[:2] + [str(recovered)], capture_output=True, check=True)
            self.assertEqual(standalone.stdout, result.stdout)
            ambiguous = root / "00001234.003"
            self.assertEqual(subprocess.run(cmd + ["--recover", str(ambiguous)], capture_output=True).returncode, 2)
            self.assertFalse(ambiguous.exists())
            original = mid.read_bytes()
            mid.unlink()
            gap = subprocess.run(cmd, capture_output=True)
            self.assertEqual(gap.returncode, 1)
            self.assertIn(b"missing segment", gap.stderr)
            mid.write_bytes(b"")
            self.assertIn(b"missing GR1 header", subprocess.run(cmd, capture_output=True).stderr)
            mismatched = bytearray(original)
            mismatched[16] ^= 1
            mismatched[28:32] = zlib.crc32(mismatched[:28]).to_bytes(4, "little")
            mid.write_bytes(mismatched)
            self.assertIn(b"inconsistent segment", subprocess.run(cmd, capture_output=True).stderr)
            wrong_mount = bytearray(original)
            wrong_mount[8] ^= 1
            wrong_mount[28:32] = zlib.crc32(wrong_mount[:28]).to_bytes(4, "little")
            mid.write_bytes(wrong_mount)
            self.assertIn(b"inconsistent segment", subprocess.run(cmd, capture_output=True).stderr)
            mid.write_bytes(original[:-1])
            torn = subprocess.run(cmd, capture_output=True)
            self.assertEqual(torn.returncode, 1)
            self.assertIn(b"stopped in 00001234.001", torn.stderr)
            self.assertFalse(any(json.loads(line).get("sequence", 0) > 31 for line in torn.stdout.splitlines()))

    def test_seated_retry(self):
        for mode in ("seated-sync", "seated-data", "seated-persistent"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                subprocess.run([self.exe, mode], cwd=root, check=True, timeout=6)
                first, second = sorted(root.glob("*.GR1"))
                for path in (first, second):
                    result = subprocess.run([sys.executable, BASE / "tools/read_session.py", "--family", path],
                                            capture_output=True, check=True)
                    rows = [json.loads(line) for line in result.stdout.splitlines()]
                    self.assertEqual(rows[0]["kind"], "header")
                    if path == second and mode != "seated-persistent":
                        sequences = [row["sequence"] for row in rows[1:]]
                        self.assertGreater(len(sequences), 1)
                        self.assertEqual(sequences, sorted(set(sequences)))

    def test_worker_and_reader(self):
        for mode in ("normal", "retry-good", "retry-failed", "retry-removed", "detect-bounce", "power-bounce", "aligned", "short", "full", "sync", "header", "remove", "capacity", "psram", "no-worker"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                previous = root / "AABBCCDD.GR1"
                previous.write_bytes(b"previous session")
                subprocess.run([self.exe, mode], cwd=tmp, check=True, timeout=5)
                self.assertEqual(previous.read_bytes(), b"previous session")
                if mode in ("capacity", "psram", "no-worker", "retry-failed"):
                    continue
                file = root / "00001234.GR1"
                result = subprocess.run([sys.executable, str(BASE / "tools/read_session.py"), str(file)],
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode, int(mode == "full"), result.stderr)
                rows = [json.loads(line) for line in result.stdout.splitlines()]
                self.assertEqual(rows[0]["kind"], "header")
                count = {"header": 0, "remove": 0, "full": 1, "aligned": 70}.get(mode, 20)
                self.assertEqual(len(rows) - 1, count)
                self.assertTrue(all(row["kind"] == "can1" for row in rows[1:]))
                self.assertEqual([row["sequence"] for row in rows[1:]], list(range(1, count + 1)))


if __name__ == "__main__":
    unittest.main()
