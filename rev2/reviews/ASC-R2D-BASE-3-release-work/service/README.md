**HOLD** Engineering station candidate. The firmware binaries are unchanged. The host checks and PCB identity are specific to the layout review.

# H2 serial service station

Use Linux, esptool 5.1.0, a powered and current-limited H2 fixture, UART0 programming with EN/BOOT, USB CDC, a calibrated pressure/voltage fixture, an isolated CAN1 bus with an ACK node, GNSS antenna and a sacrificial SD card. Inspect the board and install U401 before running the station.

Create a private JSON file with operator, fixture, meter, usb_port, isolated_can1 and serials. Each entry under serials uses the enrolled serial as its key and contains mac, board (the exact GR86 R2D BASE-2 or GR86 R2D BASE-3 marking), module (ESP32-S3-WROOM-1-N8R2), harness (H2) and lot. Only enroll an inspected board. Identify each instrument and retain the card readout with the traveler.

From the extracted directory, run the command appropriate to the board:

```sh
python3 tools/service.py blank SERIAL /dev/ttyUSB0 --station station.json --travelers travelers
python3 tools/service.py field SERIAL /dev/ttyUSB0 --station station.json --travelers travelers
```

The blank path requires erased flash. Field updates preserve calibration and use the selected application slot. The program checks readback, USB, calibrated rails, the run-specific isolated CAN1 challenge and profile 6/H2 SD records, including GNSS, PPS and motion. Perform the pressure endpoint procedure only when the serial's station entry supplies the approved reference and uncertainty. The CAN2/GJP and disturbance tests are in the first-article traveler. Qualify the station with one good board and one disconnected CAN lead before running a production lot.

The package includes the four rebuilt images, hashes and memory-only station tests. Run `python3 tools/test_service.py` to reproduce the flash/refusal tests without a board. The recorded station tests used host fixtures.

Set `flash_baud` in the station JSON to the speed qualified on J201. The default is 115200. The station passes it explicitly to esptool and records the byte count, baud, deadline, elapsed seconds, and result for each transfer. An 8 MiB read at the default speed gets 1,851 seconds and a full write gets 1,971 seconds. Qualify the elapsed times on an enrolled unit in both modes.

Before writing a field image the station prints the path to a private recovery receipt. Retain the original receipt in the traveler directory. If power fails, restore fixture power, enter the ROM bootloader and run the following command with the same unit, firmware, station and receipt.

```sh
python3 tools/service.py field SERIAL /dev/ttyUSB0 --station station.json --travelers travelers --resume-from travelers/ORIGINAL.field-recovery.json
python3 tools/test_interrupted_service.py
```

Recovery checks the ROM MAC, selected slot, NVS and all flash outside the write sectors before programming. It then reads back the entire flash and checks the device-bound calibration again.

For factory recovery on the same serial, keep the first erased-state receipt and the authoritative per-MAC files together. Use the matched recovery command after a cut. The docked SIG/EXC calibration uses instrument readback and records independent residuals. [Fixture, wiring and recovery procedure](fixture.md)

## Crank and recording recovery

Run the joined FA16/23/24 procedure on the instrumented article, then replay the real FA30 battery and ignition captures. It covers cold and hot H2 losses, the rated output loads and the real logger. [Operator procedure](protocol/crank.md) · [Capture settings](protocol/crank-settings.example.json)
