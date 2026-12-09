# Integrated Rev1 firmware

ASC-R2C uses PCB profile 5 and H2 harness contract 2. Fit this image to boards marked ASC-R2C. Profile 4 remains in the issued ASC-R2B package. The GR1 reader accepts earlier recorded identities. GPS, FIX, CAN, BLE and OIL indicators are active-low outputs on U601 (address 0x38). GPS means a recently parsed navigation sentence, including a no-fix report. OIL means a fresh qualified pressure measurement. U501 alone drives the sensor-fault GPIO. The separate display monitor permits a restart after 500 ms of continuously good source following an observed upstream cutoff. An eFuse startup timeout, overload, or lost feedback requires a new operator request. Display defaults off after reset.


Build `cca_telemetry/` for the integrated **ESP32-S3-WROOM-1-N8R2** and the H2 ASC harness. The controlled ancestor is `docs/engineering/rvb22/candidate/firmware/cca_telemetry/`, Git tree `935ff5f6cefa2957b512649b36f35c7e1ae7d63c`. The historical root sketch uses normal-mode TWAI. Rev B firmware drives six LED pins and measures signal and excitation on ESP ADC pins that serve other functions on Rev1. Use a board-specific image. [Rev B source and commissioning history](../../docs/engineering/rvb22/candidate/firmware/)

## Build

From the repository root, using Arduino CLI 1.3.1 on PATH, install the pinned board package and build. The vendored NimBLE-Arduino 2.3.6 library is selected explicitly. The S3 FQBN in the script pins 160 MHz, 8 MiB QIO flash, quad PSRAM and UART0 diagnostics. Binary output defaults to `/tmp/gr86-rev1-build`. `FIRMWARE_BUILD_DIR` selects a different build directory. The build runs from the source root in a private, fixed-length compiler directory under `/tmp`, then copies the complete result to the requested output directory. This keeps Arduino CLI 1.3.1 on the same link path for short and long destination names. It also avoids generating artifacts in the sketch. Compiler paths and build time are normalized. Two clean builds from separate source and output directories on A100 produced identical ELF, app, bootloader, partition and merged images. Compile date is a reproducible build input. Use the stamped source ID and binary digest for device identification. [Arduino CLI 1.3.1 releases and checksums](https://github.com/arduino/arduino-cli/releases/tag/v1.3.1)

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32@3.3.6 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
firmware/rev1/build.sh
```

The local isolated installation has its own configuration. From this checkout run

```sh
ARDUINO_CLI="$HOME/.cache/gr86-arduino/bin/arduino-cli" \
ARDUINO_CLI_CONFIG="$HOME/.cache/gr86-arduino/arduino-cli.yaml" \
firmware/rev1/build.sh
```

Run `firmware/rev1/check.sh` for the complete host suite, including source identity, pin bindings, Python/C wire vectors, actual device parser/client interoperability, stored-record recovery and acquisition state machines. Linux needs Python 3, a C/C++ compiler and GNU-compatible linker. For the individual ADC conversion, calibration and recovery checks, run

```sh
g++ -std=c++17 -Wall -Wextra -Werror -fsanitize=address,undefined \
  firmware/rev1/tests/test_analog.cpp -o /tmp/gr86-rev1-test-analog
/tmp/gr86-rev1-test-analog
```

The card records GGA quality, satellites, HDOP and altitude alongside the RMC/PPS records. The BLE GPS packet uses GGA fields from the same RMC solution time. The phone packet can wait up to 75 ms for either UART sentence order. An RMC-only solution still supplies position and velocity. Missing satellites use 0x3F, including when the receiver reports a count outside the BLE field range. Repeated or backward GGA times cannot renew the live quality age. Check receipt ordering and the 75 ms budget on the stocked PA1616D at its actual configured rate. [RaceChrono DIY GPS characteristic](https://github.com/aollin/racechrono-ble-diy-device#gps-main-characteristic-uuid-0x0003)

The BLE and wired position/speed paths use the last advancing RMC receipt on the 64-bit monotonic clock. A duplicate void RMC withdraws the wired readings immediately. An explicit no-fix GGA matching the same UTC within 500 ms also withdraws position and speed from the live BLE and wired outputs in either sentence order. The recorder preserves the separate RMC and GGA observations for diagnosis. A duplicate active RMC cannot restore them. An advancing fix can. The live age limit is 500 ms. The UART diagnostics report pulse cadence and recent RMC time separately. The GR1 pulse timestamp comes from the interrupt. An absolute PPS-to-UTC phase still requires a measurement on the PA1616D.

### Phone-independent vehicle channels

The compiled GR86/BRZ Gen2 profile decodes standard data frames on the listen-only CAN1 input before the BLE filter. USB and RS485 expose RPM, left-positive steering angle, engine-oil temperature, coolant temperature and the unscaled brake count. Each uses the same dequeue timestamp as the raw GR1 record. RPM ages out after 100 ms, steering and brake after 150 ms, and temperatures after 500 ms. A short payload marks its missing fields unavailable. PROFILE OFF and a CAN driver stop invalidate the OEM readings immediately. Per-PID BLE deny/divider and phone subscriptions do not affect them. Confirm the mappings against a capture from the specific year, transmission and ASC harness. The reference frames are published examples and the temperature boundary cases are synthetic. ECU-specific fault codes and pressure scaling need vehicle evidence. [Factory-channel table](../../docs/racechrono_preset.md#gen2-asc-factory-channels) · [Gen2 source](https://github.com/timurrrr/ft86/blob/5428bb9c2251a55b4efb0b55a063f697f1b50a34/can_bus/gen2.md)

## Acquisition and commissioning

- CAN1 receives 500 kbit/s Classical CAN. GPIO15 holds the transceiver in receive operation. The Rev1 PCB must independently omit the TX link and vehicle termination. The acquisition loop feeds SD recording before RaceChrono filtering. Check logger losses with UART0 `SHOW STATS`. [On-card format, reader and recovery](RECORDING.md)
- The Rev B NMEA parser, PA1616D configuration, PPS interrupt, RaceChrono BLE service and GR86 PID map remain in use. The map routes raw CAN IDs. Validate decoded units and ID availability at the actual ASC tap. The GNSS implementation tracks ACKs and observed cadence. A valid fix can correct a future date reported while position was unavailable. A correction must advance the previous positioned epoch and starts a fresh cadence and GGA-quality observation window. PPS/UTC correlation, the 10 Hz rate and BLE reconnection still need receiver/phone measurements on Rev1.
- The ADS112C04 at address 0x40 scans AIN0 (oil), AIN1–3 (auxiliary), REFP/4 and AVDD/4. Short single shots use gain 1, PGA bypass, 400 kHz I²C, DRDY and 2000 SPS turbo mode. The application services this scan cooperatively. The working sequence is REF, AVDD, oil, AUX1, oil, AUX2, oil, AUX3. Sample age starts at the START command. `SHOW STATS` reports coarse monitor voltages, errors and uncalibrated auxiliary counts. The proposed 400/50 Hz per-channel rates remain open pending scheduled capture and measured service intervals. [ADS112C04 datasheet, sections 8.3.9 and 8.5–8.6](https://www.ti.com/lit/ds/symlink/ads112c04.pdf) Status and conversion reads include the converter's MSB-first CRC-16. A bad word or a lost integrity setting clears all six cached inputs and restarts the scan after the retry interval. The driver also reads back the actual mux, gain, reference and acquisition mode before naming a sample. UART0 `SHOW STATS` separates CRC failures from valid replies reporting unexpected settings. Compared with plain status and data reads, the checks add 16 I²C byte periods across the status, configuration and result transactions, about 360 µs of wire time at 400 kHz before controller overhead. Measure the loaded scan cadence on the board. [TI ADS112C04 §§8.3.13 and 8.5.5](https://www.ti.com/lit/ds/symlink/ads112c04.pdf) The driver samples both rail monitors again after reading the converter and discards the scan if a rail is low or the start-to-read interval exceeds 5 ms.
- REFP and oil use the proposed 0.8047847652 path gain. Oil ADC-pin voltage is the single-ended code divided by 32768 times measured REFP. A separate factory/device-bound Rev1 NVS namespace stores electrical calibration. A failed NVS update preserves the active model. A successful edit invalidates the previous pressure result until resampling. Each mounted GR1 family captures the coefficients and pressure endpoint provenance alongside the calibration CRC. On a controlled power source, apply and measure two distinct connector voltages per path using `CAL ADC SIG 0 <V>`, `CAL ADC SIG 1 <V>` and corresponding `EXC` commands. Use a healthy reference while commissioning SIG. Sweep independently and record worst residual, then `CAL VERIFY SIG <errorV>` and `CAL VERIFY EXC <errorV>`. The retained 1–25 mV residual acceptance range and propagated ratio bound require actual verification on this ADC; TI describes its monitors as coarse. An unachievable bound leaves pressure unavailable. Verify before relaxing any limit. AUX ports need independent electrical calibration before publishing engineering units.
- The Honeywell default transfer is 10–90% of excitation across 0–150 psi sealed gauge. `CAL 0` and `CAL 1` require traceable sealed-gauge endpoints. A valid zero has a zero payload. An unavailable pressure uses 0xFFFF plus flags. Port or core rail faults, loss of I²C/DRDY, saturated or stale inputs invalidate measurements. Acquisition discards stored input samples across a bad rail interval. Recovery takes three distinct clean pressure conversions. The hardware signal aggregates faults on multiple branches. [Rev1 RaceChrono oil equation](../../docs/racechrono_preset.md)
- GR1 records raw CAN1, ADC counts and diagnostics, filtered oil pressure, accepted RMC epochs/positions/velocities, PPS edge observations and tagged local IMU FIFO words independently of phone connectivity. The recording guide documents source ages, fault and loss semantics. The logger also records selected raw flex edges and complete expansion CAN frames when their local commissioning profiles are enabled. The native wired endpoints publish configured channels and forward numerical RaceChrono Monitor results. The wired validity mask expires each lap field 2.5 seconds after its own BLE write. The status age reports the last complete refresh. An older queued write cannot restore a value the app has already invalidated. GPIO47 sources the active-high status LED through R605. UART0 at 115200 remains the recovery CLI. Verify cable voltage drops, sensor-reference uncertainty, fault behavior, LED polarity, acquisition rate under SD/BLE load, and phone filter/invalid-display behavior on the assembled board.


## Inspecting from a host

Open the logger's native USB CDC port from a Linux PC or SBC. The standard-library client reads this boot's catalog, scales the advertised units, preserves source age and quality, and shows a null engineering value if a sample is stale or invalid. The command port stays on UART0. Select the actual enumerated device path on the host.

```sh
python3 firmware/rev1/tools/read_live.py /dev/ttyACM0 catalog
python3 firmware/rev1/tools/read_live.py /dev/ttyACM0 status
python3 firmware/rev1/tools/read_live.py /dev/ttyACM0 stream oil_pressure sensor_exc_v uptime --batches 20
```

The client exits on removal, an incompatible schema or a new boot ID. Reopen it to discover the current logger and subscription. Use a USB host that supplies attachment VBUS. The CLI sends only catalog, status and volatile subscription requests. The host interoperability test uses a pseudoterminal and the production embedded parser, catalog and endpoint. Enumeration, DTR and concurrent acquisition on a physical bus still need a bench run.

## Wired clients

The active build selects the S3 USB-OTG/TinyUSB mode, native CDC ACM under host-sensed VBUS, and UART0 console/recovery. This adds about 70 kB of flash and 25 kB static RAM relative to the hardware-CDC Monitor build. The self-powered descriptor requests 2 mA on VBUS. Baud/DTR reboot actions are disabled on telemetry CDC. UART2 serves the dedicated THVD2410 in half-duplex mode at 250 kbaud. The MCU transmits display polls and hardware/driver RTS controls DE. The display power path depends on MCP2518FD GPIO1. Read the [wire integration and test procedure](protocol/INTEGRATION.md) before connecting a client.

`python3 firmware/rev1/tests/test_transport.py` compiles the embedded parser, catalog and command endpoint and exercises them against the Python reference. `SHOW STATS` reports USB, RS485, Monitor and card state over UART0. Use the GR1 reader for recovered session files. Acquisition and card recording initialize independently of USB DTR, display replies and phone subscriptions.

### Expansion controller and display power

UART0 `DISPLAY ON` requires healthy core rails and a released shared fault input. The MCP2518FD drives GPIO0 high for CAN2 standby and leaves GPIO1 as an input with its external pull-down while display power is off. On enable, firmware preloads GPIO1 high before driving it, then checks direction, latch and pin. `CAN2 STATUS` reports the startup phase. U1101 pulls FLT low while its output ramps. Firmware requires a sampled assertion followed by release within 150 ms of the command. A missed assertion, a persistent fault or loss of the core rail shuts the command off. After startup, a sampled shared fault shuts it off on the next service. A second ON during startup preserves the original deadline. Sensor samples remain invalid while the shared fault is asserted. GPIO1 readback measures the command level. Verify startup with J705 voltage under load. SPI loss leaves the physical power state unknown. An S3-only reset can leave the MCP output energized until reinitialization. [TI TPS2660, §9.3.5.3](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=24) · [MCP2518FD IOCON registers](https://ww1.microchip.com/downloads/en/DeviceDoc/External-CAN-FD-Controller-with-SPI-Interface-DS20006027B.pdf)

The optional GJP Gen2 passive IO Box profile supplies ethanol, fuel temperature and sensor faults to wired clients. Valid ethanol/temperature pairs share RaceChrono’s filter and notification budget. A new BLE session starts with fresh samples. Raw CAN2 remains available for other kits. [GJP firmware selection and file decoding](RECORDING.md#gjp-gen2-passive-logging-profile)
