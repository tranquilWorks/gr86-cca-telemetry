# CCA Pace display

The Waveshare 28141 draws an 800 × 480 RGB565 dashboard from typed readings in `dash_link/pace.cpp`. See the [approved layout](GUI_HANDOFF.md) and [mode and bench instructions](README.md). The reference image and the example readings in the host tests are never loaded by the firmware.

| Widget | Monitor | Hybrid | Wired |
|---|---|---|---|
| RPM and oil pressure | RaceChrono IDs 8 and 7 | E9.20 IDs 1 and 2 | E9.20 IDs 1 and 2 |
| Oil and coolant temperature | Unavailable | E9.20 IDs 3 and 4 | E9.20 IDs 3 and 4 |
| Lap, current, last, best | RaceChrono | RaceChrono | Local GNSS crossing timer |
| Center comparison | Delta to RaceChrono reference | Delta to RaceChrono reference | Completed lap versus prior best |
| Fuel and intake | Unavailable | Unavailable | Unavailable |
| Fix indicator | Lap status only | Fresh wired GNSS observations | Fresh wired GNSS observations |

Speed stays in the serial diagnostics. The footer shows the link, simulation state, advisory setting and timing status. The USB relay cannot validate an electrical RS-485 link. Monitor has no independent way to identify an upstream simulator or verify a GNSS fix. Earlier PHONE and DASH views remain available. The GUI adds no pages or touch actions.

## Renderer captures

These are native host framebuffer captures from the device drawing code. The [reference fixture](pace-screens/demo.png) supplies all fields and labels the display as demo data. The transport examples use [Monitor](pace-screens/monitor.png), [Hybrid](pace-screens/hybrid.png) and [Wired](pace-screens/wired.png). Inspect the [neutral](pace-screens/even.png), [zero pressure](pace-screens/zero.png), [sensor fault](pace-screens/fault.png), [LOW advisory](pace-screens/advisory.png), [stale](pace-screens/stale.png), [lost fix](pace-screens/no-fix.png) and [extreme](pace-screens/extremes.png) cases.

## Reading the screen

Missing readings show a dash and an empty bar. A true zero remains numeric. The display uses the phone's 2.5 s per-field expiry. A repeated phone value refreshes its timestamp even when the upstream acquisition has stopped changing. The Monitor protocol does not send the original acquisition time. Hybrid never substitutes a phone sensor if the wired signal disappears.

The wired oil number and bar share the issued pressure visibility gate. The LOW advisory uses the issued policy and debounce, disabled by default. Sensor faults, calibration errors and LOW carry distinct text and a high-contrast border. The display-only fill spans start at zero and end at 8,000 RPM, 100 psi, 350 °F for oil and coolant, 200 °F for intake and 100% for fuel. These provisional scales and strip colors have no alarm or shift logic. Numbers can exceed a full bar. The OEM instruments remain primary.

The simulator uses a separate temporary start line. On the isolated USB bench, use BENCH MARK while simulated samples are flowing. USB simulation exits on relay timeout or BENCH OFF. Do not connect the vehicle or transceiver to the bench relay.

## Verification

Run from this directory on the host.

```sh
bash check.sh /tmp/pace.txt /tmp/pace-three.txt
python3 sim/run.py --replay /tmp/pace.txt
bash sim/pace_test.sh /tmp/pace-raw
python3 sim/export.py /tmp/pace-raw /tmp/pace-screens
bash build.sh /tmp/pace-display dash_link
bash build.sh /tmp/pace-sender bench_cca
```

Host screenshots use the same renderer and RGB565 tiles as the panel. The tests compare each changed screen to a clean redraw and verify empty tracks, gauge limits, units, clocks, clipping, quality and transport separation. Only host fixtures populate unsupported cards. Inter, Space Grotesk and Barlow Condensed are bundled under their OFL notices in `fonts/`. The precompiled glyphs need no additional runtime dependencies. To regenerate with Pillow 13.0.0 run `python3 fonts/generate.py`.

Send `PACE STATUS` over native serial to read the most recently rendered values. A tilde represents a visual dash in clock and RPM text. Field `oilQ` has values 0 missing, 1 valid, 2 stale, 3 fault, 4 uncalibrated, 5 LOW. The fields `draws` and `writes` count view evaluations and submitted rectangles. `bootUs` records initial painting. `meanUs` and `peakUs` measure later format and draw wall time, not total CPU utilization. `maxGapUs` is the largest gap between steady render starts. `sync` and `dma` count vertical syncs and whole frame transfers. These counters cannot establish optical expiry, panel stability, brightness or field readiness. Continue to use the issued E9 optical protocol and hardware qualification gates.

## Native USB screenshot

Close other serial tools before reading a live capture. The display accepts `PACE SNAP` in the three Pace modes. It copies six rows per controls pass from the RGB driver framebuffer, re-reading previously copied pixels if a redraw overlaps them. The snapshot freezes when the last rows arrive. It reuses the full-screen startup buffer only when normal drawing has separate tile memory. If that allocation failed, capture reports UNAVAILABLE.

Poll `PACE PIX 480 0` until `SNAP <id> 480 READY`, then request `PACE PIX <row> <start-column>`. Coordinates begin at zero. Responses have the form `PX <id> <row> <column> <runs> <checksum>`. Each run is four hex digits of count followed by four hex digits of RGB565 color. The per-response checksum is FNV-1a over the expanded 16-bit pixel values, one xor and multiply per pixel. Advance by the decoded width until all 800 pixels on each of 480 rows have arrived. Ignore unsolicited diagnostic lines. Do not use during a timed acceptance test.

The bench folder includes `grab.py` and the raw little-endian RGB565 files. Use `bash sim/pace_compare.sh` with a captured Monitor frame and the visible values to check the exact pixels against a clean render. This observes framebuffer contents before physical RGB transfer. It cannot capture artifacts introduced by scanout, the connector, the glass or optical effects.

## LCD scanout

The display uses a local [ESP-IDF 5.5.2 RGB driver backport](dash_link/src/esp_lcd_552/README.md) to realign the two 10-line DMA buffers at vertical sync. The LCD timing, tile size and channel contracts remain unchanged. The oddEof counter in PACE STATUS counts frames with an odd number of observed buffer completion events. The expected count is 48 per frame. A change in oddEof indicates a parity correction. It does not tell whether any marks were visible. For a visual check watch the left side under the logo, lap times and oil digits, and check for a clipped logo or a yellow fragment at the bottom. Framebuffer captures alone cannot confirm panel behavior.

## Running clock cadence

Monitor redraws on the LCD frame counter with a 40 ms fallback while the controls task continues servicing touch and USB. Hybrid and Wired keep their existing 20 ms render checks. The running CURRENT time advances toward the latest confirmed reading using elapsed display time. A small rate correction absorbs variable packet spacing. It never advances beyond the confirmed value in milliseconds. Conversion to hundredths still rounds to the nearest 10 ms. Repeated readings stop at the last confirmed time. Clock changes may still pause at lap start or when updates are sparse.

The tradeoff is a display delay of up to 360 ms behind the latest RaceChrono time in Monitor and Hybrid, or 200 ms behind the last local timer value in Wired. These limits exclude transport and physical scanout delay. Loss of validity clears immediately on the next render. A lap/session change, time correction, route switch or large discontinuity resets the display clock. Completed times, lap count, delta, engine measurements and serial source values bypass this smoothing. No data acquisition timestamps or expiry limits change. PACE STATUS reports ticks (number of changes to the displayed running time) and lagMs (current delay behind the valid source, zero when unavailable).
