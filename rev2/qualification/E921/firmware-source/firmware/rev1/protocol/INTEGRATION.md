> **E9 profile 7** introduces GB1 boot metadata, grouped oil records, USB file reads, recording status and automatic display startup. See the E9 SOFTWARE.md for overrides to these historical protocol notes.

# Integration status and display architecture

The Python wire reference and the embedded RaceChrono Monitor client use separate formats. The Rev1 sketch exposes 0x0005 and 0x0006 alongside the inherited GPS/CAN characteristics on 0x1FF8. Physical phone, logger and screen testing remains open.

## Implemented device endpoints

The Arduino sketch uses the reference wire layout on native USB CDC and UART2 RS485. Each endpoint has its own sequence, subscription, bounded receive parser and output state. USB uses DTR and VBUS-valid to reset client state. The half-duplex display starts with oil pressure, GNSS speed, excitation and uptime at 20 Hz and sends a 12 ms poll window for one client frame up to 283 bytes every 100 ms. Both endpoints periodically send HELLO and MONITOR_LAP. Parse the per-boot catalog before using sample IDs. File access, persistent client settings and event-mark commands return UNSUPPORTED in this build.

Implemented commands are GET_STATUS, GET_CATALOG and SUBSCRIBE, including unsubscribe. A source with unresolved calibration/fault reports its actual validity. The build advertises 28 of the 32 assigned channel IDs. The Gen2 ASC profile supplies RPM, steering angle, coolant and oil temperatures, and raw brake counts. Local acquisition supplies oil pressure, GNSS speed/position/altitude/HDOP/satellites/fix quality, oil and excitation voltages, three auxiliary voltages, six IMU axes and uptime. The GJP Gen2 passive CAN2 profile advertises ethanol, fuel temperature and fault status at IDs 10, 28 and 29. Their values start unavailable until that profile receives the documented device frame. IDs 5, 6, 8 and 11 are absent from this build. Vehicle-feed voltage and other vendors’ flex profiles need verified inputs. [Compiled live catalog](../cca_telemetry/src/protocol/live.cpp) Auxiliary voltage uses the Rev1 nominal gain with the estimated flag. IMU ages use a conservative FIFO-arrival bound with estimated quality. When the preceding complete drain cannot bound arrival the value is unavailable. Card-space status comes from the filesystem worker and can lag by 30 seconds. Mount transitions can return BUSY. HELLO advertises the implemented CAN2 raw recorder. Its bus powers up in standby. STATUS bit 16 latches when the logger trips an enabled display on the shared protection/rail signal or loses a commanded enable/readback. A successful local re-enable clears it. The shared signal alone cannot identify which branch caused the trip.

The [POSIX USB client](../tools/read_live.py) implements discovery, catalog, status and streaming. For another host, open the enumerated CDC port with DTR, decode HELLO, request catalog pages of at most ten, then send one SUBSCRIBE with distinct advertised IDs. Read the sensor record validity and acquisition age on each batch. A screen must await its RS485 poll, send at most one command in the granted window and finish within the guard times. The electrical DE timing, USB startup/recable, VBUS removal, phone behavior and concurrent throughput are pending bench tests. [Wire contract](README.md)

## Logger and client data paths

The main S3 logger remains the acquisition device. Its CAN/GPS/ADC/IMU cache feeds two independent publishers: RaceChrono's documented BLE input format, and the project's Rev1 frames for wired clients. SD logging runs independently of both publishers. Having a channel in the Rev1 catalog does not automatically map it into RaceChrono.

| Link | Direction and purpose |
|---|---|
| Logger → iPhone RaceChrono | GPS and CAN/synthetic sensor values, using RaceChrono's BLE protocol |
| iPhone RaceChrono → logger | Calculated lap fields through RaceChrono Monitor |
| Logger → remote S3/P4 screen | Local sensor samples plus forwarded MONITOR_LAP over dedicated RS-485 |
| Logger ↔ independently powered P4/SBC/PC | The same Rev1 frame schema over native USB CDC ACM |

The logger receives Monitor values over its existing phone connection. The screen receives numerical lap and delta results in MONITOR_LAP frames over RS485. Phone and screen interoperability still need a physical session.

The screen renders its own gauges from numerical values. This is not mirroring RaceChrono's user interface. Without a connected/running phone session, local pressure/RPM/temperature display and SD logging can continue; RaceChrono-derived lap/delta fields become unavailable according to their state and age.

## What RaceChrono officially exposes

The current [official DIY BLE specification](https://github.com/aollin/racechrono-ble-diy-device/blob/master/README.md) defines one service, `0x1FF8`, with GPS, CAN and Monitor features for iOS and Android. Its directionality is:

| Characteristic | Operation in the logger peripheral |
|---|---|
| `0x0001` CAN | Exposes READ/NOTIFY data for the app |
| `0x0002` CAN filter | Receives the app's filter writes |
| `0x0003`, `0x0004` GPS | Exposes position/time data for the app |
| `0x0005` Monitor configuration | Indicates requested equations after subscription; receives configuration-result writes |
| `0x0006` Monitor values | Receives the app's WRITE_WITHOUT_RESPONSE values |

Monitor writes carry ID/integer pairs; normal delivery follows changes. The specification also provides forced updates, useful for confirming liveness when lap number or best time remains unchanged. The peripheral implements both characteristics in the same logger service. Qualify simultaneous Monitor, GPS and CAN operation on the target phone and board. The published capability is the API; that qualification remains project work.

RaceChrono's maintainer identifies Monitor as the companion-display output interface in [this forum answer](https://racechrono.com/forum/d/2290-2290). The maintainer confirms `device(lap)` use and `delta_lap_time` in [this discussion](https://racechrono.com/forum/d/2188-2188). Delta refers to the configured comparison lap, so do not relabel it as delta to the previous lap without checking that selection.

The firmware requests lap number and current, delta, previous and best times. For example, `channel(device(lap), lap_time) * 1000.0` and `channel(device(lap), delta_lap_time) * 1000.0` produce the millisecond scaling chosen for MONITOR_LAP. Syntax and identifiers come from RaceChrono's [equation reference](https://racechrono.com/support/equations) and [identifier list](https://racechrono.com/support/equations/identifiers).

Decode the BLE values using RaceChrono's documented byte order, then explicitly serialize the Rev1 little-endian payload. Preserve validity, connection state and refresh age. Track completion of the requested refresh set; receiving one field is not proof that all requested fields refreshed. Re-register the Monitor configuration after reconnect. A configured BLE connection alone does not establish an active recording session.

## Reusing the logger with different clients

**Small remote S3 display:** add the display's regulator, RS-485 transceiver, embedded parser and renderer. It receives data through the six-position DISPLAY connector, using protected vehicle power/GND/A/B with two positions unconnected. It transmits only within a logger-issued reply window. The screen need not contain its own GPS receiver, oil ADC or connection to OEM CAN.

**P4 display/processor:** use the same RS-485 contract, or make the P4 a USB host for the logger's CDC device. The USB option needs a board/port exposing real host functionality and suitable VBUS circuitry. Espressif documents P4 host support and a CDC-ACM host example in its [USB host guide](https://docs.espressif.com/projects/esp-usb/en/latest/esp32p4/usb_host.html). Native USB is an interface option, not a completed integration here.

**SBC/PC:** consume the CDC stream with the Python codec after opening/configuring the operating system's serial device. Add the application's session/catalog management, display/storage behavior and reconnect handling. The protocol is independent of the SBC model.

The assigned live catalog now includes IMU acceleration/angular rates, auxiliary and sensor-excitation voltages, flex temperature/faults and GNSS fix quality alongside the original channels. Clients can subscribe to up to 64 IDs; the logger must split a larger subscription into bounded batches of at most 21 records. Unit/validity handling matters: an uncalibrated OEM brake count belongs in `brake_raw`, never as valid pressure in pascals. The added catalog is an interface contract, not completed acquisition firmware.

Live v1 frames carry selected channel measurements. The SD worker separately writes GR1 records for raw CAN, NMEA-derived UTC/quality and PPS edge timing. The host reader can recover files from a removed card and report cadence and gaps. A live raw-CAN feed, a PPS-to-UTC clock map and stopped-mode file access over USB/RS485 remain open. [GR1 files and reader](../RECORDING.md)

The self-powered S3 senses attachment VBUS and keeps its operating power separate. The host or P4 supplies USB VBUS. Each wired endpoint has bounded I/O. [Espressif self-powered USB guidance](https://docs.espressif.com/projects/esp-usb/en/latest/esp32s3/usb_device.html)

## Physical qualification and remaining implementation

| Area | Next evidence or work |
|---|---|
| Logger acquisition | Capture the actual Gen2 ASC frames and confirm decoded scales and ages. Measure ADC cadence, sensor-rail fault response, oil calibration, IMU orientation and PPS/UTC timing. Establish the kit-specific flex output. |
| RaceChrono | Run GPS, CAN filters and Monitor concurrently on the phone. Capture reconnect, stopped session, a lap/delta and the display's stale transition. |
| Logger transports | Check USB VBUS detach, slow hosts, RS485 DE turn-around and continuous SD acquisition with the physical cable and powered display. |
| Commands and file access | Status, catalog and volatile subscriptions run on the logger. Markers, persistent display settings and a stopped-mode file server require implementation. |
| Remote display and host | The POSIX client supports discovery and streaming. A fixed display still needs the screen application, local regulation and physical fit. |

## Embedded Monitor checkpoint

The logger starts configuration on INDICATE subscription, clears the prior Monitor set, sends 17-byte equation fragments, waits for ATT confirmation and the final app result, retries sequence errors and records rejected fields. A nonresponding outstanding indication stops this feature until re-subscription. Each one-second forced refresh tracks the configured set, including responses split across several writes. The 2.5-second freshness bound and disconnect clear outgoing validity. Signed delta is relative to the app's selected comparison lap. The firmware leaves the session-active flag clear until an independent app-session signal is available. UART0 `SHOW STATS` reports registration, freshness and failed equations. [DIY BLE API](https://github.com/aollin/racechrono-ble-diy-device) · [Equation identifiers](https://racechrono.com/support/equations/identifiers)

The native state-machine test covers fragmented registration, confirmations in either order, per-equation exceptions, missing confirmations, retries, invalid values, negative delta, stale fields and reconnect. Confirm actual equation support, invalid encoding, refresh delay and notifications on the phone.
