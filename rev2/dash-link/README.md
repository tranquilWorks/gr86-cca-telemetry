# GR86 Rev 2 dash and bench sender

Use one display image for all three routes. Use the separate **GR86 Bench** image on an ESP32-S3 dev board to stand in for the E9.20 logger. No vehicle, fabricated CCA, SD card, GPS receiver or analog sensors are required. The three display routes use the [Pace GUI](PACE.md) from the [approved handoff](GUI_HANDOFF.md). The text diagnostics remain available on USB. Physical qualification remains open.

| Display selection | Speed, oil pressure and RPM | Lap number, current, last, best and delta | Bench equipment |
| --- | --- | --- | --- |
| `MONITOR` (full BLE) | S3 → RaceChrono → dash, both links BLE | RaceChrono over BLE | Both boards and phone |
| `HYBRID` | S3 → dash over RS-485 | S3 → RaceChrono over BLE, RaceChrono → dash over BLE | Both boards, phone and either USB relay or transceiver |
| `WIRED` | S3 → dash over RS-485 | Display times crossings from the S3's position and clock | Both boards and either USB relay or transceiver. No phone needed |

A short **two-finger tap** cycles Monitor → Hybrid → Wired → Monitor. A fresh display starts in the earlier `PHONE` mode for compatibility. Two fingers enter Monitor from there. Each change saves the mode and restarts only the display. Alternatively send the uppercase selection above with a newline over the display's native USB serial port at 115200. Allow the port to reappear after a restart.

## First bench run on Windows

1. Download the **GR86 dash link** Actions artifact for this branch. Extract the outer archive, then unpack each inner ZIP in its own folder. Verify the files against each `SHA256SUMS`. Keep the two `flash_args` files with their own binaries. Back up any existing firmware you want to keep before flashing.
2. Identify the two **native USB** ports, using one device at a time if necessary. The examples assume COM7 is the Waveshare ESP32-S3-Touch-LCD-4.3B-BOX (SKU 28141, 16 MiB flash, OPI PSRAM). COM8 is a spare S3 with 8 MiB flash, targeting the CCA's N8R2 class with PSRAM disabled. Check the dev board marking and available pins before use. Leave the actual CCA untouched.
3. From PowerShell install the tools once. Run each flash command inside the corresponding extracted folder. These four segments leave the normal NVS region intact. Reset each board after flashing if it stays in the bootloader.

```powershell
py -m pip install "esptool>=5,<6" pyserial

# In the extracted dash-link-28141.zip directory, display only
py -m esptool --chip esp32s3 --port COM7 write-flash "@flash_args"

# In the extracted bench-cca-s3.zip directory, spare S3 only
py -m esptool --chip esp32s3 --port COM8 write-flash "@flash_args"
```

Start with **Wired over USB**. Select `WIRED`, close both serial monitors and run this from the outer artifact folder. Use the ports as they appear after boot.

```powershell
py bridge.py --sender COM8 --display COM7 --mark-after 3 --seconds 68
```

Watch for `WIRED USB SIM`, then `TIMING`, 60.0 mph and changing oil pressure and RPM. Expect two laps near 30 seconds after the mark. If the link takes too long to acquire, tap once after `NO LINE` appears with moving GPS and allow another minute. For an open-ended run omit `--seconds 68`. The script prints frame counts and reports a one-way or missing link. Check the on-screen values as well.

Next, stop the relay and test **Monitor** with RaceChrono using the instructions below. For **Hybrid**, select that mode, reconnect RaceChrono and run the relay again without the mark.

```powershell
py bridge.py --sender COM8 --display COM7
```

Check that disconnecting the phone clears laps while sensors continue. Stopping the relay with Ctrl+C should withdraw those sensors while the phone continues to supply laps. A screen marked `USB SIM` uses an independent temporary line. The relay wraps complete E9.20 frames in `BUS <hex>` and sends a keepalive every second. On shutdown or after three seconds without a keepalive the display discards simulated data, restores the saved physical line and resumes UART. Use USB simulation on a disconnected bench. It exercises the protocol and application logic. It bypasses differential signaling and physical turnaround timing.

## Display diagnostics

Send `STATUS` over native USB to check the selected mode, RGB initialization, preference storage, touch communication, peak queued USB bytes and uptime in milliseconds. The touch count records failed polls. Panel initialization alone cannot verify the pixels.

In Wired and Hybrid, `BENCH STATUS` reports the active path (`usb=1` for simulation), decoded frames, errors, sequence gaps and interrupted laps. The last interruption cause stays visible after recovery. The largest observed fix intervals use milliseconds for arrival and microseconds for the source clock. Lap times and the completed-lap delta use milliseconds. Switching paths clears these counters. Reconnecting after a simulation timeout starts a new session with no simulated line.

## Physical RS-485 bench

The Waveshare has its own auto-direction transceiver. The spare ESP32-S3 needs a **3.3 V logic, half-duplex RS-485 transceiver** to test the actual A/B pair. With power disconnected, wire the dev kit as follows. Leave the USB relay stopped. Power each board over its own USB cable.

| Spare S3 | Transceiver | Waveshare |
| --- | --- | --- |
| GPIO17, UART TX | DI | — |
| GPIO18, UART RX | RO | — |
| GPIO21, RTS | DE and /RE tied together | — |
| 3V3 | VCC on a 3.3 V module | — |
| GND | GND | Signal ground |
| — | A, B | Corresponding RS-485 A, B on the display |

Check the transceiver's polarity labels against its datasheet. Never put A/B or a 5 V receiver output on an S3 GPIO. The display uses RX43/TX44 at 250000 8N1. See the [Waveshare pinout](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B) and [Espressif DevKitC-1 headers](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide.html). Repeat Hybrid and Wired with `485` in the header. Confirm replies within grants and check framing, bus direction and pressure expiry on the bench.

## Bench signals and fault controls

The sender generates a counterclockwise 30 s circle centred at 33.750000, −112.000000, radius about 128 m, at 60.0 mph with 10 Hz fixes. At boot it starts on the east edge moving north. The simulated UTC clock begins at 2026-01-01 12:00. Use a separate test session and check that RaceChrono accepts this clock and external position. The following engine stages repeat every 30 s.

| Seconds from boot modulo 30 | RPM | Oil psi | Oil °C | Coolant °C |
| --- | ---: | ---: | ---: | ---: |
| 0–5 | 1786 | 42.3 | 100 | 85 |
| 5–10 | 3420 | 57.0 | 102 | 86 |
| 10–15 | 5630 | 68.5 | 105 | 87 |
| 15–20 | 6500 | 74.2 | 108 | 89 |
| 20–25 | 5300 | 63.1 | 106 | 88 |
| 25–30 | 2950 | 49.8 | 103 | 86 |

With the relay closed, send newline-terminated commands to **the spare S3** at 115200. `STATUS` reports BLE connection, UART startup, polls and decode errors. `OIL FAULT` / `OIL OK` change the sensor validity, `GPS LOST` / `GPS OK` change fix status and `WIRE OFF` / `WIRE ON` pause and resume the wire publishers. In Hybrid the display never fills a missing wired value from the phone. In both wired routes, oil retains the issued receiver's pressure validity checks and GPS speed expires at 500 ms including reported sample age.

## Add a start point in Wired

With a fresh moving fix, **tap once** while `NO LINE` is shown. The display saves the centre and recent approach in NVS and starts lap 1 at the latest sample. A normal tap cannot replace an existing line. Hold two fingers for about three seconds and release to clear. The display commands `MARK` (explicit set or replacement) and `CLEAR` provide the same controls over USB. Clear a physical bench line before using a different circuit. RaceChrono tracks and the display's line are independent.

The candidate uses a 30 m line perpendicular to travel. It requires at least 4 m/s and 3 m of approach, 50 m away to rearm, forward travel within 60° of the line normal and at least 10 s between counted crossings. It interpolates the crossing between two matching position/speed epochs using E9.20 observation times recovered from the sample ages. The displayed millisecond precision does not establish on-track accuracy. E9.20 timestamps RMC arrival, so GNSS latency and jitter still need measurement.

Loss of fix, a time reversal or a gap over 400 ms cancels the partial lap. After recovery or reboot, `ARMED` means the next valid crossing starts a new lap. The following crossing completes it. Completed laps and best times are session-only. `LAST-BEST` compares the last completed lap with the previous best, available after two laps. Only the RaceChrono routes can show its live delta.

## RaceChrono setup for Monitor and Hybrid

1. Select `MONITOR` or `HYBRID` on the display. In RaceChrono open **Add other device → RaceChrono DIY → Bluetooth LE**.
2. Add **GR86 Bench** as GPS and CAN-Bus. Leave Monitor unchecked on that device. For the vehicle use **CAN Telemetry** in its place. Use a single active external GPS source.
3. Add **GR86 Dash** as a second DIY BLE device. Enable only Monitor for it. Start recording with the GR86 profile and a track. With all channels accepted the display console shows `enabled=ff rejected=00` in Monitor and `enabled=1f rejected=00` in Hybrid. Hybrid requests only the five lap channels.
4. Map the following unpostfixed channels under **Settings → Vehicle profile → CAN-Bus channels** for full BLE. For simulated laps, record at least two circuits, create a custom track on that trace with a northbound start/finish at its east edge and use that track in the next session. Check that the minimum lap setting permits 30 s laps. The device negotiates numeric fields and draws its own text view.

| RaceChrono channel | E9.20 PID and equation | Check with the RaceChrono channel editor |
| --- | --- | --- |
| Engine oil pressure | `0x710` (1808), `if(C == 0 && bytesToUInt(raw,0,2) <= 1500, bytesToUInt(raw,0,2) * 0.6894757293, NaN)` | `01 A7 00 00 00 00 00 00` gives 291.65 kPa or 42.3 psi. `FF FF 20 00 00 00 00 00` is unavailable. All zero bytes represent a valid zero. |
| Engine RPM | `0x040` (64), `bytesToUIntLe(raw,2,2) & 0x3fff` | `10 0D FA 06 00 00 00 C3` gives 1786 rpm. |

Monitor IDs 1–8 are lap number, current milliseconds, delta milliseconds, previous milliseconds, best milliseconds, GPS cm/s, tenths of kPa and rpm. The display advertises service `1FF8` with `0005` (indicate and write) and `0006` (write without response). It negotiates each equation after subscription, tracks both ATT confirmation and the app result, then requests a refresh every second. It blanks fields after 2.5 seconds without a corresponding write and clears every field on phone disconnect. The app owns the lap clock. A held sensor value re-sent by the app still counts as a phone write. The wired dash carries CCA acquisition age and sensor advisory status.

For a new circuit, record a couple of laps and use **Select track → New track → Edit → Add trap → Start/Finish** on the saved session. Place the line across the track and point its arrow in the driving direction. RaceChrono recalculates the recorded laps and uses the saved track on subsequent sessions. A passenger can also set it live from **Map → Create new → Add trap → Start/Finish** using the current position and heading. The start/finish line lives on the phone in this mode. [RaceChrono custom tracks](https://racechrono.com/article/1923)

RaceChrono documents the Monitor protocol and the channel equations used by these settings. [BLE DIY](https://github.com/aollin/racechrono-ble-diy-device) · [Equation identifiers](https://racechrono.com/support/equations/identifiers) · [Vehicle profile](https://racechrono.com/article/faq/how-do-i-log-can-bus-messages) · [Equation units](https://racechrono.com/forum/d/2015-2015)

### Observing an actual phone session

Keep the USB relay closed. Send `RC STATUS` at 115200 on each native USB port during recording. This read-only query neither negotiates a connection nor injects telemetry. Compare the changing values across several engine stages, allowing time for a phone refresh.

- The bench replies with `RCB`, its uptime, BLE link and session, GPS and CAN subscriptions, filter state, whether each requested PID is allowed, cumulative notification successes and failures, and the current synthetic RPM and pressure in tenths of psi. A PID may be permitted by the default profile even before subscription. Successful local notifications alone do not prove delivery.
- In Monitor or Hybrid the display replies with `RCD`. The session number changes on state resets. Phase 1 is waiting for a phone, 2 is waiting for Monitor subscription, 3 is negotiation and 4 is active. The write count covers structurally valid Monitor value writes in this session. The three error numbers identify the last rejected equation ID, exception type and position. All are zero before an equation exception.
- Enabled, rejected and fresh are hexadecimal bit masks. Bit zero is Monitor ID 1. The eight comma-separated values use the ID order and units above. Ignore fields without their fresh bit, including zero placeholders. Only the display clock and time of receipt determine freshness. A phone can resend a cached reading.

## Earlier compatibility modes and direct BLE packets

The `PHONE` command runs the issued J705 wired consumer. In that setup enable Monitor on **CAN Telemetry** to forward laps via the CCA. `DASH` selects the earlier phone-free, sensor-only BLE client. Double-tap with one finger from Phone for Dash, or from Dash or Monitor to return to Phone. A one-finger hold of about two seconds selects Monitor or returns from Monitor to Phone.

For Dash, release RaceChrono's CCA connection first. The client waits for a single **CAN Telemetry** advertisement with service `1FF8`. It validates characteristics and subscriptions, then remembers the address and type after receiving recognized traffic. `FORGET` in Phone clears the direct peer. **GR86 Bench** uses a different name so a display cannot accidentally learn it as the vehicle. This older direct client is outside the three-route sender test.


| Field | E9.20 source | Direct receiver |
| --- | --- | --- |
| Oil pressure | CAN notification `0001`, little-endian PID `0x710`, eight data bytes | First two payload bytes are big-endian tenths of a psi. Any fault flag, `FFFF`, out-of-range value or malformed oil packet suppresses the number. A calibrated zero remains a real zero. |
| Speed | GPS notification `0003`, 20 bytes | Requires the E9.20 valid-fix bit. Bytes 14–15 encode km/h at fine or coarse scale. Convert to mph by dividing km/h by 1.609344. Repeated GPS epochs cannot renew an expired speed. |
| RPM and temperatures | CAN `0x040`, `0x345` | RPM uses little-endian bytes 2–3 masked to 14 bits. Oil and coolant use bytes 3 and 4 minus 40 °C. Short DLCs withdraw the affected fields. |
| Lap time | RaceChrono computes lap fields and writes them into its Monitor characteristics. The CCA forwards them on the wired link. | Direct mode displays an unavailable lap. Select Wired for local timing. |

Filter writes to `0002` deny all, then request oil every 20 ms, RPM every 40 ms and temperatures every 100 ms. The client subscribes to CAN and GPS with acknowledged CCCD writes. A quiet connection is recycled after 3.5 seconds. Each disconnection clears all readings. Numeric display windows from receipt are 100 ms for oil/RPM and 500 ms for GNSS/temperatures. The BLE CAN envelope has no acquisition timestamp and the CCA can retain pending CAN frames for 500 ms. Treat BLE pressure as a diagnostic reading. The issued wired path carries acquisition age and retains its own pressure expiry and advisory logic.

For the field definitions, see the [CCA publisher](../qualification/E920/firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino), [wired protocol](../qualification/E920/firmware-source/firmware/rev1/protocol/INTEGRATION.md), [issued display](../qualification/E9/display/dash) and [Waveshare board pinout](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B).

## Reproduce the link

From the repository root, run the following on Linux or WSL with Python 3 and a C++17 compiler.

```bash
bash rev2/dash-link/check.sh /tmp/cca-notifications.txt /tmp/three-node.txt
python3 rev2/dash-link/sim/run.py --replay /tmp/cca-notifications.txt
```

The simulator compiles the pinned CCA filter parser, CAN cache and scheduler, notification budget, CAN serializer, oil publication block and GPS publisher. It feeds a published Gen2 RPM frame and controlled pressure, temperature and NMEA inputs. Emitted GATT bytes enter the same notification callback and decoder as the display image. The radio transport, sensor inputs, clock, touch events and NVS storage are host substitutes. The boot test runs the candidate's real Arduino `setup()`, `loop()`, controls task and USB trace formatter across fresh processes sharing only the simulated NVS. A separate test runs the issued wired consumer against the E9.20 endpoint.

| Packet at the ATT value boundary | Decoded result in this run |
| --- | --- |
| `0001 1007000001a7000000000000` | Virtual CAN `0710`, 42.3 psi, flags clear |
| `0001 10070000ffff200000000000` | Calibration required, pressure unavailable |
| `0001 40000000100dfa06000000c3` | Published moving Gen2 `0040` frame, 1,786 rpm |
| `0003 20000048141dd760bd3e28001d5625b800640cff` | Valid fix, 96.56 km/h, 60.00 mph |

The 60-second steady interval produces 3,000 oil, 1,500 RPM, 600 temperature and 600 GPS notifications. Startup, fault and fix-loss cases bring the raw trace to 5,708 frames. These are firmware-generated packets with simulated inputs. The first-article capture is outstanding.

The three-node test runs the same CCA publishers and the display's actual Monitor server, negotiation, decoder and text formatter. A phone fixture connects to both, applies the specified vehicle mapping to the logger packets, and returns scripted RaceChrono lap values in 5-byte records. The test checks 42.3 psi, 60.0 mph, 1786 rpm, lap 4 at 0:12.345, previous 1:27.432, best 1:26.210 and delta −0.287 s. It exercises optional equation rejection, both orders of ATT and app acknowledgement, dropped confirmations, independent link loss, stale channels and a display power cycle. `three-node.txt` records characteristic, direction, time and payload on both simulated links. The commercial phone app, physical radios and an actual timed crossing are bench and field checks.

## Simulate the two images and build locally

The same `check.sh` run also compiles the bench sketch against the display receiver and timer. It runs both endpoints on a simulated clock, including the original poll windows, and exercises the PC relay separately. The BLE phone fixture supplies scripted lap fields. The wired timer derives its laps from the simulated GPS trace. The expected results include two 30.000 s laps, restored start line after a power cycle, rejection of reverse or offset crossings, loss of GPS, independent phone and sensor outages, invalid pressure and USB return to physical UART.

The targets use E9.20 profile 7, harness H2, at engineering baseline `2f4d50347df56832feaa0b52b1447b6ebb5bea5b` on the separate `feature/e920-standalone-dash-link` branch. [stage.py](stage.py) checks the logger sketch and port source digests before extracting the CAN filters, scheduler, oil block, GPS publisher, BLE callbacks and RS-485 service. It stages the matching vehicle decoder, protocol endpoint and codecs. Synthetic observations replace physical inputs. The bench image omits vehicle and storage drivers, production bond cleanup and radio power qualification. The issued sources remain unchanged.

Use Arduino CLI **1.3.1**, `esp32:esp32@3.3.6` and the project's vendored NimBLE-Arduino **2.3.6**. Set `ARDUINO_CLI` and `ARDUINO_CLI_CONFIG` for an existing installation.

```bash
index=https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core update-index --additional-urls "$index"
arduino-cli core install esp32:esp32@3.3.6 --additional-urls "$index"
bash rev2/dash-link/build.sh /tmp/gr86-display-build dash_link
bash rev2/dash-link/build.sh /tmp/gr86-sender-build bench_cca
```

The packager checks the chip ID and all four flash segments against each target's full merged image. GitHub Actions uploads both ZIPs with the relay, this guide, the check log and two packet traces.

## Remaining verification

1. Verify actual boot, touch, USB enumeration, BLE discovery and RaceChrono channel negotiation on the purchased hardware. Save app version, console output and a test session. Run all three routes and the fault checks above.
2. Repeat on the actual E9.20 CCA. Confirm physical bus timing, calibrated pressure handling and loss/recovery. For raw direct BLE capture use `TRACE ON` and `TRACE OFF` in Dash. Save USB output, check for `TRACE GAP` and replay using the command above. Treat GNSS captures as location data.
3. Compare crossing times against recorded track data and an independent timing reference on a closed course. Evaluate the line width and approach thresholds before relying on them. Bind the later dashboard layout to the validated fields, their source and freshness. Keep the branch separate pending review.
