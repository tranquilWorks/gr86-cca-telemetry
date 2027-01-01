#include <Arduino.h>
#include <esp_random.h>
#include <esp_timer.h>
#include <driver/uart.h>
#include "bench.h"
#include "src/protocol/endpoint.h"
#include "bench_wire.h"

namespace wired {
namespace {
Endpoint display(true);
Decoder displayRx;
Packet displayTx;
uint64_t windowEnd = 0, nextPoll = 0;
bool announced = false, rsReady = false;
#include "cca_ports.inc"
}  // namespace

bool startBus() {
    // The spare dev kit uses free pins, even on modules with octal memory.
    constexpr int tx = 17, rx = 18, de = 21;
    uart_config_t config{};
    config.baud_rate = REV1_RS485_BAUD;
    config.data_bits = UART_DATA_8_BITS;
    config.parity = UART_PARITY_DISABLE;
    config.stop_bits = UART_STOP_BITS_1;
    config.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
    config.source_clk = UART_SCLK_DEFAULT;
    rsReady = uart_driver_install(port,1024,1024,0,nullptr,0)==ESP_OK &&
              uart_param_config(port,&config)==ESP_OK &&
              uart_set_pin(port,tx,rx,de,UART_PIN_NO_CHANGE)==ESP_OK &&
              uart_set_mode(port,UART_MODE_RS485_HALF_DUPLEX)==ESP_OK;
    display.attach();
    nextPoll = esp_timer_get_time()+50000;
    return rsReady;
}
}  // namespace wired

namespace {
uint64_t bootId;
bench::Console console;
wired::Endpoint relay(true);
uint64_t relayUntil = 0, pollAt = 0;
uint32_t requestId = 0;
bool paused = false;
uint8_t lap[28]{};
wired::State state{0, REV1_CAP_RACECHRONO, nullptr, lap};

void command(const char* line) {
    const uint64_t now = esp_timer_get_time();
    if (!strcmp(line, "BENCH ON")) {
        if (now >= relayUntil) {
            relay.attach();
            pollAt = now + 50000;
        }
        relayUntil = now + 3000000;
    } else if (!strcmp(line, "BENCH OFF")) relayUntil = 0;
    else if (!strncmp(line, "BUS ", 4) && now < relayUntil) {
        uint8_t bytes[bench::maxBytes];
        const auto size = bench::decode(line, bytes);
        wired::Decoder decoder;
        wired::FrameView frame{};
        for (size_t i = 0; i < size; ++i) {
            if (decoder.feed(bytes[i],frame) && frame.type == REV1_COMMAND && frame.length >= 8 &&
                rev1_get_u32(frame.payload) == requestId) relay.command(frame, state);
        }
    } else if (!strcmp(line, "OIL FAULT")) bench::oilFault(true);
    else if (!strcmp(line, "OIL OK")) bench::oilFault(false);
    else if (!strcmp(line, "GPS LOST")) bench::gpsLoss(true);
    else if (!strcmp(line, "GPS OK")) bench::gpsLoss(false);
    else if (!strcmp(line, "WIRE OFF")) paused = true;
    else if (!strcmp(line, "WIRE ON")) paused = false;
    else if (!strcmp(line,"RC STATUS")) {
        const auto s = bench::radioStatus(now);
        Serial.printf("RCB ms=%llu link=%d session=%u gps=%d can=%d filter=%d oilPID=%d rpmPID=%d sent=%u failed=%u rpm=%u psi10=%u\n",
                      (unsigned long long)(now/1000),s.link,unsigned(s.sessions),s.gps,s.can,s.filtered,
                      s.oilAllowed,s.rpmAllowed,unsigned(s.sent),unsigned(s.failed),s.rpm,s.psi10);
    }
    else if (!strcmp(line, "STATUS"))
        Serial.printf("GR86 BENCH BLE=%d RS485=%d POLLS=%lu ERRORS=%lu\n",
                      int(bench::connected()), int(wired::rsReady), (unsigned long)wired::pollId,
                      (unsigned long)wired::displayRx.errors());
}

void serviceRelay(uint64_t now) {
    if (now >= relayUntil) return;
    wired::Packet packet;
    if (now >= pollAt && !relay.replyPending()) {
        if (relay.poll(++requestId, now, packet)) bench::send(Serial, packet);
        pollAt = now + 100000;
    } else if (relay.next(now, state, packet)) bench::send(Serial, packet);
}
}  // namespace

void setup() {
    Serial.setRxBufferSize(2048);
    Serial.setTxBufferSize(4096);
    Serial.begin(115200);
    esp_fill_random(&bootId, sizeof(bootId));
    state.bootId = bootId;
    if (wired::startBus()) state.capabilities |= REV1_CAP_RS485;
    bench::begin();
    Serial.println("GR86 BENCH / synthetic 30 s circuit / STATUS for link state");
}

void loop() {
    console.read(Serial, command);
    const uint64_t now = esp_timer_get_time();
    bench::step(now);
    bench::monitor(esp_timer_get_time(), lap);
    if (!paused) {
        wired::displayService(esp_timer_get_time(), state);
        serviceRelay(esp_timer_get_time());
    }
    delay(1);
}
