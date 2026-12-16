#pragma once
#if !ARDUINO_USB_MODE || !ARDUINO_USB_CDC_ON_BOOT
#error "Characterization requires hardware USB CDC, never UART0"
#endif
#include <esp_app_desc.h>
#include <esp_timer.h>
#include "recorder.h"

namespace bench {
static Capture capture;
static bool armed=false;
static void arm() {
  // Run only before the logger sends anything. Do not allocate in the loop.
  constexpr unsigned capacity=16384;
  auto* memory=static_cast<Record*>(ps_malloc(capacity*sizeof(Record)));
  if(!memory)return;
  Serial.begin(115200);
  uint8_t token[32]={};
  while(true){
    if(Serial.available() && Serial.read()=='!'){
      if(Serial.readBytes(token,sizeof(token))==sizeof(token) &&
         Serial.readBytes(reinterpret_cast<uint8_t*>(&capture.span),4)==4 &&
         capture.span>=60000000 && capture.span<=120000000)break;
    }
    delay(1);
  }
  capture.initialize(memory,capacity,ESP.getEfuseMac(),token,
                     esp_app_get_description()->app_elf_sha256);
  armed=true;
  Serial.println("GR86RX10 ARMED");
  Serial.flush();
}
static void exportAfterStop(uint32_t errors) {
  capture.header.errors=errors;
  capture.dump([](const uint8_t* p,size_t n) {
    while(n){
      const size_t sent=Serial.write(p,n>256?256:n);
      p+=sent;n-=sent;
      delay(1);
    }
  });
  Serial.flush();
  armed=false;
}
}
