"""Exercise the driver's actual VSYNC decision with GDMA calls stubbed on host."""
from pathlib import Path
import os
import subprocess
import tempfile

base = Path(__file__).resolve().parents[1]
driver = (base / "dash_link/src/esp_lcd_552/esp_lcd_panel_rgb.c").read_text()
start = driver.index("static volatile uint32_t pace_odd_eof_frames")
end = driver.index("    if (!do_restart)", start)
prefix = driver[start:end]
harness = """
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#define IRAM_ATTR
static int locked;
#define portENTER_CRITICAL_ISR(p) assert(!locked++)
#define portEXIT_CRITICAL_ISR(p) assert(locked-- == 1)
typedef struct {
    unsigned bb_size, fb_bits_per_pixel, bb_eof_count, expect_eof_count;
    struct { bool need_restart; } flags;
} esp_rgb_panel_t;
static bool restarted;
""" + prefix + """
    (void)bb_size_px;
    restarted = do_restart;
}
int main(void) {
    esp_rgb_panel_t panel = {.bb_size=16000, .fb_bits_per_pixel=16, .expect_eof_count=48};
    unsigned odd=0;
    for (unsigned count=0; count<=50; ++count) {
        panel.bb_eof_count=count;
        lcd_rgb_panel_try_restart_transmission(&panel);
        assert(!locked && panel.bb_eof_count==0);
        assert(restarted == (CONFIG_LCD_RGB_RESTART_IN_VSYNC || count!=48));
        odd += count & 1;
        assert(pace_rgb_odd_frames()==odd);
    }
    panel.bb_eof_count=48;
    panel.flags.need_restart=true;
    lcd_rgb_panel_try_restart_transmission(&panel);
    assert(restarted && panel.bb_eof_count==0 && !locked);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as work:
    binary = Path(work) / "restart"
    for enabled in (0, 1):
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                        f"-DCONFIG_LCD_RGB_RESTART_IN_VSYNC={enabled}", "-x", "c", "-",
                        "-o", str(binary)], input=harness, text=True, check=True)
        subprocess.run([str(binary)], check=True)
print("PASS LCD VSYNC restart resets bounce index for 0..50 EOF events with both policies")
