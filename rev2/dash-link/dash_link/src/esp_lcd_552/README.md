# Display-local ESP-IDF RGB driver

This sketch uses Arduino-ESP32 3.3.6 (ESP-IDF 5.5.2) on the ESP32-S3. The stock library enables CONFIG_LCD_RGB_RESTART_IN_VSYNC. In that configuration its DMA restarts at buffer zero each frame, while the original software EOF counter carries across the restart. One odd event count can leave subsequent refills writing into the buffer being scanned.

This folder overrides just the RGB panel translation unit for the display. It preserves the 16 MHz clock, RGB pins, framebuffer, two 10-row buffers and drawing calls. The fix follows [Espressif's release/v5.5 restart logic](https://github.com/espressif/esp-idf/blob/release/v5.5/components/esp_lcd/rgb/esp_lcd_panel_rgb.c#L1088-L1155). It resets the buffer index under the existing spinlock at VSYNC and before initial fill. The extra oddEof field in PACE STATUS counts odd event totals at VSYNC since boot. A startup event or temporary load can increment it. It does not measure optical corruption.

The upstream files below are Apache-2.0. The original copyright headers and license are retained. File hashes are for the original files before the local change, relative to [esp-idf v5.5.2 components/esp_lcd](https://github.com/espressif/esp-idf/tree/v5.5.2/components/esp_lcd).

| Input | SHA-256 |
| --- | --- |
| rgb/esp_lcd_panel_rgb.c | d390978ed360cecf1f1e4db91e9b1dbdc0f626d5f14312363946981939b37088 |
| rgb/rgb_lcd_rotation_sw.h | c623989c33f0d43015cd215f79490b95850f02212dece6e0941a23a591bcdf9b |
| priv_include/esp_lcd_common.h | bbff1d2b72f1f6b255112557a45fef28ce3be5d652541f1203fdc403225b085c |

Run check.sh for the decision logic test with both restart policies. On an Arduino core change, review the bundled ESP-IDF driver before rebuilding. Once it contains the fix, remove this override, the board_io.cpp counter, and the matching host test. Do not modify the shared Arduino installation.
