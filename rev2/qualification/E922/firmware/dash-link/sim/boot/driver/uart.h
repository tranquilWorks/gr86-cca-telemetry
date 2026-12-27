#pragma once
#include <Arduino.h>
#include <cassert>
#include <algorithm>
using uart_port_t = int;
constexpr int UART_NUM_2 = 2, UART_DATA_8_BITS = 8, UART_PARITY_DISABLE = 0, UART_STOP_BITS_1 = 1,
              UART_HW_FLOWCTRL_DISABLE = 0, UART_SCLK_DEFAULT = 0, UART_PIN_NO_CHANGE = -1,
              UART_MODE_RS485_HALF_DUPLEX = 1, ESP_OK = 0;
struct uart_config_t { int baud_rate, data_bits, parity, stop_bits, flow_ctrl, source_clk; };
inline int uart_driver_install(int,int,int,int,void*,int) { return ESP_OK; }
inline int uart_param_config(int port, const uart_config_t* c) {
    assert(port == 2 && c->baud_rate == 250000 && c->data_bits == 8 && c->stop_bits == 1 && !c->parity);
    return ESP_OK;
}
inline int uart_set_pin(int, int tx, int rx, int de, int) {
    // Spare sender dev kit. The logger 35/36 and DE 21 are tested in interfaces/links.cpp.
    assert(tx == 17 && rx == 18 && de == 21);
    return ESP_OK;
}
inline int uart_set_mode(int, int mode) { assert(mode == UART_MODE_RS485_HALF_DUPLEX); return ESP_OK; }
inline int uart_set_rts(int p,int n) { assert(p==2 && (n==0 || n==1)); return ESP_OK; }
namespace host {
inline bool cable = false;
inline unsigned replies = 0, packets = 0;
inline bool corrupt = false;
}
inline int uart_write_bytes(int,const uint8_t* p,size_t n) {
    Serial1.readyAt = host::clock*1000 + 16 + n*40;  // DE setup plus payload
    if (host::cable) {
        assert(Serial1.input.empty() && Serial1.output.empty());
        Serial1.input.assign(p,p+n);
        if (host::corrupt) { Serial1.input.at(5) ^= 2; host::corrupt = false; }
        ++host::packets;
    }
    return int(n);
}
inline int uart_wait_tx_done(int,int) { return host::clock*1000 >= Serial1.readyAt ? ESP_OK : 1; }
inline void uart_flush_input(int) { assert(Serial1.output.empty()); }
inline int uart_read_bytes(int,uint8_t* data, size_t n,int) {
    if (host::clock*1000 < Serial1.arrival) return 0;
    n = std::min(n,Serial1.output.size());
    if (n) ++host::replies;
    for (size_t i = 0; i < n; ++i) {
        data[i] = Serial1.output.front();
        Serial1.output.pop_front();
    }
    return int(n);
}
