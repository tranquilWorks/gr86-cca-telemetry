#pragma once
#include <type_traits>
#include <esp_rom_sys.h>
#include <soc/clk_tree_defs.h>
#include <soc/sdmmc_struct.h>
#include <soc/gpio_reg.h>
#include <soc/io_mux_reg.h>
#include <soc/gpio_sig_map.h>
#include <esp_private/esp_clk.h>
#if defined(CONFIG_PM_ENABLE) && CONFIG_PM_ENABLE
#error "Requalify SD receiver for dynamic APB clocks"
#endif
#define GR86_SD_SYNC_BARRIER 1
#define GR86_SD_PHASE_BARRIER 1

// Build.sh checks the pinned driver and the actual calls to both hooks.
// Only the storage worker owns this one-bit, single-slot SDMMC host.
extern "C" void gr86_native_sdmmc_dividers(uint32_t,int*,int*,soc_periph_sdmmc_clk_src_t*);
extern "C" esp_err_t gr86_native_sdmmc_start(int,sdmmc_hw_cmd_t,uint32_t);

namespace recording {
namespace media {
bool valid();
bool clockRouted=false;
bool driveValid();
enum class ClockStep {active, disabled, divider, enabling, failed};
ClockStep clockStep=ClockStep::failed;
uint32_t busKHz=0;
bool receiveConfigured=false;
void beginClock(){
  receiveConfigured=false;
  busKHz=0;
  clockStep=ClockStep::active;
}
unsigned clockEnable(){return SDMMC.clkena.val & 0xffffu;}

// S3 TRM v1.8 6.4.2-3, GPIO_PINn_REG. Apply only to slot 1
// CMD and DAT0 matrix inputs. No optional pulse filter, GPIO39 write,
// CLK/DIN adjustment or GPIO direction change. APB must stay at 80 MHz.
static_assert(SDHOST_CCMD_IN_2_IDX==179 && SDHOST_CDATA_IN_20_IDX==213);
static_assert(board::sdCommand==38 && board::sdData0==41);
static_assert((GPIO_PIN38_SYNC1_BYPASS_M|GPIO_PIN38_SYNC2_BYPASS_M)==0x1b &&
              GPIO_PIN38_SYNC1_BYPASS_S==3 && GPIO_PIN38_SYNC2_BYPASS_S==0 &&
              GPIO_PIN41_SYNC1_BYPASS_M==GPIO_PIN38_SYNC1_BYPASS_M &&
              GPIO_PIN41_SYNC2_BYPASS_M==GPIO_PIN38_SYNC2_BYPASS_M);
constexpr uint32_t rxMask=0x1bu;
constexpr uint32_t rxEdges=(1u<<3)|2u; // falling then rising
__attribute__((noinline)) bool receiveRoutes(){
  constexpr unsigned muxMask=MCU_SEL_M|FILTER_EN|FUN_IE;
  constexpr unsigned route=(PIN_FUNC_GPIO<<MCU_SEL_S)|FUN_IE;
  return esp_clk_apb_freq()==80000000 &&
         (REG_READ(IO_MUX_GPIO38_REG)&muxMask)==route &&
         (REG_READ(IO_MUX_GPIO41_REG)&muxMask)==route &&
         (REG_READ(GPIO_FUNC179_IN_SEL_CFG_REG)&0xffu)==(0x80u|board::sdCommand) &&
         (REG_READ(GPIO_FUNC213_IN_SEL_CFG_REG)&0xffu)==(0x80u|board::sdData0);
}
__attribute__((noinline)) bool receivePattern(){
  return receiveConfigured && receiveRoutes() &&
         (REG_READ(GPIO_PIN38_REG)&rxMask)==rxEdges &&
         (REG_READ(GPIO_PIN41_REG)&rxMask)==rxEdges;
}
// Only while the IDF disable update has committed and the card clock
// remains gated. Preserve the complete non-synchronizer word. Never fix
// an unexpected runtime change by reprogramming during active data.
__attribute__((noinline)) bool setReceiveEdges(uint32_t reg){
  const uint32_t next=(REG_READ(reg)&~rxMask)|rxEdges;
  if(!valid() || clockEnable())return false;
  REG_WRITE(reg,next);
  return REG_READ(reg)==next && !clockEnable() && valid();
}
__attribute__((noinline)) bool prepareReceive(){
  if(!receiveConfigured){
    if(busKHz!=320 || !receiveRoutes() || !setReceiveEdges(GPIO_PIN38_REG) ||
       !setReceiveEdges(GPIO_PIN41_REG))return false;
    receiveConfigured=true;
  }
  return receivePattern();
}

bool registerPattern(uint32_t khz,unsigned phase){
  // Snapshot entire volatile register words. Sub-word peripheral reads
  // need not be supported. Check the slot binding before invoking the
  // IDF rate getter, which asserts a valid source on the selected slot.
  std::remove_volatile_t<decltype(SDMMC.clock)> clock;
  std::remove_volatile_t<decltype(SDMMC.clksrc)> src;
  std::remove_volatile_t<decltype(SDMMC.clkdiv)> divider;
  clock.val=SDMMC.clock.val;
  src.val=SDMMC.clksrc.val;
  divider.val=SDMMC.clkdiv.val;
  const unsigned h=clock.div_factor_l+1;
  if(src.card1!=1 || !clock.clk_sel || clock.phase_dout!=phase ||
     clock.phase_core || clock.phase_din || clock.div_factor_n!=clock.div_factor_l ||
     (unsigned(clock.div_factor_h)+1)*2!=h)return false;
  if(khz==320)return h==10 && divider.div1==25;
  if(khz==10000)return h==16 && divider.div1==0;
  return khz==20000 && h==8 && divider.div1==0;
}
unsigned outputPhase(uint32_t khz){return khz==20000?4:1;}
__attribute__((noinline)) bool clockPattern(int slot,uint32_t khz){
  return slot==1 && clockStep==ClockStep::active && busKHz==khz &&
         clockEnable()==2 && registerPattern(khz,outputPhase(khz)) && receivePattern();
}
bool prepareDivider(){
  // Called after the successful disable command and IDF's divider
  // programming, before its second update command. IDF sets DOUT=90
  // each time. H10 and H16 keep it. At H8 the falling edge gives a
  // nominal 25 ns output delay. Never change DIN, core or PLL.
  if(clockEnable() || !registerPattern(busKHz,1) || !prepareReceive())return false;
  if(busKHz==20000){
    const uint32_t word=(SDMMC.clock.val & ~7u)|4u;
    if(!valid() || clockEnable())return false;
    SDMMC.clock.val=word;
    esp_rom_delay_us(10); // match IDF's host clock propagation wait
    if(SDMMC.clock.val!=word)return false;
  }
  return !clockEnable() && registerPattern(busKHz,outputPhase(busKHz));
}
esp_err_t clockFault(){
  clockStep=ClockStep::failed;
  return ESP_ERR_INVALID_STATE;
}
}
}

extern "C" void sdmmc_host_get_clk_dividers(uint32_t khz,int* host,int* card,soc_periph_sdmmc_clk_src_t* source){
  using namespace recording::media;
  gr86_native_sdmmc_dividers(khz,host,card,source);
  if(*source!=SDMMC_CLK_SRC_PLL160M || clockStep!=ClockStep::disabled ||
     clockEnable() || !valid()){clockFault();return;}
  // The stock helper uses H2 at 320 and 10000 kHz. Increase the time
  // per phase by moving more division ahead of S3's output delay. Cap
  // slot setup at 320 too. The first transaction reprograms exactly
  // 320, including the correct data timeout, before issuing CMD0.
  if(khz==400 && *host==10 && *card==20){*card=25;}
  else if(khz==320 && *host==2 && *card==125){*host=10;*card=25;}
  else if(khz==10000 && *host==2 && *card==4){*host=16;*card=0;}
  else if(khz!=20000 || *host!=8 || *card!=0){clockFault();return;}
  busKHz=khz==400?320:khz;
  clockStep=ClockStep::divider;
}

extern "C" esp_err_t sdmmc_host_start_command(int slot,sdmmc_hw_cmd_t cmd,uint32_t arg){
  using namespace recording::media;
  if(slot!=1 || cmd.volt_switch || !clockRouted || !driveValid() || !valid())return clockFault();
  const auto step=clockStep;
  const unsigned enabled=clockEnable();
  auto next=step;
  if(cmd.update_clk_reg){
    if(arg || cmd.card_num!=1 || !cmd.wait_complete)return clockFault();
    if(step==ClockStep::active && !enabled){
      next=ClockStep::disabled; // no new divider until IDF commits this
    }else if(step==ClockStep::divider && !enabled && prepareDivider()){
      next=ClockStep::enabling;
    }else if(step==ClockStep::enabling && enabled==2 &&
             registerPattern(busKHz,outputPhase(busKHz))){
      next=ClockStep::active;
    }else if(!clockPattern(slot,busKHz))return clockFault(); // idle gate only
  }else if(!clockPattern(slot,busKHz))return clockFault();
  if((next!=ClockStep::disabled || busKHz) && !receivePattern())return clockFault();
  if(!valid() || clockEnable()!=enabled)return clockFault();
  const esp_err_t result=gr86_native_sdmmc_start(slot,cmd,arg);
  if(!valid() || clockEnable()!=enabled ||
     (next!=ClockStep::disabled && !registerPattern(busKHz,outputPhase(busKHz))) ||
     ((next!=ClockStep::disabled || busKHz) && !receivePattern()))
    return clockFault();
  clockStep=cmd.update_clk_reg && result!=ESP_OK?ClockStep::failed:next;
  return result;
}
