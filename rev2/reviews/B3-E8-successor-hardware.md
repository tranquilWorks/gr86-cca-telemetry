# Successor hardware and accessory requirements

[Start here](B3-E8-next-agent.md) · [Firmware and verification](B3-E8-successor-telemetry.md) · [E8 electrical evidence](../qualification/E8/README.md)

Approved direction as of 2026-12-14. E8 remains on engineering hold. The following describes work to perform on the next revision. Quantities, calculations and timing targets are inputs to qualification.

## H1 · A single cable to the dashboard

Fit the powered RS485 interface on every logger. Sell the display, its mount and the preterminated harness as an optional accessory. A customer should mount a pre-flashed display, plug in one harness and turn on the ignition. A logger with an empty display socket must operate fully. Keep J1201 available for USB device service and J706 for independent CAN2 and flex input.

### Specified display and supply evidence

Select **Waveshare ESP32-S3-Touch-LCD-4.3B**, standard bare board, **manufacturer SKU 27848**. The plain 4.3 model and boxed 28141 assembly are different parts. Match the label, PCB version and terminal positions on receipt. Do not substitute an identically named third-party board without comparison and approval.

| Evidence checked 2026-12-14 | Decision |
|---|---|
| [Waveshare specifications and terminal map](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B) | 800 × 480 IPS, 550 cd/m², 112.4 × 75.1 mm bare board. DC input 7–36 V. RS485 has automatic direction control and selectable termination. |
| [Manufacturer ordering page](https://www.waveshare.com/product/esp32-s3-touch-lcd-4.3b.htm) and [RobotShop USA RB-Wav-1934](https://www.robotshop.com/products/waveshare-esp32-s3-43-touch-display-development-board-type-b-800480-5-point-touch-wi-fi-bluetooth-no-case) | Catalogued. RobotShop listed USD 46.30 on demand without firm ETA. [The Pi Hut](https://thepihut.com/products/esp32-s3-development-board-with-4-3-capacitive-touch-lcd-display-800-x-480) showed board-only sold out. No reserved inventory. |
| Published operating range 0–65 °C | Prototype candidate. Measure screen and enclosure temperature in the actual vent position after parked soak and during use. Obtain storage and sunlight limits. If the intended envelope exceeds ratings, document the restriction or propose a qualified alternative before sale. |

Obtain a dated manufacturer or distributor quote for samples, 25 and 50, including hardware revision, lead time, continuity, return terms, landed cost and replacement options. Separate logger BOM cost from optional screen, flashing, enclosure, harness and installation kit. If the exact part cannot be ordered repeatedly, keep the interface and report the sourcing exception. Check a 1:1 mockup for gauge visibility, glare, driver clearance, airbag clearance, vent access, wiring exit and mounting loads.

### Harness definition

Use [J705 and U1101/U1102](../qualification/E8/cad/Display_Interface.kicad_sch) and the [separate cutoff](../qualification/E8/cad/Display_Cutoff.kicad_sch) as the starting circuit. J705 is Molex 0430450602. Preserve cavity numbering. The screen uses two terminal groups on the far end of one jacketed harness. Prewire that end and strain-relieve it inside the accessory so the user only handles a locking plug.

| J705 | Wire | Waveshare destination |
|---|---|---|
| 1 | Switched, protected vehicle voltage | DC power terminal 13, positive |
| 2 | Dedicated display return to board ground | DC power terminal 13, negative |
| 3 | RS485 A | RS485 terminal 16, A after polarity verification |
| 4 | RS485 B | RS485 terminal 16, B after polarity verification |
| 5, 6 | Empty | No connection |

13 and 16 are diagram callouts. Confirm actual markings and differential polarity on a sample. Never apply vehicle voltage to USB, I²C VOUT or 5 V pins. Supply a mating-face drawing, contacts, wire and crimp specs, lengths, voltage-drop and heating calculations, retention, continuity and short checks. Use a twisted data pair. Verify R1111 and the screen termination switch for 120 Ω at each end, approximately 60 Ω across an isolated unpowered harness with both endpoints attached. Check fail-safe idle, common mode, powered-off loading and ground offset.

### Power, protection and layout

- Reconcile the 41 E8 omitted positions on sheets 16 and 21. R1108, R1127 and R1129 are already fitted. Audit parts, footprints, paste, routing and placement for the entire branch. E8 pull-ups on absent fault sources cannot prove a working supply.
- Start with F1.3 → F1101 → D1111 → Q1103/U1103 → U1101 → J705.1. This branch is upstream of F101. Keep ignition qualification, independent fusing, reverse protection, transient and overvoltage limits, undervoltage cutoff, current limiting, controlled inrush, default-off state, shutdown and fault feedback. Simplify where equivalent protection is demonstrated. Include the additional H-grade controller in the sourcing review if retained.
- Confirm the ASC source, connector, loom, return and upstream fuse can support both loads. Measure full brightness, boot surge, radio activity, cable drop and hot plug. A listed 5 V × 450 mA is 2.25 W. At 12 V and assumed 90% conversion that suggests 0.21 A, with peak demand unknown. Recalculate the tentative 1 A branch, fuse coordination, switch safe operating area and fault energy using actual measurements. Keep the screen off U121 and the sensor supply.
- Capture vehicle input, J705 and remote terminal voltage, current, enable, fault and logger reset during cold/hot start, crank, hot disconnect, short, overload, reversed harness tests on a protected fixture and MCU-only reset. Verify valid operation inside the display envelope and controlled shutdown outside it. Check USB backfeed while programming either unit. A display fault must leave the logger and vehicle network operational.
- Test the shared MCP2518FD GPIO enable and its reset state, including a wedged SPI bus or retained output after ESP reset. If dependence on CAN2 prevents safe autonomous display operation, evaluate a separate enable. Exercise both CAN2 receive profiles with the screen active.

## H2 · PA1616D retention through crank and pit stops

Route U401.4 VBACKUP on [the GNSS sheet](../qualification/E8/cad/GPS.kicad_sch). Use a factory-fitted, voltage-rated, low-leakage capacitor with a controlled charging path from the switched GNSS supply, reverse isolation, local bypass as required, and accessible voltage/current test provision. Preserve RF clearance, antenna bias, hand access to U401 and the R401 isolation function. No replaceable cell, permanent battery feed or full-board hold-up is requested.

The [PA1616D datasheet](https://cdn-shop.adafruit.com/product-files/5186/5186_PA1616D_Datasheet.pdf) shows an internal diode and 470 Ω path. Check the actual supplied revision and charging paths in both power states. VBACKUP operates at 2.0–4.3 V, nominal 3.0 V. The cited 18 µA at 3 V and 25 °C is typical. Measure worst-case consumption. Retention preserves RTC and navigation data. Assume no PPS, tracking or logger operation during a main-rail outage.

| Design check | Calculation or proposed test |
|---|---|
| Capacity screening | Start with 47–100 mF. With 3.0 V charged, a 2.0 V floor and illustrative 28 µA total drain, ideal retention is 28.0 and 59.5 minutes respectively. A 30-minute target needs at least 50.4 mF **effective** before further margin. |
| First crank | From fully discharged, test 2 seconds of initial power then a 10-second outage. Reaching 2.0 V on 100 mF in 2 seconds alone requires 100 mA average net charge. Check available current, inrush and regulator heating. Evaluate a staged reservoir or another topology if rapid charge conflicts with long retention. |
| Between sessions | Target at least 30 minutes above the minimum following normal operation. Define the minimum charging interval. Sweep repeated interruptions, temperature, aging, capacitance tolerance, leakage, isolation loss and ESR. Log actual VBACKUP, GPS_3V3, main rail and time to valid UTC, fix and PPS mapping. |
| Recovery | Verify cold boot after complete discharge, startup without sky view, no backfeed, main-rail ripple and GNSS reconfiguration after retained starts. Compare first-fix distributions against E8. Retention cannot create a prior fix on the first installation. |

Return the actual MPN, charging and retention curves, worst margins, footprint, DFM, assembler stock and assembly temperature limits. Identify an unmet target explicitly if one capacitor cannot satisfy both cases.

## H3 · Factory-fitted CAN1 transmit link

Populate **R301, 0 Ω 0603, CRCW06030000Z0EA** or a qualified equivalent. Verify [GPIO5 → R301 → U301 TXD](../qualification/E8/cad/CAN.kicad_sch), R303 recessive bias, R307 standby bias and TP303. Leave R306 DNP and SJ301 open on the ASC tap. Update paste, CPL, assembly drawings, net tests, SKU, release claims and station checks. The physical transmit inhibit is removed. Production firmware starts in listen-only mode. See [CAN acceptance](B3-E8-successor-telemetry.md#f2--can-and-phone-interfaces).

## H4 · Carry forward system margins

- Preserve all [procurement, fabrication, calibration and via actions](B3-E8-next-agent.md). Add new components to the sourcing matrix, recompute total cost and rerun the six-layer stack and return-path analysis after routing. Measure SPI SCK, MOSI and MISO at receivers under simultaneous storage, display and CAN traffic. Consider source damping footprints based on margin. Retest both USB orientations.
- Characterize U121 in the installed enclosure behind the ASC connector. E8 modeled 140.85 °C junction at 8 V local input, 0.99 A and 85 °C ambient against a 125 °C target. Measure actual loads including capacitor recharge. Assess enclosure heating from the parallel display branch and harness drop. Retain the test points and shared rail interlock. Evaluate a protected input voltage channel if feasible. A voltage sample alone cannot guarantee time for SD shutdown.
- Keep four-port shared excitation within 75 mA continuous. Verify auxiliary faults invalidate affected data promptly. Evaluate separate oil and auxiliary current protection if a failed accessory can take out pressure telemetry. Document the common failure if retained. Keep the multiplexed ADC and six-axis IMU. Defer simultaneous conversion, magnetometer, RTK, integrated thermocouples, USB display sourcing and guaranteed crank ride-through.
