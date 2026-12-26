#include "soc/gpio_reg.h"
// Ordered slot setup, stale MMIO words and replay of the real media callback.
std::string point,damage;
unsigned pad=0;
bool tripped=false;
void disturb(const char* step){
 if(tripped || step!=point)return;
 tripped=true;
 auto& sync=inputRegs[pad];
 auto& mux=inputRegs[pad+2];
 auto& route=inputRegs[pad+4];
 if(damage=="bypass")sync&=~0x1bu;
 else if(damage=="first")sync&=~0x18u;
 else if(damage=="second")sync&=~3u;
 else if(damage=="reversed")sync=(sync&~0x1bu)|0x11;
 else if(damage=="same")sync=(sync&~0x1bu)|9;
 else if(damage=="extra")sync^=4;
 else if(damage=="filter")mux|=0x8000;
 else if(damage=="direction")mux&=~0x200u;
 else if(damage=="iomux")mux^=0x1000;
 else if(damage=="matrix")route&=~0x80u;
 else if(damage=="invert")route^=0x40u;
 else if(damage=="wrong-pad")route^=1;
 else if(damage=="dfs")fakeAPB=40000000;
 else if(damage=="off-frequency")fakeAPB=79999999;
 else if(damage=="pg")pgLoss(nullptr);
 else if(damage=="remove")cdLoss(nullptr);
 else if(damage=="enabled")SDMMC.clkena.val|=2;
 else assert(false);
}
void observeWrite(int index){
 assert(!media::clockEnable() && media::valid() && disabled && gate==2 && rate==400);
 assert((inputRegs[index]&0x1bu)==0x0au);
 assert((inputRegs[index]&~0x1bu)==(index?0x10800u:0x2004u));
 if(unsigned(index)==pad)disturb("write");
}
void initialize(unsigned stale){
 fakeAPB=80000000;
 inputRegs[0]=0x2004u|stale;
 inputRegs[1]=0x10800u|stale;
 inputRegs[2]=inputRegs[3]=0x1200u;
 inputRegs[4]=0x80u|38;
 inputRegs[5]=0x80u|41;
}
int main(int argc,char** argv){
 assert(argc==5);
 const auto speed=std::stoul(argv[1]);
 point=argv[2];damage=argv[3];pad=std::stoul(argv[4]);
 assert(pad<2 && media::install());
 initialize(0);
 onRxWrite=observeWrite;
 disturb("setup");
 bool ok=tryMount(speed);
 if(ok){
   disturb("active");
   ok=bound.do_transaction(1,nullptr)==ESP_OK;
 }
 unsigned forwarded=io;
#ifdef GR86_SD_SYNC_BARRIER
 assert(ok==(point=="clean"));
 assert(tripped==!ok);
 if(point=="setup" || point=="write" || point=="before-idle")assert(!io);
 if(point=="after-idle")assert(io==1);
 if(point=="active")assert(io==3);
 if(point=="after-data")assert(io==4);
#else
 assert(ok && forwarded==4 && !rxWrites[0] && !rxWrites[1]);
#endif
 if(!ok){
   assert(bound.do_transaction(1,nullptr)!=ESP_OK && io==forwarded);
   assert(bound.set_card_clk(1,speed)!=ESP_OK);
 }
 const auto cmd=rxWrites[0],dat=rxWrites[1];
 closeLease();
 // A wake-up can retain arbitrary register settings. Deliberately restore
 // untouched, both-edge, wrong-edge and already-correct sync fields in turn.
 for(unsigned old:{0u,0x1bu,0x11u,0x0au}){
   auto next=old&1?10000u:20000u;
   initialize(old);
   const auto before=io;
   assert(tryMount(next));
   assert(io==before+3);
#ifdef GR86_SD_SYNC_BARRIER
   assert(media::receivePattern() && media::clockPattern(1,next));
   assert(inputRegs[0]==0x200eu && inputRegs[1]==0x1080au);
#endif
   closeLease();
 }
#ifdef GR86_SD_SYNC_BARRIER
 assert(rxWrites[0]==cmd+4 && rxWrites[1]==dat+4);
#else
 assert(!rxWrites[0] && !rxWrites[1]);
#endif
 std::printf("%u,%u,%u,%u,%u,%u,%u\n",unsigned(ok),forwarded,cmd,dat,
             rxWrites[0]-cmd,rxWrites[1]-dat,unsigned(tripped));
}
