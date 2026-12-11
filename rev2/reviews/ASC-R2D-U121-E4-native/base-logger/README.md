# GR86 Rev 2 base logger

**BASE-2 is ready for independent review and an instrumented first article.** The display-free H2 logger passed all 13,632 operating cases and all 2,048 brownout cases. The smallest modeled 5 V margin was 1.93 mV. Production still requires physical measurements and supplier acceptance. [Current review, CAD, factory package and evidence](base-2/README.md)

**BASE-1 is the earlier display-free engineering build for the GR86 H2 loom.** It keeps standalone SD recording, GPS, the pressure and motion inputs, listen-only ASC CAN, independent CAN2 with the optional GJP Gen2 3.3.4 decoder, and USB. The physical board is marked `GR86 R2D BASE-1`. Its fitted 5 V circuit still exceeds the programmed pulse limit during a brownout. Keep fabrication on hold. [Editable KiCad project](base-logger-KiCad.zip) · [Power test results](power.md)

## What changed on the board

The base assembly omits J705 and 40 parts from the display interface and protection circuits. R1108 stays fitted because CAN2 checks that its display-enable GPIO is low during initialization. R1127 and R1129 hold the status expander inputs at defined levels. The display supply and RS485 pins have no fitted parts. The upstream filter, H2 MAIN pinout, CAN2 transceiver and J706 are preserved. BASE-1 has 306 factory placements and an owner-installed PA1616D. [Population check and all 41 omitted designators](population-check.json) · [Engineering BOM](engineering-BOM.csv) · [Native placement export](placements.csv)

KiCad 9.0.9 reopened the published project with zero schematic errors or warnings, zero board violations, zero open connections and zero schematic/PCB mismatches. Re-exported placements matched the published file byte for byte. These engineering files retain E3 copper and the optional footprint lands. [ERC](erc.rpt) · [DRC and parity](drc.json) · [Population and costing replay](population-cost-replay.zip)

## Firmware

Profile 6 identifies the base logger in each SD session. The base build keeps the display driver disabled, rejects a display power-on request, leaves its pins idle and omits RS485 from the USB capability report. GJP remains an opt-in decoder. The host suite passed 30 protocol tests, 43 integrated tests, the GPIO mapping and the native signal-processing and monitor fixtures. The CAN2 register test exercised both display populations, including listening and GJP capture on the base build. The ESP32-S3 app, bootloader, partition table and merged image were reproduced from the published source archive. No physical vehicle or SD-card trial has been recorded for BASE-1. [Bench firmware images](base-logger-firmware.zip) · [Buildable firmware source](base-logger-firmware-source.tar.gz) · [Test log](firmware-tests.log) · [Image check](app-image-info.txt) · [Build identities](build-identity.json)

To reproduce the base firmware, extract its source archive, install the pinned Arduino CLI 1.3.1 and ESP32 core 3.3.6, and run the following from the extracted root. NimBLE-Arduino 2.3.6 is included. The merged image contains the boot components. The application binary is for the application partition.

```sh
bash firmware/rev1/check.sh
FIRMWARE_BUILD_DIR="$PWD/build-base" bash firmware/rev1/build.sh
```

## Pilot cost

At 25 boards, the priced material including GPS is **$118.47** and selected assembly fees are **$12.36**, totaling **$130.83 per logger**. Pooling material for two separate 25-board runs gives **$121.69**. The H2 ASC shell and six MAIN sockets add $2.57 per unit at 25 if included. Three factory MPNs, bare boards, enclosure, the rest of the loom, freight, testing, margin and any change to the 5 V circuit remain outside the estimate. [Native-population totals](base-cost.csv) · [Parts and supplier links](base-sources.csv) · [Supplier and lot assumptions](../product-cost/README.md)

To reproduce the population check and price, extract the population and cost replay. The editable project is in the KiCad archive. The original E3 archive is required only to regenerate the variant from its parent. The native XML, board-derived placements and fitted-pad counts supplied in the replay are sufficient to reproduce the cost.

```sh
python3 tools/check_population.py . parent.xml
python3 cost/base_cost.py cost evidence/native.xml
```
