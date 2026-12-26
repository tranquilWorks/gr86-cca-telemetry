bool tryMount(unsigned speed){
#ifdef GR86_SD_CLOCK_PARK
 pinMode(39,INPUT);pinMode(38,INPUT);pinMode(41,INPUT);
 assert(media::parkClock());
#endif
 socketPower=1;
 media::startDwell();
 assert(media::arm());
 return media::mount(speed);
}
void closeLease(){
 const auto prior=commands;
 media::end();
 assert(!media::valid() && bound.do_transaction(1,nullptr)!=ESP_OK && commands==prior);
 socketPower=0;
}
int main(int argc,char** argv){
 assert(argc==4);
 target=std::stoul(argv[1]);
 fault=argv[2];
 const unsigned speed=std::stoul(argv[3]);
 assert(media::install());
 // Retain old settings in the fake registers, including the enable bit,
 // and no software stage credit. The first disable must complete again.
 SDMMC.clock.val=0xff000004;
 SDMMC.clkena.val=0x20002;
 const bool mounted=tryMount(speed);
 const auto rejectedAt=starts,cmds=commands,delays=writes,phase=unsigned(SDMMC.clock.phase_dout);
 int stale=-1;
 const unsigned early=media::trips.load()+media::contacts.load();
 if(fault=="clean"){
   assert(mounted && !intercepted && !early && cmds==3 && barrierAttempts==3);
#ifdef GR86_SD_PHASE_BARRIER
   assert(phase==(speed==20000?4:1) && delays==(speed==20000?1u:0u));
   assert(starts==12 && io==3 && updates==9);
   // set_cclk_always_on only toggles the idle gate in the active state.
   SDMMC.clkena.val&=~0x20000u;
   assert(updateBarrier(5)==ESP_OK);
   SDMMC.clkena.val|=0x20000;
   assert(updateBarrier(5)==ESP_OK);
   assert(bound.do_transaction(1,nullptr)==ESP_OK && writes==delays);
   fault="native-4";
   assert(bound.do_transaction(1,nullptr)==71 && intercepted);
   // Native command errors reach the FS unmodified while still mounted.
   assert(media::valid() && bound.do_transaction(1,nullptr)==ESP_OK);
   fault="clean";
#else
   assert(phase==1 && !delays);
#endif
 }else{
   assert(!mounted && intercepted);
#ifdef GR86_SD_PHASE_BARRIER
   stale=int(bound.do_transaction(1,nullptr)==ESP_OK);
   assert(!stale && starts==rejectedAt && commands==cmds);
   assert(bound.set_card_clk(1,speed)!=ESP_OK && starts==rejectedAt && commands==cmds);
   if(target!=20000)assert(!delays);
#else
   // A deliberate call between failed mount and the worker's powerOff.
   // The original callback was usable until powerOff in this narrow gap.
   stale=int(bound.do_transaction(1,nullptr)==ESP_OK);
   assert(fault=="native-4" && stale && commands==cmds+1);
#endif
 }
 closeLease();
 // Clear only software lease state. A fresh mount, slow fallback and
 // subsequent normal insertion must each issue the whole sequence.
 if(fault=="foreign-clock"){
   // A warm mount cannot take over a still-running second slot. Require
   // an independent peripheral reset to clear the foreign clock first.
   const auto s=starts;
   assert(!tryMount(10000) && starts==s && (SDMMC.clkena.val&1));
   closeLease();
   SDMMC.clkena.val=0;
 }
 const auto saved=writes;
 fault="clean";
 for(const unsigned next:{10000u,20000u,20000u,10000u}){
   const auto old=commands;
   assert(tryMount(next) && commands==old+3);
#ifdef GR86_SD_PHASE_BARRIER
   assert(media::clockPattern(1,next) && SDMMC.clock.phase_dout==(next==20000?4:1));
#else
   assert(SDMMC.clock.phase_dout==1);
#endif
   closeLease();
 }
#ifdef GR86_SD_PHASE_BARRIER
 assert(writes==saved+2);
#else
 assert(writes==saved);
#endif
 std::printf("%u,%u,%u,%u,%u,%u,%d,%u\n",unsigned(mounted),rejectedAt,cmds,delays,phase,early,stale,writes-saved);
}
