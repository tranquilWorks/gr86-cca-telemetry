#pragma once
#include <type_traits>
#include <soc/clk_tree_defs.h>
#include <soc/sdmmc_struct.h>

// The pinned IDF custom divider helper selects H=2 at both 320 and
// 10000 kHz. Preserve its source selection, clock accounting, startup
// and timeout paths. Increase the time per output phase by moving more
// of the division ahead of the S3 output delay. See build.sh for the
// checked link to the original helper. No direct register writes.
extern "C" void gr86_native_sdmmc_dividers(uint32_t,int*,int*,soc_periph_sdmmc_clk_src_t*);
extern "C" void sdmmc_host_get_clk_dividers(uint32_t khz,int* host,int* card,soc_periph_sdmmc_clk_src_t* source){
  gr86_native_sdmmc_dividers(khz,host,card,source);
  if(*source!=SDMMC_CLK_SRC_PLL160M)return;
  // Slot setup requests 400 kHz before the first transaction. Bound
  // any setup clocks to 320 too, leaving oscillator headroom. The
  // callback verifies this setup and reprograms the exact 320 request
  // (including driver timeout accounting) before sending any command.
  if(khz==400 && *host==10 && *card==20){*card=25;return;}
  if(*host!=2)return;
  if(khz==320 && *card==125){*host=10;*card=25;}
  if(khz==10000 && *card==4){*host=16;*card=0;}
}

namespace recording {
namespace media {
bool clockPattern(int slot,uint32_t khz){
  if(slot!=1)return false;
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
  if(src.card1!=1 || !clock.clk_sel || clock.phase_dout!=1 ||
     clock.phase_core || clock.phase_din || clock.div_factor_n!=clock.div_factor_l ||
     (unsigned(clock.div_factor_h)+1)*2!=h)return false;
  if(khz==320)return h==10 && divider.div1==25;
  if(khz==10000)return h==16 && divider.div1==0;
  return khz==20000 && h==8 && divider.div1==0;
}
}
}
