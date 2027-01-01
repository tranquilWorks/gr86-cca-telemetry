#include "board_io.h"
#include <Arduino.h>
#include <Wire.h>
#include <esp_lcd_panel_rgb.h>
#include <esp_lcd_panel_ops.h>
#include "glyphs.h"
#include "route_usb.h"
#include "pace_capture.h"
#include "pace_clock.h"
#include <esp_heap_caps.h>

extern "C" uint32_t pace_rgb_odd_frames(void);

namespace panel {
namespace {
uint8_t touchAddress = 0;
volatile uint32_t syncCount=0, dmaCount=0;
bool IRAM_ATTR onSync(esp_lcd_panel_handle_t,const esp_lcd_rgb_panel_event_data_t*,void*) {
    syncCount=syncCount+1;
    return false;
}
bool IRAM_ATTR onFrame(esp_lcd_panel_handle_t,const esp_lcd_rgb_panel_event_data_t*,void*) {
    dmaCount=dmaCount+1;
    return false;
}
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

uint32_t refreshCount() { return syncCount; }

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
    // Stage scanout in two internal 10-line DMA buffers so PSRAM writes
    // during a widget redraw do not starve the continuous RGB stream.
    cfg.bounce_buffer_size_px=width*10;
    cfg.dma_burst_size=64;
    esp_lcd_rgb_panel_event_callbacks_t callbacks{};
    callbacks.on_vsync=onSync;
    callbacks.on_frame_buf_complete=onFrame;
    cfg.hsync_gpio_num = 46; cfg.vsync_gpio_num = 3; cfg.de_gpio_num = 5;
    cfg.pclk_gpio_num = 7; cfg.disp_gpio_num = -1;
    const int pins[] = {14,38,18,17,10,39,0,45,48,47,21,1,2,42,41,40};
    memcpy(cfg.data_gpio_nums, pins, sizeof(pins));
    frame = static_cast<uint16_t*>(ps_malloc(width * height * sizeof(*frame)));
    return frame && esp_lcd_new_rgb_panel(&cfg, &lcd) == ESP_OK &&
           esp_lcd_rgb_panel_register_event_callbacks(lcd,&callbacks,nullptr)==ESP_OK &&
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
namespace {
pace::Renderer renderer;
pace::CurrentClock currentClock;
uint32_t clockTicks=0;
pace::Capture capture;
uint16_t* tile=nullptr;
unsigned draws=0, peakUs=0, lastAt=0, maxGap=0, bootUs=0, writes=0;
uint64_t totalUs=0;
bool submit(int x,int y,int endX,int endY,const uint16_t* pixels) {
    ++writes;
    if (esp_lcd_panel_draw_bitmap(lcd,x,y,endX,endY,pixels)!=ESP_OK) {
        capture.lcd=nullptr;
        return false;
    }
    capture.changed(x,y,endX,endY);
    return true;
}
}
void showPace(const pace::View& view, const phone_monitor::Lines&) {
    if (!draws) {
        // The RGB driver copies each tile into its PSRAM framebuffer. Avoid
        // reading the source from the same external bus on every update.
        tile=static_cast<uint16_t*>(heap_caps_malloc(pace::tilePixels*sizeof(uint16_t),
                                                    MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));
    }
    const uint32_t start=micros();
    const auto display=pace::format(currentClock.present(view,dashlink::nowMs()));
    const bool tick=currentClock.active && strcmp(renderer.last.clock[1],display.clock[1]);
    renderer.draw(display,renderer.initialized && tile ? tile : frame,submit);
    if (tick && renderer.initialized) ++clockTicks;
    const unsigned elapsed=micros()-start;
    if (!draws) bootUs=elapsed;
    else {
        totalUs+=elapsed;
        if (elapsed>peakUs) peakUs=elapsed;
        if (draws>1 && start-lastAt>maxGap) maxGap=start-lastAt;
    }
    lastAt=start;
    ++draws;
}
void captureStep() { capture.step(); }
void screenshot(const char* request) {
    static char packet[900];
    if (!strcmp(request,"PACE SNAP")) {
        void* pixels=nullptr;
        if (tile && renderer.initialized &&
            esp_lcd_rgb_panel_get_frame_buffer(lcd,1,&pixels)==ESP_OK && pixels)
            capture.start(static_cast<const uint16_t*>(pixels),frame);
        else capture.lcd=nullptr;
    }
    unsigned row=0,x=0;
    if (sscanf(request,"PACE PIX %u %u",&row,&x)==2 && capture.packet(row,x,packet))
        route_io::usbOutput.report("%s\n",packet);
    else route_io::usbOutput.report("SNAP %u %u %s\n",capture.id,capture.rows,
        !capture.lcd?"UNAVAILABLE":capture.busy()?"BUSY":"READY");
}
void paceStatus() {
    const auto& d=renderer.last;
    char value[5][16]{};
    for (int i=0;i<5;i++) {
        const auto& c=d.card[i];
        if (c.quality==pace::Quality::ok || c.quality==pace::Quality::low)
            snprintf(value[i],sizeof value[i],"%ld",long(c.number));
        else strcpy(value[i],"--");
    }
    route_io::usbOutput.report("PACE draws=%u writes=%u bootUs=%u meanUs=%u peakUs=%u maxGapUs=%u errors=%u clip=%u heap=%u psram=%u stack=%u tile=%u sync=%u dma=%u oddEof=%u rpm=%s psi=%s oilF=%s coolantF=%s intakeF=%s fuel=%s oilFill=%u oilQ=%u lap=%s now=%s last=%s best=%s delta=%s ticks=%u lagMs=%u state=%s\n",
        draws,writes,bootUs,draws>1?unsigned(totalUs/(draws-1)):0u,peakUs,maxGap,
        renderer.failures,renderer.clipped,unsigned(ESP.getFreeHeap()),unsigned(ESP.getFreePsram()),
        unsigned(uxTaskGetStackHighWaterMark(nullptr)),unsigned(tile!=nullptr),unsigned(syncCount),unsigned(dmaCount),unsigned(pace_rgb_odd_frames()),d.rpm,value[0],value[1],value[2],value[3],value[4],
        d.card[0].fill,unsigned(d.card[0].quality),d.clock[0]+4,d.clock[1],d.clock[2],d.clock[3],d.clock[4],
        unsigned(clockTicks),currentClock.active?unsigned(currentClock.raw-currentClock.shown):0u,d.state);
}
} // namespace panel
