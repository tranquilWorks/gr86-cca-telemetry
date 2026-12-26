#include "can2.h"
#include "board.h"
#include "status_io.h"
#include "gjp_flex.h"
#include "recording/recorder.h"
#include "recording/can2_record.h"
#include <Arduino.h>
#include <SPI.h>
#include <driver/gpio.h>
#include <esp_timer.h>

namespace can2 {
namespace {
// MCP2518FD DS20006027B, tables 3-2, 3-6 and 4-1. IOCON writes must be
// single-byte transactions. GPIO0 drives TCAN3403 standby; GPIO1 drives J705 enable.
constexpr uint16_t oscStatus=0xe01,direction=0xe04,latch=0xe05,pins=0xe06,mode=0xe07;
constexpr uint16_t controllerMode=0x002,requestedMode=0x003,fifoControl=0x05c,fifoStatus=0x060,fifoAddress=0x064;
constexpr uint8_t standby=1,display=2,configuration=4,listenOnly=3;
SPIClass bus(FSPI);
enum class State { probing,waitConfig,ready,waitListen,listening };
State state=State::probing;
enum class DisplayState { unknown, off, awaitFaultLow, awaitFaultRelease, monitoring };
DisplayState displayState=DisplayState::unknown;
// SD-B.2 commissioning cutoff for C1101 = 470 nF. See hardware/rev1/display_startup.py.
constexpr uint32_t displayStartupMs=150;
uint32_t displayStartedAt=0;
uint32_t due=0,pollDue=0,modeDeadline=0,errors=0,powerTrips=0,frames=0,overflows=0,malformed=0;
uint16_t generation=0;
bool busReady=false,needGap=true;
bool displayFaultLatched=false;
bool resumeAfterLineFault=false, waitingForStableLine=false;
uint32_t lineGoodSince=0;
bool initialRequest=board::autoDisplay;
uint8_t automaticRestarts=0;
constexpr unsigned fifoCapacity = 12;
unsigned queuedBeforeProfile = 0;
uint64_t lastGjpServiceUs = 0;

void selectDecoder(bool enabled, uint64_t nowUs, bool fifoOccupied) {
  queuedBeforeProfile = enabled && fifoOccupied ? fifoCapacity : 0;
  lastGjpServiceUs = nowUs;
  gjp::select(enabled, nowUs);
}

// E8 has no source resistors on the expansion SPI bus. Start one drive
// step below the default. The setting is not a calibrated impedance.
bool setExpansionDrive(int pin) {
  const auto gpio=static_cast<gpio_num_t>(pin);
  gpio_drive_cap_t applied=GPIO_DRIVE_CAP_DEFAULT;
  return gpio_set_drive_capability(gpio,GPIO_DRIVE_CAP_1)==ESP_OK &&
         gpio_get_drive_capability(gpio,&applied)==ESP_OK && applied==GPIO_DRIVE_CAP_1;
}
void exchange(bool write,uint16_t address,uint8_t* data,unsigned size) {
  bus.beginTransaction(SPISettings(4000000,MSBFIRST,SPI_MODE0));
  digitalWrite(board::can2Cs,LOW);
  // DS20006027B table 7-6. Guard the first and last clock and CS high
  // recovery even if a different SPI backend changes call latency.
  delayMicroseconds(1);
  bus.transfer(((write?2:3)<<4)|(address>>8));
  bus.transfer(static_cast<uint8_t>(address));
  for (unsigned i=0;i<size;++i) {
    const uint8_t received=bus.transfer(write?data[i]:0);
    if (!write) data[i]=received;
  }
  delayMicroseconds(1);
  digitalWrite(board::can2Cs,HIGH);
  delayMicroseconds(1);
  bus.endTransaction();
}
uint8_t readByte(uint16_t address) { uint8_t value;exchange(false,address,&value,1);return value; }
void writeByte(uint16_t address,uint8_t byte) { exchange(true,address,&byte,1); }
uint32_t readWord(uint16_t address) {
  uint8_t bytes[4];exchange(false,address,bytes,sizeof(bytes));return rev1_get_u32(bytes);
}
bool checkedWord(uint16_t address,uint32_t value) {
  uint8_t bytes[4];rev1_put_u32(bytes,value);exchange(true,address,bytes,sizeof(bytes));
  return readWord(address)==value;
}

bool oscillatorReady() {
  const uint8_t status=readByte(oscStatus);
  // 20 MHz crystal, no PLL or clock divider. The timing table requires this
  // clock configuration; use a conservative 4 MHz SPI clock throughout.
  return (status&4) && !(status&~0x15) && (readByte(0xe00)&0x15)==0;
}
bool pinsMatch(uint8_t command) {
  return (readByte(latch)&3)==command && (readByte(pins)&3)==command;
}
bool displayRequested() {
  return displayState!=DisplayState::unknown && displayState!=DisplayState::off;
}
bool configurePins() {
  writeByte(latch,standby);
  writeByte(mode,3);
  writeByte(direction,display); // GPIO1 input, R1108 pulls enable low.
  return (readByte(mode)&3)==3 && (readByte(direction)&0x43)==display && pinsMatch(standby);
}
void lost(uint32_t now) {
  resumeAfterLineFault=false;
  if (gjp::selected()) gjp::select(false, 0);
  if (displayRequested()) displayFaultLatched=true;
  writeByte(latch,standby); // Best effort only. Report unknown if readback was lost.
  writeByte(direction,display);
  displayState=DisplayState::unknown;needGap=true;state=State::probing;due=now+1000;++errors;
}
bool drive(bool phyStandby,bool displayOn) {
  const uint8_t command=(phyStandby?standby:0)|(displayOn?display:0);
  // Release GPIO1 before clearing LAT1. Preload LAT1 before enabling its driver.
  if (!displayOn) writeByte(direction,display);
  writeByte(latch,command);
  if ((readByte(latch)&3)!=command) return false;
  if (displayOn) writeByte(direction,0);
  return (readByte(direction)&0x43)==(displayOn?0:display) && pinsMatch(command);
}
bool supplyGood() {
  const auto feedback = status_io::power(millis());
  return digitalRead(board::coreRailsGood)==HIGH && feedback.valid && feedback.lineGood && feedback.efuseReleased;
}
void serviceDisplay(uint32_t now) {
  if (!displayRequested()) return;
  const auto feedback = status_io::power(now);
  const bool coreGood = digitalRead(board::coreRailsGood)==HIGH;
  const bool released = feedback.efuseReleased;
  if (coreGood && feedback.valid && !feedback.lineGood) {
    // Only an observed upstream cutoff permits automatic restart.
    resumeAfterLineFault = automaticRestarts < 2;
    waitingForStableLine = false;
  }
  if (coreGood && feedback.valid && feedback.lineGood) {
    if (displayState==DisplayState::monitoring) {
      if (released) return;
    } else if (now-displayStartedAt < displayStartupMs) {
      if (!released) displayState=DisplayState::awaitFaultRelease;
      else if (displayState==DisplayState::awaitFaultRelease) {
        displayState=DisplayState::monitoring;
        displayFaultLatched=false;
      }
      return;
    }
  }
  ++powerTrips;
  displayFaultLatched=true;
  if (drive(state!=State::listening,false)) displayState=DisplayState::off;
  else lost(now);
}
void requestMode(uint8_t target,State wait,uint32_t now) {
  writeByte(requestedMode,target);state=wait;modeDeadline=now+100;due=now+2;
}

bool configureReceiver() {
  // Only called in confirmed Configuration mode, hardware PHY in standby.
  // Remove stale filter enables and TX queue allocation before enabling FIFO1.
  writeByte(controllerMode,0);
  writeByte(0x000,0x20); // ISO CRC, no data-byte filters
  for (unsigned i=0;i<32;++i) writeByte(0x1d0+i,0);
  if ((readByte(controllerMode)&0x18) || (readByte(0x000)&0x3f)!=0x20) return false;
  // 20 MHz/(1+31+8) = 500 kbit/s, 20 MHz/(1+7+2) = 2 Mbit/s, both at 80%.
  if (!checkedWord(0x004,0x001e0707) || !checkedWord(0x008,0x00060101) ||
      !checkedWord(0x00c,0) || !checkedWord(0x014,0) || !checkedWord(0x014,0x00010013)) return false;
  // 12 objects, 64 bytes each, SOF timestamp. FIFO/CRC/TX mode bits stay clear.
  // FIFO FRESET can self-clear independently, so verify only the defined fields.
  writeByte(fifoControl+3,0xeb);
  writeByte(fifoControl,0x29);
  if (readByte(fifoControl+3)!=0xeb || readByte(fifoControl)!=0x29 ||
      !checkedWord(0x1f0,0) || !checkedWord(0x1f4,0)) return false;
  writeByte(0x1d0,0x81); // All standard/extended IDs into receive-only FIFO1.
  writeByte(0x01e,2);    // RXIE on the dedicated INT output.
  return readByte(0x1d0)==0x81 && (readByte(0x01e)&2);
}
void receive(uint32_t now) {
  if (digitalRead(board::can2Int)!=LOW && static_cast<int32_t>(now-pollDue)<0) return;
  pollDue=now+3;
  for (unsigned i=0;i<3;++i) {
    const uint8_t status=readByte(fifoStatus);
    if (status&0xf0) { lost(now);return; }  // TX status bits read zero in an RX FIFO.
    if (status&8) {
      ++overflows;needGap=true;writeByte(fifoStatus,0);
    }
    if (!(status&1)) { queuedBeforeProfile = 0; return; }
    const uint32_t offset=readWord(fifoAddress);
    constexpr unsigned objectSize=76;
    if ((offset&3) || offset>2048-objectSize) { lost(now);return; }
    uint8_t object[objectSize];
    exchange(false,0x400+offset,object,sizeof(object));
    const uint64_t readUs=esp_timer_get_time();
    writeByte(fifoControl+1,1); // UINC only, never TXREQ.
    recording::Can2Frame frame;
    if (!recording::parseRxObject(object,frame)) { ++malformed;needGap=true;continue; }
    if (queuedBeforeProfile) {
      --queuedBeforeProfile;
    } else if (gjp::accepts(frame)) {
      // TBC and FIFO SOF are the same 1 MHz counter. Use a host time just before
      // the counter read so SPI transfer time never makes an old sample younger.
      const uint64_t hostUs = esp_timer_get_time();
      const uint32_t ageUs = readWord(0x010) - frame.controllerUs;
      if (ageUs <= 1000000 && ageUs <= hostUs) gjp::observe(frame, hostUs - ageUs);
    }
    recording::Record group[7];
    const unsigned count=recording::can2Records(frame,readUs,generation,needGap,group);
    recording::captureCan2Group(group,count);
    ++frames;needGap=false;
  }
}
}

void begin() {
  gpio_set_level(gpio_num_t(board::can2Cs),HIGH);
  pinMode(board::can2Cs,OUTPUT);
  pinMode(board::can2Int,INPUT);
  due=millis();
}
void service(uint32_t now) {
  if (state == State::listening && gjp::selected()) {
    const uint64_t clockUs = esp_timer_get_time();
    if (clockUs - lastGjpServiceUs >= (UINT64_C(1) << 32)) queuedBeforeProfile = fifoCapacity;
    lastGjpServiceUs = clockUs;
    gjp::service(clockUs);
  }
  serviceDisplay(now);
  if ((initialRequest || resumeAfterLineFault) && displayState == DisplayState::off) {
    const auto feedback = status_io::power(now);
    if (!feedback.valid || digitalRead(board::coreRailsGood)!=HIGH) {
      waitingForStableLine = false;
      resumeAfterLineFault = false;
    } else if (!supplyGood()) {
      waitingForStableLine = false;
    } else if (!waitingForStableLine) {
      waitingForStableLine = true;
      lineGoodSince = now;
    } else if (now - lineGoodSince >= 500 && (state==State::listening || state==State::ready)) {
      if (resumeAfterLineFault) ++automaticRestarts;
      initialRequest = resumeAfterLineFault = waitingForStableLine = false;
      if (!requestDisplay(true)) displayFaultLatched=true;
    }
  }
  if (state==State::listening) receive(now);
  if (static_cast<int32_t>(now-due)<0) return;
  if (state==State::probing) {
    if (!busReady) busReady=bus.begin(board::can2Clock,board::can2Miso,board::can2Mosi,board::can2Cs);
    if (!busReady || !setExpansionDrive(board::can2Clock) ||
        !setExpansionDrive(board::can2Mosi)) { ++errors;due=now+1000;return; }
    if (!oscillatorReady() || !configurePins()) { lost(now);return; }
    displayState=DisplayState::off;
    requestMode(configuration,State::waitConfig,now);
    return;
  }
  if (state==State::waitConfig || state==State::waitListen) {
    const bool entering=state==State::waitListen;
    if ((readByte(controllerMode)>>5)==(entering?listenOnly:configuration)) {
      if (entering && !drive(false,displayRequested())) { lost(now);return; }
      state=entering?State::listening:State::ready;
      if (entering) { ++generation;needGap=true;pollDue=now; }
      due=now;
    } else if (static_cast<int32_t>(now-modeDeadline)>=0) lost(now);
    else due=now+2;
    return;
  }
  const bool listening=state==State::listening;
  const uint8_t command=(listening?0:standby)|(displayRequested()?display:0);
  if (!oscillatorReady() || (readByte(controllerMode)>>5)!=(listening?listenOnly:configuration) ||
      (readByte(mode)&3)!=3 || (readByte(direction)&0x43)!=(displayRequested()?0:display) || !pinsMatch(command)) { lost(now);return; }
  due=now+50;
}
bool requestDisplay(bool enable) {
  if (!board::wiredDisplay && enable) return false;
  if (!enable) initialRequest=resumeAfterLineFault=waitingForStableLine=false;
  if (enable && displayRequested()) {
    serviceDisplay(millis()); // A duplicate request cannot restart the timeout.
    if (!displayRequested()) return false;
    const bool activePhy=state==State::listening;
    if ((readByte(direction)&0x43)!=0 || !pinsMatch((activePhy?0:standby)|display)) {
      lost(millis());return false;
    }
    return true;
  }
  if (state==State::probing || (enable && (state==State::waitConfig || state==State::waitListen || !supplyGood()))) return false;
  if (drive(state!=State::listening,enable)) {
    displayState=enable?DisplayState::awaitFaultLow:DisplayState::off;
    if (enable) {
      initialRequest=false;
      resumeAfterLineFault=false;
      displayStartedAt=millis();
      serviceDisplay(displayStartedAt);
      return displayRequested();
    }
    return true;
  }
  if (enable) displayFaultLatched=true;
  lost(millis());return false;
}
bool requestListen(bool enable, ListenProfile profile) {
  const bool decodeGjp = enable && profile == ListenProfile::gjpGen2v334;
  if (enable && state==State::listening) {
    if (gjp::selected() != decodeGjp) selectDecoder(decodeGjp, esp_timer_get_time(), readByte(fifoStatus) & 1);
    return true;
  }
  if (!enable && state==State::ready) return true;
  if (enable && state==State::ready) {
    if (configureReceiver()) {
      selectDecoder(decodeGjp, esp_timer_get_time(), false);
      requestMode(listenOnly,State::waitListen,millis());
      return true;
    }
    lost(millis());return false;
  }
  if (!enable && (state==State::listening || state==State::waitListen)) {
    if (drive(true,displayRequested())) {
      gjp::select(false, 0);
      requestMode(configuration,State::waitConfig,millis());
      return true;
    }
    lost(millis());
  }
  return false;
}
bool displayPowerFault() { return displayFaultLatched; }
void printStatus(Print& out) {
  const char* status=state==State::ready?"standby":state==State::listening?"listen-500k/2M":
      state==State::probing?"unconfirmed":"waiting";
  const char* phase=displayState==DisplayState::monitoring?"monitoring":
      displayState==DisplayState::awaitFaultLow?"await-fault-low":
      displayState==DisplayState::awaitFaultRelease?"await-release":
      displayState==DisplayState::off?"off":"unknown";
  out.printf("CAN2=%s decoder=%s display_enable=%s display_phase=%s display_fault=%u trips=%lu spi_errors=%lu frames=%lu overflow_events=%lu malformed=%lu\n",
             status,gjp::selected()?"gjp-gen2-obd2-3.3.4":"raw",!board::wiredDisplay?"absent":displayState==DisplayState::unknown?"unknown":displayRequested()?"high":"low",phase,displayFaultLatched,(unsigned long)powerTrips,(unsigned long)errors,
             (unsigned long)frames,(unsigned long)overflows,(unsigned long)malformed);
}
}
