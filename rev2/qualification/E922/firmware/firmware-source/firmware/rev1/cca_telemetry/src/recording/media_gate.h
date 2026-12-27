#pragma once
// One worker owns the mount, FAT and socket. The GPIO service only changes
// spinlock-protected counters in internal RAM. A delivered edge invalidates a lease even
// if the line is back high before the task next runs.
#ifdef GR86_E9
#include <driver/gpio.h>
#include <driver/sdmmc_host.h>
#include <sdmmc_cmd.h>
#include <sd_protocol_defs.h>
#include "sd_dividers.h"
#else
#include <SD_MMC.h>
#endif
namespace recording {
namespace media {
constexpr unsigned readyMs=110;
#ifdef GR86_E9
portMUX_TYPE edgeLock=portMUX_INITIALIZER_UNLOCKED;
struct EdgeCount {
  uint32_t value=0;
  __attribute__((always_inline)) void latch(){
    portENTER_CRITICAL_ISR(&edgeLock);
    ++value;
    portEXIT_CRITICAL_ISR(&edgeLock);
  }
  uint32_t load(){
    portENTER_CRITICAL(&edgeLock);
    const uint32_t n=value;
    portEXIT_CRITICAL(&edgeLock);
    return n;
  }
} trips,contacts,withdrawals;
std::atomic<uint32_t> qualified{0}, seated{0}, beforePower{0};
// Only the worker issues a new lease. Other callers can invalidate
// the one they sampled, even if they were suspended during a GPIO read.
uint32_t nextLease=0;
std::atomic<uint32_t> armed{0};
sdmmc_card_t* card=nullptr;
bool usable=true;
void IRAM_ATTR trip(void*) {trips.latch();}
void IRAM_ATTR removeCard(void*) {contacts.latch();}
void IRAM_ATTR lostLatch(void*) {
  // U803 retains a card fault until the next power request. An interrupt
  // left pending by shutdown must not cancel an already healthy new card.
  if (armed.load(std::memory_order_relaxed) &&
      !gpio_get_level(gpio_num_t(board::sdArmed))) withdrawals.latch();
}
bool install(){
  pinMode(board::sdArmed, INPUT);
  pinMode(board::coreRailsGood, INPUT);
  const auto err=gpio_install_isr_service(ARDUINO_ISR_FLAG);
  if(err!=ESP_OK && err!=ESP_ERR_INVALID_STATE)return false;
  const auto pg=gpio_num_t(board::coreRailsGood),cd=gpio_num_t(board::sdDetectN);
  const auto gate=gpio_num_t(board::sdArmed);
  return gpio_set_intr_type(gate,GPIO_INTR_NEGEDGE)==ESP_OK &&
         gpio_isr_handler_add(gate,lostLatch,nullptr)==ESP_OK &&
         gpio_set_intr_type(pg,GPIO_INTR_NEGEDGE)==ESP_OK &&
         gpio_isr_handler_add(pg,trip,nullptr)==ESP_OK &&
         gpio_set_intr_type(cd,GPIO_INTR_POSEDGE)==ESP_OK &&
         gpio_isr_handler_add(cd,removeCard,nullptr)==ESP_OK;
}
void startDwell(){
  armed.store(0);
  qualified.store(trips.load());
  seated.store(contacts.load());
  beforePower.store(withdrawals.load());
}
bool sourceStable(){
  return digitalRead(board::coreRailsGood)==HIGH && digitalRead(board::sdDetectN)==LOW &&
         trips.load()==qualified.load() && contacts.load()==seated.load();
}
bool stable(){
  return sourceStable() && withdrawals.load()==beforePower.load();
}
bool isolationReleased(){
  // U803 stays cleared after a trip. A lost or late edge must still veto I/O.
  return digitalRead(board::sdArmed)==HIGH && stable();
}
bool valid(){
  auto lease=armed.load();
  if(!lease)return false;
  if(isolationReleased())return armed.load()==lease;
  // An old PG or contact sample must never disarm a later insertion.
  armed.compare_exchange_strong(lease,0);
  return false;
}
bool arm(){
  if(++nextLease==0)++nextLease;
  armed.store(usable && isolationReleased()?nextLease:0);
  return valid();
}
void inhibit(){armed.store(0);}

#define GR86_SD_CLOCK_PARK 1
// Drive LOW on the host CLK stub before U806 can pass clock edges.
// Keep the gate input defined during the socket ramp. Do this before GPIO42 rises and
// keep the output asserted for the entire powered waiting interval.
constexpr auto clkPin=gpio_num_t(board::sdClock);
bool expectClock=false;
constexpr gpio_num_t sdPads[]={clkPin,gpio_num_t(board::sdCommand),gpio_num_t(board::sdData0)};
bool driveValid(){
  for(auto pad:sdPads){
    gpio_drive_cap_t drive{};
    if(gpio_get_drive_capability(pad,&drive)!=ESP_OK || drive!=GPIO_DRIVE_CAP_2)return false;
  }
  return true;
}
bool parkClock(){
  clockRouted=expectClock=false;
  for(auto pad:sdPads)
    if(gpio_set_drive_capability(pad,GPIO_DRIVE_CAP_2)!=ESP_OK)return false;
  if(!driveValid() || gpio_set_pull_mode(clkPin,GPIO_FLOATING)!=ESP_OK ||
     gpio_set_level(clkPin,0)!=ESP_OK ||
     gpio_set_direction(clkPin,GPIO_MODE_INPUT_OUTPUT)!=ESP_OK)return false;
  esp_rom_delay_us(10);
  return gpio_get_level(clkPin)==0;
}

// Only the pinned sdmmc_host.c object calls this shim. Its matrix setup
// otherwise calls gpio_reset_pin(), which forces a weak pull-up before
// disabling output. Instead hand the driven zero straight to its output
// direction and matrix connection. A missing handoff blocks clock setup.
// Keep normal active CMD/DAT configuration. During teardown restore
// each of the three pins to a disconnected input with both pulls off.
extern "C" esp_err_t gr86_sd_pin_reset(gpio_num_t pin){
  if(pin==clkPin && expectClock){
    expectClock=false;
    clockRouted=valid() && driveValid() && gpio_get_level(clkPin)==0;
    return clockRouted?ESP_OK:clockFault();
  }
  if(pin==clkPin)clockRouted=false;
  else if((pin!=board::sdData0 && pin!=board::sdCommand) ||
          (clockRouted && valid()))return gpio_reset_pin(pin);
  if(gpio_set_direction(pin,GPIO_MODE_INPUT)!=ESP_OK ||
     gpio_set_pull_mode(pin,GPIO_FLOATING)!=ESP_OK){
    usable=false;
    return clockFault();
  }
  return ESP_OK;
}
// ESP-IDF 5.5 probes SDIO with CMD52 before its CMD0. On the S3,
// the driver's CMD0 requests the controller's 80-clock initialization
// sequence. Issue one first at 320 kHz, away from the 400 kHz ceiling.
// Only the storage task touches this state. The probe's caller can
// ignore failures, so a failed attempt stays blocked through unmount.
enum class Probe { fresh, failed, ready };
Probe probe=Probe::failed;
uint32_t requestedKHz=0,activeKHz=0;
bool clockReadback(int slot){
  int actual=0;
  return clockPattern(slot,activeKHz) && sdmmc_host_get_real_freq(slot,&actual)==ESP_OK &&
         actual==int(activeKHz);
}
bool programClock(int slot,uint32_t khz){
  if(slot!=1)return false;
  activeKHz=khz;
  return valid() && sdmmc_host_set_card_clk(slot,khz)==ESP_OK &&
         valid() && clockReadback(slot) && valid();
}
esp_err_t dataClock(int slot,uint32_t khz){
  if(probe==Probe::ready && khz==requestedKHz && programClock(slot,khz))return ESP_OK;
  // A clock/configuration fault is a media failure. Do not label it
  // a power loss or bypass the one-retry terminal lock.
  probe=Probe::failed;
  return ESP_ERR_INVALID_STATE;
}
bool startup(int slot){
  probe=Probe::failed;
  activeKHz=320;
  if(!valid() || !clockReadback(slot) || !programClock(slot,320))return false;
  sdmmc_command_t idle{};
  idle.opcode=MMC_GO_IDLE_STATE;
  idle.flags=SCF_CMD_BC | SCF_RSP_R0;
  idle.timeout_ms=100;
  if(!valid() || sdmmc_host_do_transaction(slot,&idle)!=ESP_OK ||
     idle.error!=ESP_OK || !valid() || !clockPattern(slot,activeKHz))return false;
  probe=Probe::ready;
  return true;
}
// esp_vfs_fat_sdmmc_mount copies this host into the card. Even an internal
// FAT retry, cache eviction or implicit f_close sync must pass this gate.
// Never convert a transaction spanning a loss into a successful completion.
esp_err_t command(int slot,sdmmc_command_t* cmd){
  if(probe==Probe::fresh && !startup(slot))return ESP_ERR_INVALID_STATE;
  if(probe!=Probe::ready || !valid())return ESP_ERR_INVALID_STATE;
  if(clockPattern(slot,activeKHz) && valid()){
    const auto rc=sdmmc_host_do_transaction(slot,cmd);
    if(valid() && clockPattern(slot,activeKHz))return rc;
  }
  probe=Probe::failed;
  return ESP_ERR_INVALID_STATE;
}
bool mount(unsigned clock){
  sdmmc_host_t host=SDMMC_HOST_DEFAULT();
  host.flags=SDMMC_HOST_FLAG_1BIT | SDMMC_HOST_FLAG_DEINIT_ARG;
  host.max_freq_khz=clock;
  host.do_transaction=command;
  host.set_card_clk=dataClock;
  sdmmc_slot_config_t slot=SDMMC_SLOT_CONFIG_DEFAULT();
  slot.width=1;
  slot.clk=gpio_num_t(board::sdClock);
  slot.cmd=gpio_num_t(board::sdCommand);
  slot.d0=gpio_num_t(board::sdData0);
  esp_vfs_fat_sdmmc_mount_config_t cfg{};
  cfg.max_files=5; // format_if_mount_failed stays false
  if(!valid() || card || host.slot!=1 || (clock!=10000 && clock!=20000))return false;
  requestedKHz=clock;
  activeKHz=0;
  if(gpio_get_level(clkPin)!=0 || !driveValid() || !valid())return false;
  beginClock();
  clockRouted=false;
  expectClock=true;
  probe=Probe::fresh;
  const bool ok=esp_vfs_fat_sdmmc_mount("/sdcard",&host,&slot,&cfg,&card)==ESP_OK &&
         card && probe==Probe::ready && valid() && activeKHz==requestedKHz &&
         clockReadback(host.slot) && valid();
  // Revoke a copied callback immediately on a failed mount, including
  // an ordinary native error after successful probing. Keep the GPIO
  // lease intact so the worker can classify it and count its retry.
  expectClock=false;
  if(!ok){probe=Probe::failed;clockStep=ClockStep::failed;clockRouted=false;}
  return ok;
}
void end(){
  inhibit();
  clockRouted=expectClock=false;
  clockStep=ClockStep::failed;
  if(card && esp_vfs_fat_sdcard_unmount("/sdcard",card)!=ESP_OK)usable=false;
  card=nullptr;
}
#else
// Legacy profiles exist only to exercise the original file format fixtures.
bool install(){return true;}
void startDwell(){}
bool stable(){return digitalRead(board::sdDetectN)==LOW;}
bool valid(){return true;}
bool arm(){return true;}
void inhibit(){}
bool mount(unsigned clock){
  return SD_MMC.setPins(board::sdClock,board::sdCommand,board::sdData0) &&
         SD_MMC.begin("/sdcard",true,false,clock) && SD_MMC.cardType()!=CARD_NONE;
}
void end(){SD_MMC.end();}
#endif
}
}
