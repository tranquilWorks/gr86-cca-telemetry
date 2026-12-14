# GR86 R2D B3-E8 | Engineering hold

[KiCad project](cad/GR86_Rev1.kicad_pro) · [Board](cad/GR86_Rev1.kicad_pcb) · [Firmware source](firmware-source/firmware/rev1/cca_telemetry/src/can2.cpp) · [Comparison and hashes](checks/comparison.txt)

E8 is a separate six-layer candidate. The E6 purchase files and station identity remain tied to E6. Do not use them to fabricate or enroll E8. No supplier, lab or first-article results were added.

## What changed

- Narrowed the longest USB runs from 0.18 to 0.15 mm on In3 and 0.24 to 0.21 mm on the back. The new zone rule keeps ground fill 0.35 mm from USB data traces on their own layer. It leaves the reference planes intact. The [30 samples on changed long traces](checks/usb-pour.csv) show about 0.3505 mm to the nearest same-layer ground.
- Widened 41 sections on loaded power paths. The [exact changes](checks/widths.json) give the net, copper layer index, endpoints in mm, old width and new width. Tracks retain their centerlines. The 178 BOM groups, 313 machine positions and eight manual positions carry over. U401 remains owner fitted. The factory paste, mask and outline comparisons match after stripping dates and revision identifiers.
- The expansion controller keeps 4 MHz SPI mode 0. Firmware requests and reads back ESP32 drive level 1 on SCK and MOSI. It retries after configuration failure. It adds 1 µs before the first transfer, after the last transfer and after chip select goes high. The [controller test](firmware-source/firmware/rev1/tests/test_can2.py) exercises both display profiles, failed drive configuration, bad readback and guard ordering. The application compiled with Arduino ESP32 3.3.6. Compiler warnings came from SDK headers. Host tests do not measure pin behavior or FIFO headroom on a busy bus.

## Electrical comparisons

| Check | Result | Limit of the result |
|---|---|---|
| [DRC and schematic parity](checks/drc), [ERC](checks/erc) | Zero violations or unconnected items under enabled rules. Six etched layers reconcile to 278 nets and 856 plated barrels. | Factory drill compensation, mask registration, impedance and workmanship still need confirmation. |
| [Ground coverage](checks/gaps.csv) and [field cuts](checks/fields.csv) | 1,533 selected runs on 95 nets. All 475 projection gaps solved. The longest merged SCK gap remains 0.451 mm. | The isolated display return accounts for the longest opening. Transverse cuts omit 3D launches. |
| [USB differential impedance](checks/modes.csv) | At the finest nominal mesh the long inner pair moved from 77.49–81.49 to 88.71–89.75 Ω. The long rear pair moved from 78.57–84.64 to 90.93–92.07 Ω. | Uniform rectangular pairs at 0.38 and 0.44 mm pitch. Includes alternative side and back reference conditions. The unmodified front breakouts, connector branches and via launches still require TDR and an eye test in both orientations. |
| [SPI and USB step responses](checks/steps.csv) | 240 cases with one midpoint crossing apiece. Maximum induced SPI excursion 34 mV. Worst SPI settling to 5% was 13.92 ns. | Simplified lossless lines, linear drivers and capacitor loads. No IC clamps, board measurement or IBIS correlation. |
| [Forward power paths](checks/results-rails.csv) | At 100 °C and nominal copper, shared drop to R151 fell from 42.10 to 39.58 mV. U801 fell from 25.41 to 23.55 mV. No modeled endpoint worsened in four cases per endpoint. | Current follows one minimum-resistance path per load, sharing common segments. Pads are ideal. Return, shunt and regulator drops are excluded. The three rail groups are separate scenarios. |
| [Sensor excitation](checks/sensor.csv) | 768 E8 J704 cases span 4.9198–5.0877 V. The upper peak rose by about 0.37 mV relative to E7. | 0 ↔ 75 mA total, isolated J704 load, 1 µs edges, assumed PI controller and ideal return. The separate four-port DC run divides 75 mA equally. |
| [Regulator replay](checks/regulator.csv.gz) | All 13,632 required cases passed. The 32 intentionally hard-connected negative controls failed as expected. Output matches E6 byte for byte. | The E8 netlist has identical connections, values and footprints. This lumped model does not include the layout changes. |
| [Heat](checks/heat.csv) | Worst trial at 8 V local input, 0.99 A and 85 °C ambient estimates 140.85 °C junction at 43.4 °C/W. At 105 °C ambient it estimates 160.85 °C. | The same model caps load at 0.804 A and 0.464 A respectively for the 125 °C design target. No automatic thermal derating is implemented. These are provisional test limits. Measure the actual enclosed board. |

### Remaining decisions

1. Request controlled 90 Ω differential impedance on the actual stack and coupons for both USB geometries. The [Espressif layout target](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) is 90 Ω ±10%. All 12 E8 cases combining ±5% width, dielectric thickness and copper thickness with a ±0.2 dielectric constant shift stayed inside 81–99 Ω. Seven of the 12 wider ±10% trials missed. These are selected correlated extremes. Recompute using the supplier's etched profile, tolerances and dielectric data before approving the stack.
2. Measure SCK, MOSI and MISO at the receivers during concurrent CAN and storage traffic. The [longest parallel SCK and MOSI run](checks/parallel.csv) is 14.25 mm, with 0.773 mm edge gap. The equal-length modal screen uses symmetric loads over that section. It omits broadside and other aggressors. A 15 Ω ideal source reached 4.86 V. A 45 Ω source peaked at 3.34 V. [Drive level](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/peripherals/gpio.html) does not specify either resistance. Check the actual waveform before selecting any series resistor. At 4 MHz the 125 ns half period leaves about 106 ns after modeled settling and 5 ns setup. The read proxy leaves 77 ns after two settling allowances and 20 ns controller output delay, before ESP sampling and clock uncertainty. See [MCP2518FD table 7-6](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/External-CAN-FD-Controller-with-SPI-Interface-DS20006027B.pdf#page=81).
3. Qualify U121 at maximum simultaneous demand in the enclosure. The [TI thermal metric](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf) depends on test-board conditions. At full load the worst 8 V trial exceeds the design target above about 69 °C ambient. Measure power loss, case temperatures and thermal equilibrium before setting the operating envelope.

## Cost

The [December 9 snapshot comparison](checks/sourcing.csv) matches 100 of 138 E8 lines by exact MPN and supplier code. It applies historical tiers and retains the old per-lot feeder allowance. Pooling parts for two 25-unit builds reduces that partial estimate from $88.31 to $80.06 per start. Six matched lines lacked sufficient historical stock for the modeled pooled quantity. The remaining 94 lines account for $367.13 of possible savings over 50 starts. No allocation or current price is implied.

At $150 with 48 units sold out of 50, a 30% target margin and an illustrative $5 warranty reserve per sale, the [budget](checks/cost-envelope.csv) leaves $15.94 per board started for all 38 unpriced lines, six-layer fabrication, assembly, enclosure, owner work, testing and freight. Treat the target as unproven. Price the six-layer build and the missing items before committing. No lower-grade substitutions were made.

## Replay

Run [verify_e8.sh](../verify_e8.sh) with a new scratch directory. Use absolute paths for KICAD_CLI and PCB_PYTHON from KiCad 9.0.9, CAM_PYTHON with NumPy, Shapely 2 and Gerbonara, NGSPICE, ARDUINO_CLI and ARDUINO_CLI_CONFIG. The source uses the adjacent E6 models, E7 board and R2C catalog snapshot. The numerical programs require Python 3.11 or newer and GNU C++17 with OpenMP. The regenerated raw plots are for comparison only. The scripts do not approve release.

