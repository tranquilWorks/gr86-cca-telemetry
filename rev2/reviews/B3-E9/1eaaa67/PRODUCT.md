# GR86 Rev 2 functional contract

**Purpose.** Record a track session on the car even if the phone or remote display disconnects. Give the driver fresh vehicle, oil and navigation data through RaceChrono and an optional powered dash. After a trip, retain the raw evidence needed to reconstruct what happened, including gaps. The logger observes the car. It must never command the vehicle.

The reference is profile 7, H2, issue 257 at `1eaaa67cd644b84a7d65050fec17459eff42790c`. It retains issue 256 fitted hardware and images. Use `rev2/qualification/E920/cad/GR86_Rev1.kicad_pro` despite the legacy filename. The logger source is `rev2/qualification/E920/firmware-source/firmware/rev1/`. Proposed alternatives, repository-root Rev 1 firmware and bench images have separate identities.

## What a successful trip looks like

- At ignition the logger starts without a host. With traffic present, acquire CAN1 within 2 s. With a valid calibrated sensor, report oil pressure within 3 s of F1 power. From each applicable cold or restored F1 crossing, prove BLE service and the first durable telemetry sync separately within 5 s, including retries and uncertainty. A synced file header earns no telemetry credit.
- During a session, record before applying phone filters. Keep source time, sequence, quality and calibration with each relevant stream. Expire bad or missing values. Keep normal acquisition independent of phone subscriptions, display replies and USB attachment.
- A crank dropout is acceptable. Allow at most one reset per dip and none for a PG-only pulse with valid RUN and logic. Recover automatically on healthy media, preserve older files and calibration, and expose the gap. Leave unbounded outage duration unknown. Never fill a gap with a frozen last value.
- After a session, recover the valid prefix of each GR1 family. Verify boot identity, segment order, integrity, complete groups and missing sequences against an independent reference. Keep raw files and failed trials.

## Vehicle and accessory boundaries

Use molded contact numbers and a verified mating-face drawing. Confirm the actual ASC adapter, vehicle model year, transmission and frame map before claiming compatibility. The reference use case is the 2025 US GR86 Hakone passenger ASC.

| Connector | Electrical contract |
|---|---|
| F1 | Main connector. Pins 1 and 2 are both returns, 3 is upstream-fused vehicle power, 4 ignition sense only, 5 CAN1 L, 6 CAN1 H. Leave 7–12 open. |
| J701–J704 | Pin 1 shared excitation, 2 return, 3 signal, 4 open. J701 oil, then AUX1–3 in order. A short can remove all four supplies. |
| J705 | Pin 1 protected vehicle feed, 2 return, 3 RS-485 A, 4 B. Leave 5–6 open. Verify BOX polarity and hot cable loop ≤0.20 Ω. |
| J706 | Pin 2 return, 3 externally driven flex-fuel pulse, 5 CAN2 H, 6 CAN2 L. Leave 1, 4, 7 and 8 open. No sensor power or CAN1 bridge. |
| J201–J203 | J201 pins 1–6 carry sense-only VTREF, EN, ground, logger RX, logger TX and GPIO0. Preserve independent 3.3 V UART0 recovery and temporary reset and boot straps. |
| J401, J801, J1201 | Fitted GNSS antenna socket left open for baseline qualification, removable microSD with detect and self-powered USB-C device with VBUS sensing. Qualify any external antenna separately. |

The inherited prototype envelope is 12–16 V at F1 and 0–60 °C local ambient. The low-input tests challenge recovery. Parked-car heat, actual source impedance, harness protection, vibration, enclosure cooling and installation remain unqualified. Apply the stricter applicable limits with uncertainty under coincident loads.

## Printed schematic sheets and acceptance

Follow printed numbers in `rev2/qualification/E920/checks/E920-HOLD.pdf`. Sheets 22 and 23 nest under 13 and 19. These checks summarize the full requirements in `rev2/qualification/E920/bench/first-article/record.csv` and `rev2/qualification/E920/bench/first-article/CAPTURES.md`.

| Sheet and function | What must hold |
|---|---|
| 01 Architecture | Keep H2, source, netlist, BOM, placement, firmware and test identities consistent. Reconcile every changed interface. |
| 02 Vehicle interconnect | Check all 42 contacts across seven Micro-Fit headers, both returns, polarity, spares, keying, strain relief and fault containment. |
| 03 Input protection | Verify F101, D101, Q101 and U101 through ignition, reversal, surge and cutoff. F1 aggregate ≤1.80 A. F101 ≤0.800 A peak and ≤0.600 A hot RMS. |
| 04 Main 5 V | U121 supplies P/A/S/T at 4.9005–5.0995 V in regulation. Check EN through collapse. Preserve 930 mA at R128 including 10 mA once, and 1.25 A winding peak. |
| 05 Main 3.3 V | Verify U152 reverse behavior, U154 RUN and U151 stability at installed capacitance. Check local and distributed rails, load steps and restart. Both logic rails ≤0.30 V by 4.2 ms without rebound. |
| 06 ESP32-S3 | Preserve U201 N8R2 pin bindings, RF clearance and U1402 qualification. Check simultaneous BLE, sensing, SD and wired service, memory and watchdog behavior. |
| 07 Programming | Keep J201 accessible, UART0 at 115200 and pins high impedance on VTREF loss. Verify blank identity and full readback before first boot under I05. |
| 08 CAN1 | Classical 500 kbit/s listen-only. R301 fitted, SJ301 open, R306 absent. Independently verify zero TX, ACK or active errors through boot, reset, faults and service. |
| 09 GNSS | Preserve PA1616D UART, 10 Hz target, PPS and C407 backup. Test cold fix ≤60 s and hot fix ≤5 s under applicable reception conditions. After 300 s charge verify 2.05–4.25 V over 1,800.025 s isolated. Establish PPS-to-UTC alignment independently. |
| 10 Oil pressure | Preserve calibrated Honeywell 0–150 psi sealed-gauge response, 10–90% of excitation. Check the 15 ft loom, remote 4.75–5.25 V, drop ≤95 mV and electronics ratio error ≤0.006. Valid zero and invalid must remain distinct. |
| 11 Power and system | Verify D601 power and D605 system indication against actual rails and processor state. |
| 12 Test points | Match net, face, coordinates and physical probe access. Keep shunts intact and private returns isolated. |
| 13 Storage | J801 one-bit SDMMC, 320 kHz initialization, 20 MHz normal and 10 MHz retry. Verify actual media, old files, discharge ≤0.30 V by 140 ms without rebound, separate 150 ms off, contact qualification and 110 ms powered delay. |
| 14 Analog acquisition | U905 scans oil, AUX1–3, reference and supply. Check mux settling, conversion integrity, age and loaded cadence. Keep uncalibrated auxiliaries in counts. |
| 15 CAN2 | U1001/U1002 start in standby. Verify independent opt-in listen-only raw CAN FD or GJP Gen2 decoding, SPI margin and loss flags. Preserve U1001 GPIO1 display control. |
| 16 Display interface | U1101 protects J705. U1102 carries half-duplex 250 kbaud 8N1. Verify automatic startup, ≥200 µs guards, far-end levels, loading, overload and recovery. |
| 17 Host and flex | Test USB CDC live data and closed-file reads, both orientations, 81–99 Ω and no backfeed. Independently verify pulse edges, widths and missed-edge accounting. |
| 18 Motion | Preserve U1301 accelerometer and gyro FIFO, interrupt, timing and discontinuity flags. Verify six orientations, installed axes and lever arm. |
| 19 Sensor supply | Verify U1401 startup, prebias, loop stability and shared U501 output under simultaneous demand. Board excitation 4.90–5.10 V with ≤75 mA shared externally. |
| 20 Status I/O | Test U601 GPS, fix, CAN, BLE and oil indicators and independent display feedback. Check actual J705 voltage through stalled SPI and retained outputs. |
| 21 Display cutoff | RAW feed splits before F101. Verify F1101, D1111, Q1103 and U1103 separately and together with main load. Preserve 0.900 A peak and 0.750 A hot RMS ceilings. |
| 22 SD interlock | Verify U802–U809 input and socket warning, retained trip, signal isolation and last clock against physical card validity. Include pending transfers, card busy time and backfeed. Isolation cannot guarantee a completed write. |
| 23 Sensor recovery | Check U1404 RUN buffering, U1402 12–28 ms qualification, U202 180–420 ms reset delay and Q1402 discharge. Verify a card-only trip leaves the CPU and sensors running. |

## Software and display behavior

Preserve the RaceChrono DIY BLE GPS and CAN publishers, diagnostic and storage channels, wired telemetry and USB recovery. Exercise power loss at mount, write, sync and rollover. Count post-admission losses through same-boot remount and reconnect. Clear the loss latch on a new boot. A power-good pulse cannot renew a seated terminal fault. Distinguish confirmed media EIO from a missing file and a power interruption, including during USB reads.

For the issued Waveshare 28141 BOX, verify 20 distinct visible changes per second on both changing oil and RPM streams over the same 60 s or longer. Expire numeric pressure and LOW within 250 ms of acquisition. Age storage health locally through dropped transitions. Healthy requires sync age ≤2,500 ms, progress age ≤1,200 ms and known free space younger than 65 s. Expire missing status at 2 s.

Preserve compatibility with the separate display work in `rev2/dash-link/README.md` on `feature/e920-standalone-dash-link` at `ea14c508dd44d042ea2622d2eb12616e29f0beec`. Its bench sender derives from earlier `2f4d503`. Reconcile sources, channels, ages, timing and image identities against the actual candidate before integration.

| Requested mode | Speed, oil and RPM | Lap source and failure behavior |
|---|---|---|
| MONITOR | Logger → RaceChrono → BOX over BLE | RaceChrono Monitor. Expire disconnected or rejected fields. |
| HYBRID | Logger → BOX over RS-485 | RaceChrono Monitor over BLE. Phone loss clears laps while wired data continues. Never substitute phone data for a lost wire. |
| WIRED | Logger → BOX over RS-485 | BOX times directional crossings from position and observation time without a phone. Invalidate partial laps on bad timing or lost fix. Verify accuracy against independent timing. |

The spare S3 sender and USB relay exercise simulated inputs. Physical link timing, RaceChrono negotiation, displayed freshness and on-track timing remain open. Keep the issued logger and BOX, characterization image and bench firmware distinct.

## Release boundary

Both lots of 25 remain on HOLD. Preserve factory assembly except owner-fitted U401. The current 450 factory placements include C407 secondary assembly. Reconcile counts after any design change. Resolve electrical failures, fabrication limits, sourcing, landed cost and independent review before any first-article decision. All 16 physical dispositions remain blocked pending evidence. No purchase, fabrication, programming, powered testing or vehicle activity is authorized here.

Use `rev2/qualification/E912/REVISION.md` for inherited service and harness limits, `rev2/qualification/E920/design/SEQUENCING.md` for fitted sequencing, `rev2/qualification/E9/SOFTWARE.md` for shared interfaces and `rev2/reviews/B3-E9/7459032/RESULTS.md` for unresolved evidence. Record conflicts and unknowns explicitly. Simulation establishes no physical qualification.
