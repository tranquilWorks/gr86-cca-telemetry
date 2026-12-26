// Adapter for the pinned IDF set_card_clk call order. Native MMIO latching,
// launch, sampling and glitch-free card-side waveforms still require measurement.
sdmmc_dev_t SDMMC={};
unsigned rate,target,gate,starts,writes,commands,io,words,barrierAttempts,updates;
bool intercepted,disabled;
std::string fault;
bool inject(const char* kind){
 if(!intercepted && target==rate && fault==kind){intercepted=true;return true;}
 return false;
}
extern "C" void gr86_native_sdmmc_dividers(uint32_t khz,int* h,int* d,soc_periph_sdmmc_clk_src_t* src){
 assert(khz==rate);
 *src=SDMMC_CLK_SRC_PLL160M;
 *h=khz==20000?8:khz==400?10:2;
 *d=khz==320?125:khz==10000?4:khz==400?20:0;
#ifdef GR86_SD_PHASE_BARRIER
 if(inject("bad-h"))++*h;
 if(inject("bad-d"))++*d;
 if(inject("bad-pll"))*src=static_cast<soc_periph_sdmmc_clk_src_t>(5);
 if(inject("before-pg"))pgLoss(nullptr);
 if(inject("before-cd"))cdLoss(nullptr);
 if(inject("before-active"))SDMMC.clkena.val|=2;
#endif
}
#ifdef GR86_SD_PHASE_BARRIER
extern "C" esp_err_t gr86_native_sdmmc_start(int slot,sdmmc_hw_cmd_t cmd,uint32_t arg){
 assert(slot==1 && media::valid() && socketPower);
 ++starts;
 if(cmd.update_clk_reg){
   assert(cmd.card_num==1 && !arg && cmd.wait_complete && !cmd.volt_switch);
   ++updates;
   if(gate==1 || gate==2){assert(!media::clockEnable());disabled=true;}
   else {assert(media::clockEnable()==2);disabled=false;}
   if(gate==2 || gate==3){
     assert(SDMMC.clock.phase_dout==(rate==20000?4:1));
     assert(SDMMC.clock.phase_din==0 && SDMMC.clock.phase_core==0);
     assert((SDMMC.clock.val&~7u)==(words&~7u));
   }
 }else{
   assert(media::clockPattern(1,media::activeKHz));
   ++io;
 }
 if(inject(("pg-"+std::to_string(gate)).c_str()))pgLoss(nullptr);
 if(inject(("cd-"+std::to_string(gate)).c_str()))cdLoss(nullptr);
 if(inject(("mask-"+std::to_string(gate)).c_str()))SDMMC.clkena.val^=2;
 if(inject(("dout-"+std::to_string(gate)).c_str()))SDMMC.clock.phase_dout=0;
 if(inject(("native-"+std::to_string(gate)).c_str()))return 71;
 return ESP_OK;
}
void esp_rom_delay_us(unsigned us){
#ifdef GR86_SD_CLOCK_PARK
 if(!socketPower){assert(us==10 && lowClock);return;}
#endif
 ++writes;
 assert(us==10 && rate==20000 && gate==2 && disabled && !media::clockEnable());
 assert(SDMMC.clock.val==((words&~7u)|4u));
 if(inject("settle-pg"))pgLoss(nullptr);
 if(inject("settle-cd"))cdLoss(nullptr);
 if(inject("settle-dout"))SDMMC.clock.phase_dout=1;
 if(inject("settle-din"))SDMMC.clock.phase_din=4;
 if(inject("settle-unknown"))SDMMC.clock.val^=1u<<26;
 if(inject("settle-enable"))SDMMC.clkena.val|=2;
}
int updateBarrier(unsigned stage){
 gate=stage;
 sdmmc_hw_cmd_t cmd{};
 cmd.update_clk_reg=cmd.wait_complete=cmd.card_num=1;
 if(inject(("missing-"+std::to_string(gate)).c_str()))return ESP_OK;
 if(inject(("wait-"+std::to_string(gate)).c_str()))cmd.wait_complete=0;
 if(inject(("switch-"+std::to_string(gate)).c_str()))cmd.volt_switch=1;
 if(inject(("slot-"+std::to_string(gate)).c_str()))cmd.card_num=0;
 if(inject(("arg-"+std::to_string(gate)).c_str()))return sdmmc_host_start_command(1,cmd,5);
 if(inject(("port-"+std::to_string(gate)).c_str()))return sdmmc_host_start_command(0,cmd,0);
 if(inject(("data-"+std::to_string(gate)).c_str()))cmd.update_clk_reg=0;
 return sdmmc_host_start_command(1,cmd,0);
}
#endif
int sdmmc_host_set_card_clk(int slot,unsigned khz){
 assert(slot==1 && socketPower);
 rate=khz;
 ++barrierAttempts;
 SDMMC.clkena.val&=~2u;
#ifdef GR86_SD_PHASE_BARRIER
 if(updateBarrier(1)!=ESP_OK)return 1;
#endif
 int h=0,d=0;soc_periph_sdmmc_clk_src_t source;
 sdmmc_host_get_clk_dividers(khz,&h,&d,&source);
 // Either a failed hook will refuse the next update, or the exact
 // native tuple must be used. These words include sentinel reserved bits.
 SDMMC.clock.val=0x0c000000;
 SDMMC.clock.clk_sel=1;SDMMC.clock.phase_dout=1;
 SDMMC.clock.div_factor_n=SDMMC.clock.div_factor_l=h-1;
 SDMMC.clock.div_factor_h=h/2-1;
 SDMMC.clksrc.card1=1;SDMMC.clkdiv.div1=d;
 words=SDMMC.clock.val;
#ifdef GR86_SD_PHASE_BARRIER
 if(inject("unexpected-enable"))SDMMC.clkena.val|=2;
 if(inject("foreign-clock"))SDMMC.clkena.val|=1;
 if(inject("before-dout"))SDMMC.clock.phase_dout=4;
 if(inject("before-din"))SDMMC.clock.phase_din=1;
 if(inject("before-core"))SDMMC.clock.phase_core=1;
 if(inject("before-slot"))SDMMC.clksrc.card1=0;
 if(inject("before-xtal"))SDMMC.clock.clk_sel=0;
 if(inject("before-counter"))SDMMC.clock.div_factor_n=0;
 if(inject("before-duty"))SDMMC.clock.div_factor_h=1;
 if(inject("before-d"))SDMMC.clkdiv.div1=99;
 if(updateBarrier(2)!=ESP_OK)return 1;
#endif
 SDMMC.clkena.val|=0x20002;
#ifdef GR86_SD_PHASE_BARRIER
 if(inject("stale-disabled"))SDMMC.clkena.val&=~2u;
 if(inject("stale-phase"))SDMMC.clock.phase_dout=6;
 if(updateBarrier(3)!=ESP_OK)return 1;
#endif
 return ESP_OK;
}
int sdmmc_host_get_real_freq(int slot,int* khz){
 assert(slot==1 && socketPower && SDMMC.clksrc.card1==1);
 int h=SDMMC.clock.div_factor_l+1,d=SDMMC.clkdiv.div1;
 *khz=160000/h/(d?2*d:1);
 return ESP_OK;
}
int sdmmc_host_do_transaction(int slot,sdmmc_command_t*){
 assert(slot==1);
 ++commands;
#ifdef GR86_SD_PHASE_BARRIER
 gate=4;
 return sdmmc_host_start_command(slot,{},0);
#else
 return inject("native-4")?71:ESP_OK;
#endif
}
