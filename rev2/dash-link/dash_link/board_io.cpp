#include "board_io.h"
#include <Arduino.h>
#include <Wire.h>
#include <esp_lcd_panel_rgb.h>
#include <esp_lcd_panel_ops.h>
#include "glyphs.h"

namespace panel {
namespace {
uint8_t touchAddress = 0;
esp_lcd_panel_handle_t lcd = nullptr;
uint16_t* frame = nullptr;
constexpr int width = 800, height = 480;
constexpr uint8_t outputs = 0x1e;  // TP_RST, backlight, LCD_RST and inactive SD_CS.

bool writeByte(uint8_t address, uint8_t value) {
    Wire.beginTransmission(address);
    Wire.write(value);
    return Wire.endTransmission() == 0;
}
bool readReg(uint8_t address, uint16_t reg, uint8_t* out, size_t n) {
    Wire.beginTransmission(address);
    Wire.write(uint8_t(reg >> 8));
    Wire.write(uint8_t(reg));
    if (Wire.endTransmission(false) || Wire.requestFrom(address, n) != n) return false;
    for (size_t i = 0; i < n; ++i) out[i] = Wire.read();
    return true;
}
void line(int y, const char* text, uint16_t color = 0xffff) {
    for (int x = 20; *text && x + 20 <= width; ++text, x += 24) {
        const auto& glyph = font[(*text >= ' ' && *text <= 'Z' ? *text : '?') - ' '];
        for (int row = 0; row < 7; ++row)
            for (int col = 0; col < 5; ++col)
                if (glyph[row] & (16 >> col))
                    for (int dy = 0; dy < 4; ++dy)
                        for (int dx = 0; dx < 4; ++dx)
                            frame[(y + 4 * row + dy) * width + x + 4 * col + dx] = color;
    }
}
}  // namespace

void beginTouch() {
    Wire.begin(8, 9);
    Wire.setTimeOut(15);
    // GT911 uses IRQ level at reset to select an I2C address. Keep LCD and SD pins steady.
    pinMode(4, OUTPUT);
    digitalWrite(4, LOW);
    if (!writeByte(0x24, 1) || !writeByte(0x38, outputs & ~2u)) return;
    delay(15);
    if (!writeByte(0x38, outputs)) return;
    delay(60);
    pinMode(4, INPUT);
    for (uint8_t address : {0x5d, 0x14}) {
        uint8_t product[4];
        if (readReg(address, 0x8140, product, 4) && !memcmp(product, "911", 3)) {
            touchAddress = address;
            break;
        }
    }
}

int touchReport() {
    if (!touchAddress) return -2;
    uint8_t status;
    if (!readReg(touchAddress, 0x814e, &status, 1)) return -2;
    if (!(status & 0x80)) return -1;
    Wire.beginTransmission(touchAddress);
    Wire.write(uint8_t(0x81)); Wire.write(uint8_t(0x4e)); Wire.write(uint8_t(0));
    return Wire.endTransmission() ? -2 : int(status & 0x0f);
}

bool beginScreen() {
    // Same RGB mapping and timing as the E9.20 display build (SKU 28141).
    esp_lcd_rgb_panel_config_t cfg{};
    cfg.clk_src = LCD_CLK_SRC_DEFAULT;
    cfg.timings.pclk_hz = 16000000;
    cfg.timings.h_res = width; cfg.timings.v_res = height;
    cfg.timings.hsync_pulse_width = cfg.timings.vsync_pulse_width = 4;
    cfg.timings.hsync_back_porch = cfg.timings.hsync_front_porch = 8;
    cfg.timings.vsync_back_porch = cfg.timings.vsync_front_porch = 8;
    cfg.timings.flags.pclk_active_neg = 1;
    cfg.data_width = 16; cfg.num_fbs = 1; cfg.flags.fb_in_psram = 1;
    cfg.hsync_gpio_num = 46; cfg.vsync_gpio_num = 3; cfg.de_gpio_num = 5;
    cfg.pclk_gpio_num = 7; cfg.disp_gpio_num = -1;
    const int pins[] = {14,38,18,17,10,39,0,45,48,47,21,1,2,42,41,40};
    memcpy(cfg.data_gpio_nums, pins, sizeof(pins));
    frame = static_cast<uint16_t*>(ps_malloc(width * height * sizeof(*frame)));
    return frame && esp_lcd_new_rgb_panel(&cfg, &lcd) == ESP_OK &&
           esp_lcd_panel_reset(lcd) == ESP_OK && esp_lcd_panel_init(lcd) == ESP_OK;
}

void show(const dashlink::Snapshot& state) {
    using namespace dashlink;
    const uint64_t now = nowMs();
    const auto& v = state.values;
    char buf[48];
    memset(frame, 0, width * height * sizeof(*frame));
    line(20, phaseName(state.phase), 0x37dc);
    const bool recentOil = now >= v.psiTenths.at && now - v.psiTenths.at < Telemetry::oilMs;
    if (v.psiTenths.fresh(now, Telemetry::oilMs))
        snprintf(buf, sizeof(buf), "OIL PSI   %.1f", v.psiTenths.value / 10.0);
    else if (recentOil && v.oilFlags == 0x20) snprintf(buf, sizeof(buf), "OIL PSI   UNCALIBRATED");
    else if (recentOil && v.oilFlags) snprintf(buf, sizeof(buf), "OIL PSI   FAULT %02X", v.oilFlags);
    else snprintf(buf, sizeof(buf), "OIL PSI   --");
    line(80, buf);
    if (v.speedCentiKmh.fresh(now, Telemetry::gpsMs))
        snprintf(buf, sizeof(buf), "GPS MPH   %.1f", Telemetry::mph(v.speedCentiKmh.value));
    else snprintf(buf, sizeof(buf), "GPS MPH   --");
    line(140, buf);
    if (v.rpm.fresh(now, Telemetry::rpmMs)) snprintf(buf, sizeof(buf), "RPM       %ld", long(v.rpm.value));
    else snprintf(buf, sizeof(buf), "RPM       --");
    line(200, buf);
    line(260, "LAP       -- / PHONE REQUIRED");
    snprintf(buf, sizeof(buf), "RX CAN %u  GPS %u", v.canPackets, v.gpsPackets);
    line(335, buf, 0x37dc);
    line(415, "DOUBLE TAP PHONE / HOLD MONITOR", 0x37dc);
    esp_lcd_panel_draw_bitmap(lcd, 0, 0, width, height, frame);
}
void showMonitor(const phone_monitor::Lines& rows) {
    memset(frame, 0, width * height * sizeof(*frame));
    for (int i = 0; i < 8; ++i) line(15 + 59*i, rows[i], i == 0 || i == 7 ? 0x37dc : 0xffff);
    esp_lcd_panel_draw_bitmap(lcd, 0, 0, width, height, frame);
}
}  // namespace panel
