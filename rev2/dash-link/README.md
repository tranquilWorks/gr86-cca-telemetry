# GR86 Rev 2 standalone dash link

This display candidate gives the Waveshare ESP32-S3-Touch-LCD-4.3B-BOX, SKU 28141, three telemetry paths. The display can receive RaceChrono lap and vehicle data over BLE, receive packets directly from the CCA over BLE, or run the issued RS-485 dash. It targets logger E9.20, ESP32-S3-N8R2, profile 7, harness H2, at commit `2f4d50347df56832feaa0b52b1447b6ebb5bea5b`. The separate integration branch is `feature/e920-standalone-dash-link`.

## Operating it

On first boot the display enters **Phone** mode. Hold one finger anywhere on the glass for about two seconds and release to select **Monitor**. Another hold returns to Phone. A one-finger double-tap from Phone selects **Dash**. A double-tap from either wireless mode returns to Phone. Each selection saves the mode and restarts the display. Existing installations retain their selected mode and direct CCA peer after updating.

For **Dash** mode, disconnect RaceChrono from the CCA first if it owns the connection. The logger stops advertising while connected. The screen waits for the CCA to advertise and retries. In **Monitor** and **Phone** modes RaceChrono owns the CCA connection.

The first direct attachment requires one connectable **CAN Telemetry** advertisement with service `1FF8`. The display checks the GATT service, characteristics and notification descriptors, writes the filters, subscribes and waits for a recognized notification. It remembers the peer's address **and type** after receiving traffic. If more than one eligible CCA is in range on first use, power the intended one separately for that first attachment. An established display retries only its saved CCA. The existing logger uses an unbonded GATT connection.

| Mode | Telemetry path | What appears on screen |
| --- | --- | --- |
| Phone | CCA → RaceChrono over BLE. CCA → display over J705 RS-485 if available. | Original wired dash, including its pressure validity checks, recorder status and fresh RaceChrono Monitor lap number and delta. |
| Dash | CCA → Waveshare directly over BLE. Independent display USB power works for the bench. | Connection state, CAN/GPS counts, oil psi, GPS mph, rpm and lap availability. Temperatures are also available in the decoded snapshot and USB status. |
| Monitor | CCA → RaceChrono over BLE. RaceChrono → Waveshare over a second BLE link. | Current lap and elapsed time, previous and best times, signed delta, GPS mph, oil psi and rpm. The display can run on its own USB supply. |

## Three nodes with RaceChrono

1. Power the E9.20 CCA and the Waveshare. Select Monitor on the Waveshare with the hold gesture or the USB serial command `MONITOR`.
2. In RaceChrono settings open **Add other device → RaceChrono DIY → Bluetooth LE**. Use the existing **CAN Telemetry** device entry if it is already present. Select GPS and CAN-Bus for that device. For this setup, clear its Monitor checkbox.
3. Add **GR86 Dash** as a second RaceChrono DIY Bluetooth LE device. Select only Monitor. Start a recording session and select the track and the GR86 vehicle profile. The display changes from `WAITING FOR PHONE` to `ADDING CHANNELS` and then `MONITOR`. At 115200 baud the USB console prints decoded fields and masks. With all eight equations accepted, it prints `enabled=ff rejected=00`.
4. Check the GPS speed source in the app. Map the two CAN channels below in **Settings → Vehicle profile → CAN-Bus channels**. The Monitor requests their unpostfixed identifiers. A missing or rejected vehicle channel can be investigated independently of the lap fields. For the wired Phone arrangement, select Monitor on **CAN Telemetry** so the CCA can forward phone-generated lap data over J705.

| RaceChrono channel | E9.20 PID and equation | Check with the RaceChrono channel editor |
| --- | --- | --- |
| Engine oil pressure | `0x710` (1808), `if(C == 0 && bytesToUInt(raw,0,2) <= 1500, bytesToUInt(raw,0,2) * 0.6894757293, NaN)` | `01 A7 00 00 00 00 00 00` gives 291.65 kPa or 42.3 psi. `FF FF 20 00 00 00 00 00` is unavailable. All zero bytes represent a valid zero. |
| Engine RPM | `0x040` (64), `bytesToUIntLe(raw,2,2) & 0x3fff` | `10 0D FA 06 00 00 00 C3` gives 1786 rpm. |

Monitor IDs 1–8 are lap number, current milliseconds, delta milliseconds, previous milliseconds, best milliseconds, GPS cm/s, tenths of kPa and rpm. The display advertises service `1FF8` with `0005` (indicate and write) and `0006` (write without response). It negotiates each equation after subscription, tracks both ATT confirmation and the app result, then requests a refresh every second. It blanks fields after 2.5 seconds without a corresponding write and clears every field on phone disconnect. The app owns the lap clock. A held sensor value re-sent by the app still counts as a phone write. The wired dash carries CCA acquisition age and sensor advisory status.

For a new circuit, record a couple of laps and use **Select track → New track → Edit → Add trap → Start/Finish** on the saved session. Place the line across the track and point its arrow in the driving direction. RaceChrono recalculates the recorded laps and uses the saved track on subsequent sessions. A passenger can also set it live from **Map → Create new → Add trap → Start/Finish** using the current position and heading. The start/finish line lives on the phone in this mode. [RaceChrono custom tracks](https://racechrono.com/article/1923)

RaceChrono documents the Monitor protocol and the channel equations used by these settings. [BLE DIY](https://github.com/aollin/racechrono-ble-diy-device) · [Equation identifiers](https://racechrono.com/support/equations/identifiers) · [Vehicle profile](https://racechrono.com/article/faq/how-do-i-log-can-bus-messages) · [Equation units](https://racechrono.com/forum/d/2015-2015)

## Packet contract

| Field | E9.20 source | Direct receiver |
| --- | --- | --- |
| Oil pressure | CAN notification `0001`, little-endian PID `0x710`, eight data bytes | First two payload bytes are big-endian tenths of a psi. Any fault flag, `FFFF`, out-of-range value or malformed oil packet suppresses the number. A calibrated zero remains a real zero. |
| Speed | GPS notification `0003`, 20 bytes | Requires the E9.20 valid-fix bit. Bytes 14–15 encode km/h at fine or coarse scale. Convert to mph by dividing km/h by 1.609344. Repeated GPS epochs cannot renew an expired speed. |
| RPM and temperatures | CAN `0x040`, `0x345` | RPM uses little-endian bytes 2–3 masked to 14 bits. Oil and coolant use bytes 3 and 4 minus 40 °C. Short DLCs withdraw the affected fields. |
| Lap time | RaceChrono computes lap fields and writes them into its Monitor characteristics. The CCA forwards them on the wired link. | Direct mode displays an unavailable lap. Autonomous lap timing would need configured start/finish geometry, a direction and a validated GNSS crossing algorithm. |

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

## Build the bench image

Use Arduino CLI **1.3.1**, `esp32:esp32@3.3.6` and the project's vendored NimBLE-Arduino **2.3.6**. The display has 16 MiB flash and OPI PSRAM. The profile enables hardware USB CDC for the bench console. The build stages the original wired sketch and the matching logger frame codec into a temporary directory.

```bash
index=https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core update-index --additional-urls "$index"
arduino-cli core install esp32:esp32@3.3.6 --additional-urls "$index"
bash rev2/dash-link/build.sh /tmp/gr86-display-build
```

Set `ARDUINO_CLI` and `ARDUINO_CLI_CONFIG` to use an existing local installation. The build produces `dash-link-28141.zip` with the four normal flash segments, the tool-generated `flash_args` and a checksum list. The packager compares every segment with the full 16 MiB merged output. The branch's GitHub Actions workflow runs the checks and builds the same package on push. Its artifact also includes the native check log and generated packet trace.

For an authorized display bench flash, extract the archive, check its SHA256SUMS and run esptool 5 from that directory. Supply the port of the Waveshare display.

```bash
python -m esptool --chip esp32s3 --port COM7 write-flash @flash_args
```

Here COM7 is an example port. The four segments preserve the NVS region that holds the display mode and peer.

## Bench handoff and GUI pass

| Stage | Evidence or next acceptance |
| --- | --- |
| Build | The display cross-build, four-segment package check, host boot, BLE handoff, data replay and wired regressions run offline. E9.20 source ID begins `c95b3acbc4a154d9`. Its locally reproduced full 8 MiB image matches the repository digest `5dcd2a672b7ae7f99be80389a498cf0784393c43777e49eb97c21997447da11d`. |
| Physical boot and ownership | Use the 28141 display on its USB-C bench port and a commissioned E9.20 CCA. On the display, install the candidate using the package's normal segments. Verify Phone → double-tap → Dash, a cold boot in Dash, and Dash → Phone. Check that a connected phone retains its session until released and that RaceChrono reconnects on return. |
| Physical data | On USB CDC at 115200, send `TRACE ON`. Record serial output while the CCA supplies oil, CAN and a GNSS fix. Exercise a lost fix and a disconnected CCA. Save the raw log and replay it with `sim/run.py --replay <log>`. Compare the dash with the bench inputs, verify clearing and reconnect, and check for `TRACE GAP` in the log. |
| Three-node bench and track | Start an actual RaceChrono session with both devices. Compare speed and calibrated pressure with the app. Exercise a pressure fault, lost GPS fix, display power cycle and phone disconnect/reconnect. Cross the saved line twice in the same direction on a closed course and compare last lap and signed delta with RaceChrono. Record app version, console output and the session. |
| GUI | Bind the layout to `Snapshot` readings, freshness and source availability. Decide whether phone-free lap timing is required. If selected, test start/finish crossings on recorded track data before exposing lap times. |
| Integration | Review the branch after the bench session. Merge and update the issued display package through the project's normal qualification process. |

USB commands end with a newline. `DASH`, `PHONE` and `MONITOR` select the same persistent modes as touch. `FORGET` in Phone mode clears the saved CCA. `TRACE ON` and `TRACE OFF` control raw notifications in Dash mode. Each RX line carries the connection session, receiver monotonic milliseconds, 16-bit characteristic and original value bytes. `TRACE GAP` reports a capture drop. GPS payloads include position, so choose the destination for a field capture accordingly.
