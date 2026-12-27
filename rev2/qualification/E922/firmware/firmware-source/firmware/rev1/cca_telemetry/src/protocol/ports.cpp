#include "ports.h"
#include "endpoint.h"
#include "../board.h"
#include "../recording/recorder.h"
#include <Arduino.h>
#include <USB.h>
#include <USBCDC.h>
#include <tusb.h>
#include <driver/uart.h>
#include <driver/gpio.h>
#include <esp_random.h>
#include <esp_timer.h>
#include <algorithm>
#include <atomic>
#include <cstring>

#if ARDUINO_USB_MODE || ARDUINO_USB_CDC_ON_BOOT
#error "Use USB-OTG/TinyUSB with CDC on boot disabled. UART0 remains the diagnostic console."
#endif

namespace wired {
namespace {
USBCDC cdc(0);
Endpoint usb(false), display(true);
Decoder usbRx, displayRx;
Packet usbTx{}, displayTx{};
size_t usbAt = 0;
uint64_t bootId = 0, windowEnd = 0, nextPoll = 0, usbRetry = 0;
enum class UsbStart { Idle, Starting, Ready };
std::atomic<UsbStart> startup{UsbStart::Idle};
bool vbus = false, attached = false, rsReady = false, announced = false;
// Only this service task owns CDC. A storage transaction can outlive DTR.
enum class FileOwner { None, Current, Detached };
FileOwner fileOwner = FileOwner::None;
uint64_t drainUntil = 0;
enum Phase { Own, Sending, PollSending, Window };
Phase phase = Own;
uint32_t pollId = 0, unexpectedReplies = 0;
uint16_t windowBytes = 0;
bool usedWindow = false;
constexpr uart_port_t port = UART_NUM_2;  // UART0 recovery, UART1 PA1616D.

void resetUsb() {
  if (fileOwner == FileOwner::Current) fileOwner = FileOwner::Detached;
  if (usbTx.length && usbAt < usbTx.length) usb.dropped();
  usbTx.length = usbAt = 0;
  usbRx.reset();
  usb.attach();
  // USBCDC buffers RX separately from the TinyUSB endpoint.
  uint8_t discarded[64];
  for (unsigned i=0; i<8 && cdc.available(); ++i) cdc.read(discarded,sizeof(discarded));
}

void startUsb(void*) {
  bool ok = false;
  if (digitalRead(board::usbVbusValid)) {
    USB.usbAttributes(TUSB_DESC_CONFIG_ATT_SELF_POWERED);
    USB.usbPower(2);
    USB.productName("GR86 Rev1 Telemetry");
    cdc.enableReboot(false);
    cdc.setRxBufferSize(512);
    cdc.begin();
    ok = USB.begin();
    if (ok) tud_disconnect();  // Loop checks current VBUS immediately before attachment.
  }
  startup.store(ok ? UsbStart::Ready : UsbStart::Idle);
  vTaskDelete(nullptr);
}

void usbService(uint64_t now, const State& state) {
  const bool powered = digitalRead(board::usbVbusValid);
  if (!powered) {
    if (vbus && startup.load() == UsbStart::Ready) {
      tud_disconnect();
      tud_cdc_n_write_clear(0);
      resetUsb();
    }
    vbus = attached = false;
    return;
  }
  if (startup.load() != UsbStart::Ready) {
    if (startup.load() == UsbStart::Idle && now >= usbRetry) {
      usbRetry = now+1000000;
      startup.store(UsbStart::Starting);
      if (xTaskCreate(startUsb,"usb-start",4096,nullptr,1,nullptr) != pdPASS)
        startup.store(UsbStart::Idle);
    }
    return;
  }
  if (!vbus) { tud_connect(); vbus = true; }
  const bool open = tud_cdc_n_connected(0);  // Open (DTR) by the USB host.
  if (!open) {
    if (attached) { tud_cdc_n_write_clear(0); resetUsb(); }
    attached = false;
    return;
  }
  if (!attached) {
    usb.attach(); usbRx.reset(); attached = true;
    drainUntil = now + 250000;
  }
  uint8_t data[256];
  if (fileOwner == FileOwner::Detached && recording::collectFile(data))
    fileOwner = FileOwner::None;
  // Leave the first request in the RX FIFO while the worker finishes. A
  // stalled or absent card must never indefinitely block live commands.
  const bool draining = fileOwner == FileOwner::Detached && now < drainUntil;
  for (unsigned n=0; !draining && n<64 && !usb.replyPending() && cdc.available(); ++n) {
    const int byte=cdc.read();
    FrameView request{};
    if (byte>=0 && usbRx.feed(static_cast<uint8_t>(byte),request)) {
      if (request.type==0x31 && request.flags==REV1_FLAG_REQUEST_REPLY) {
        if (fileOwner == FileOwner::None && recording::requestFile(request.payload,request.length))
          fileOwner = FileOwner::Current;
      } else usb.command(request,state);
    }
  }
  if (usbAt == usbTx.length) {
    usbAt = usbTx.length = 0;
    const size_t n = fileOwner == FileOwner::Current ? recording::collectFile(data) : 0;
    if (n) fileOwner = FileOwner::None;
    if (!usb.fileReply(now,data,n,usbTx) && !usb.next(now,state,usbTx)) return;
  }
  const size_t room = tud_cdc_n_write_available(0);
  const size_t take = std::min<size_t>(64,std::min(usbTx.length-usbAt,room));
  if (take) {
    usbAt += tud_cdc_n_write(0,usbTx.bytes+usbAt,take);
    tud_cdc_n_write_flush(0);
  }
}

void receiveWindow(uint64_t now, const State& state) {
  uint8_t input[64];
  const int n=uart_read_bytes(port,input,sizeof(input),0);
  for (int i=0; i<n; ++i) {
    ++windowBytes;
    FrameView msg{};
    if (windowBytes > REV1_MAX_WIRE_FRAME || !displayRx.feed(input[i],msg)) continue;
    if (usedWindow) { ++unexpectedReplies; continue; }
    usedWindow = true;
    if (msg.type == REV1_COMMAND) display.command(msg,state);
    else if (!(msg.type == REV1_ACK && msg.flags == REV1_FLAG_RESPONSE && msg.length == 12 &&
               rev1_get_u32(msg.payload) == pollId && rev1_get_u16(msg.payload+4)==REV1_POLL &&
               rev1_get_u16(msg.payload+6)==REV1_ACK_OK && rev1_get_u32(msg.payload+8)==0)) ++unexpectedReplies;
  }
  // After a late loop, drain already-buffered bytes before the logger resumes.
  if (now >= windowEnd && (windowBytes >= REV1_MAX_WIRE_FRAME || now >= windowEnd+15000 ||
                           n < static_cast<int>(sizeof(input)))) {
    displayRx.reset(); phase = Own;
  }
}

void displayService(uint64_t now, const State& state) {
  if (!rsReady) return;
  if (phase==Sending || phase==PollSending) {
    // Hardware/driver returns DE to receive after the last stop bit.
    if (uart_wait_tx_done(port,0)!=ESP_OK) return;
    if (phase==PollSending) {
      windowEnd=now+12000;
      windowBytes=0; usedWindow=false; displayRx.reset(); phase=Window;
    } else phase=Own;
  }
  if (phase==Window) { receiveWindow(now,state); return; }
  bool pollFrame=false;
  if (announced && now>=nextPoll && !display.replyPending()) {
    pollFrame=display.poll(++pollId,now,displayTx);
    nextPoll=now+100000;
  } else if (!display.next(now,state,displayTx)) return;
  // One writer, one complete frame in flight, ring > 3 maximum-sized frames.
  // Discard unsolicited bytes before opening the next display window.
  uart_flush_input(port);
  // U1102 ties DE to /RE. Allow even the 10 us disabled-receiver
  // enable time before the first start bit (4 us per bit). Assert only
  // after the reply window. IDF repeats assertion on its first FIFO
  // write and owns deassertion at TX_DONE, including a partial enqueue.
  if (uart_set_rts(port,0)!=ESP_OK) {
    display.dropped(); return;
  }
  delayMicroseconds(16);
  const int queued=uart_write_bytes(port,displayTx.bytes,displayTx.length);
  if (queued<=0) {
    // No TX_DONE for a rejected write. Return to receive immediately.
    uart_set_rts(port,1);
    display.dropped(); return;
  }
  if (queued!=static_cast<int>(displayTx.length)) {
    display.dropped(); phase=Sending; return;
  }
  announced = true;
  phase=pollFrame ? PollSending : Sending;
}
}

uint64_t bootIdentity(){return bootId;}
void beginPorts() {
  esp_fill_random(&bootId,sizeof(bootId));
  pinMode(board::usbVbusValid,INPUT);
  gpio_set_level(gpio_num_t(board::rs485De),LOW);
  pinMode(board::rs485De,OUTPUT);
  if (!board::wiredDisplay) {
    pinMode(board::rs485Rx,INPUT_PULLDOWN);
    pinMode(board::rs485Tx,INPUT_PULLDOWN);
    return;
  }
  uart_config_t config{};
  config.baud_rate=REV1_RS485_BAUD; config.data_bits=UART_DATA_8_BITS;
  config.parity=UART_PARITY_DISABLE; config.stop_bits=UART_STOP_BITS_1;
  config.flow_ctrl=UART_HW_FLOWCTRL_DISABLE; config.source_clk=UART_SCLK_DEFAULT;
  rsReady = uart_driver_install(port,1024,1024,0,nullptr,0)==ESP_OK &&
      uart_param_config(port,&config)==ESP_OK &&
      uart_set_mode(port,UART_MODE_RS485_HALF_DUPLEX)==ESP_OK &&
      uart_set_rts(port,1)==ESP_OK &&  // IDF level 1 drives RTS low before routing it to DE.
      uart_set_pin(port,board::rs485Tx,board::rs485Rx,board::rs485De,UART_PIN_NO_CHANGE)==ESP_OK;
  display.attach();
  nextPoll=esp_timer_get_time()+50000;  // Start the link with a HELLO.
}

void servicePorts(const uint8_t (&monitor)[28], uint16_t health, uint32_t canLoss,uint32_t restartCount) {
  uint8_t status[20]{};
  uint32_t loss=0,free=0;
  const bool ready=recording::wireStatus(status[0],status[1],loss,free);
  rev1_put_u16(status+2,health); rev1_put_u32(status+4,canLoss); rev1_put_u32(status+8,loss);
  rev1_put_u32(status+12,usb.drops()+display.drops()); rev1_put_u32(status+16,free);
  const uint16_t caps=REV1_CAP_SD|REV1_CAP_RACECHRONO|REV1_CAP_USB|REV1_CAP_CAN2|(rsReady ? REV1_CAP_RS485 : 0);
  uint8_t snapshot[32];recording::storageStatus(snapshot,restartCount);
  const State state{bootId,caps,ready ? status : nullptr,monitor,snapshot};
  const uint64_t now=esp_timer_get_time();
  usbService(now,state);
  displayService(esp_timer_get_time(),state);
}

void printPorts(Print& out) {
  out.printf("Wired USB vbus=%u open=%u frame_errors=%lu tx_drops=%lu; RS485 ready=%u frame_errors=%lu tx_drops=%lu unexpected=%lu\n",
      vbus,attached,(unsigned long)usbRx.errors(),(unsigned long)usb.drops(),rsReady,
      (unsigned long)displayRx.errors(),(unsigned long)display.drops(),(unsigned long)unexpectedReplies);
}
}
