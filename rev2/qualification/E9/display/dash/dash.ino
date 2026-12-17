#include <Arduino.h>
#include <Wire.h>
#include <esp_lcd_panel_rgb.h>
#include <esp_lcd_panel_ops.h>
#include "dash.h"
#include "glyphs.h"
Dash dash;
wired::Decoder decoder;
wired::Packet response;
esp_lcd_panel_handle_t panel;
uint16_t* pixels;
void draw(int x,int y,int size,const char* str,uint16_t color){
 for(;*str;++str,x+=size*6){
   const auto g=font[(*str>=' '&&*str<='Z'?*str:'?')-' '];
   for(int j=0;j<7;++j)for(int i=0;i<5;++i)if(g[j]&(16>>i))
     for(int v=0;v<size;++v)for(int u=0;u<size;++u)
       if(x+i*size+u<800&&y+j*size+v<480)pixels[(y+j*size+v)*800+x+i*size+u]=color;
 }
}
QueueHandle_t frames;
void view(){
 static Dash dash;
 Dash next;
 if(xQueueReceive(frames,&next,0)==pdTRUE){
   if(next.boot==dash.boot && next.pressureEpoch==dash.pressureEpoch){
     next.low=dash.low;next.since=dash.since;next.pending=dash.pending;
     if(next.pressureFrameUs==dash.pressureFrameUs)next.pressureBlocked|=dash.pressureBlocked;
   }
   dash=next;
 }
 // Sample after the queue copy so a just-arrived frame cannot be in the
 // future. Latch expiry across silence, repeated snapshots and tick wrap.
 const uint32_t t=millis();
 if(!dash.pressureVisible(t))dash.pressureBlocked=true;
 memset(pixels,0,800*480*2);
 char txt[52];
 const uint16_t white=0xffff,teal=0x37dc,amber=0xfde0;
 const bool alarm=dash.pressureAlarm(t);
 draw(30,24,4,"GR86  /  OIL PRESSURE    PSI",teal);
 if(dash.pressureVisible(t)){
  snprintf(txt,sizeof txt,"%5.1f",dash.data[2].value/6894.757);
  draw(25,82,16,txt,alarm?0xf800:white);
  if(alarm)draw(550,112,6,"LOW",0xf800);
 }else{
  auto v=dash.data[2].validity;
  draw(30,100,7,v==REV1_CONFIG_ERROR?"UNCALIBRATED":v==REV1_SENSOR_FAULT?"SENSOR FAULT":v?"STALE":"NO PRESSURE DATA",amber);
 }
 int ids[]={1,3,4,9,30};float scales[]={1,.01f,.01f,.0036f,1};
 const char* keys[]={"RPM","OIL C","WATER C","KM/H","FIX"};
 for(int i=0;i<5;++i){
   draw(30+i*155,242,3,keys[i],teal);
   bool ok=dash.valid(ids[i],t);
   if(ok)snprintf(txt,sizeof txt,"%.0f",dash.data[ids[i]].value*scales[i]);
   draw(30+i*155,286,4,ok?txt:"--",ok?white:amber);
 }
 const char* states[]={"UNKNOWN","STARTING","RECORDING","RECOVERY","DEGRADED","NO CARD","FULL","WRITE FAIL"};
 auto s=(dash.known && dash.storage<8&&t-dash.lastStorage<2000 && t-dash.lastHello<=1800)?dash.storage:0;
 draw(30,373,4,states[s],s==2?teal:amber);
 if(dash.lapVisible(t)){
  snprintf(txt,sizeof txt,"LAP %ld   %+.3f",long(dash.lap),dash.delta*.001);draw(330,373,4,txt,white);
 }
 draw(30,440,3,dash.policy.psi>0?"ADVISORY ENABLED":"ADVISORY OFF",teal);
 if(dash.lossWarning)draw(480,440,3,"DATA LOSS",amber);
 esp_lcd_panel_draw_bitmap(panel,0,0,800,480,pixels);
}
void setup(){
 Serial1.begin(250000,SERIAL_8N1,43,44);
 Wire.begin(8,9);
 for(uint8_t address:{0x24,0x38}){
  Wire.beginTransmission(address);Wire.write(address==0x24?1:0x1e);Wire.endTransmission();
 }
 esp_lcd_rgb_panel_config_t cfg{};
 cfg.clk_src=LCD_CLK_SRC_DEFAULT;cfg.timings.pclk_hz=16000000;
 cfg.timings.h_res=800;cfg.timings.v_res=480;
 cfg.timings.hsync_pulse_width=4;cfg.timings.hsync_back_porch=8;cfg.timings.hsync_front_porch=8;
 cfg.timings.vsync_pulse_width=4;cfg.timings.vsync_back_porch=8;cfg.timings.vsync_front_porch=8;
 cfg.timings.flags.pclk_active_neg=1;
 cfg.data_width=16;cfg.num_fbs=1;cfg.flags.fb_in_psram=1;
 cfg.hsync_gpio_num=46;cfg.vsync_gpio_num=3;cfg.de_gpio_num=5;cfg.pclk_gpio_num=7;cfg.disp_gpio_num=-1;
 int pins[]={14,38,18,17,10,39,0,45,48,47,21,1,2,42,41,40};
 memcpy(cfg.data_gpio_nums,pins,sizeof pins);
 pixels=(uint16_t*)ps_malloc(800*480*2);
 if(!pixels || esp_lcd_new_rgb_panel(&cfg,&panel)!=ESP_OK || esp_lcd_panel_reset(panel)!=ESP_OK ||
    esp_lcd_panel_init(panel)!=ESP_OK) return;
 frames=xQueueCreate(1,sizeof(Dash));if(!frames)return;
 xTaskCreatePinnedToCore([](void*){TickType_t wake=xTaskGetTickCount();
   for(;;){
     view();
     const auto period=pdMS_TO_TICKS(30);
     if(xTaskGetTickCount()-wake>=period)wake=xTaskGetTickCount();
     vTaskDelayUntil(&wake,period);
   }},"gauges",6144,nullptr,1,nullptr,0);
}
void loop(){
 static uint32_t previous=micros();
 const uint32_t t=micros(),late=t-previous;
 // Skip grants buffered through a long stall. Never enqueue a second response.
 static bool skip=false;if(late>1500 && Serial1.available())skip=true;
 previous=t;
 while(Serial1.available()){
   auto byte=Serial1.read();wired::FrameView msg{};
   const bool decoded=decoder.feed(byte,msg);
   if(byte==0 && (!decoded || skip))dash.suppressPressure();
   if(decoded && !skip && dash.frame(msg,millis(),response,micros()-t+late)){
     delayMicroseconds(240);
     if(Serial1.available()==0 && micros()-t+response.length*40+400<rev1_get_u32(msg.payload+8)){
       Serial1.write(response.bytes,response.length);Serial1.flush();
     }
   }
   if(byte==0){skip=false;if(frames)xQueueOverwrite(frames,&dash);}
 }
}
