# E9 design review • 14 December 2026 • HOLD

**[46c response and current decision](REVISION.md) · Engineering hold.** The unused U153 PG is grounded. U152 still drives 3V3_ENABLE.

**Selected configuration** • [C407 on E9](bench/retention/README.md) · [Factory allocation and owner exceptions](bench/procurement/README.md) · [ITP](bench/first-article/ITP.md) · [ATP](bench/first-article/ATP.md). No separate PCB or added SPI parts.

Read the [schematics](E9-schematics.pdf) and [assembly packet](E9-visual-review.pdf) alongside [population changes](delta.json). The profile 7 logger always includes J705, its 40 other formerly omitted parts and R301. R1108, R1127 and R1129 were already fitted. The display accessory remains optional. No claim of automotive qualification.

## Wiring drawing • H2 display accessory

Use the purchased [Waveshare 28141 BOX](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B). Check the 116.3 × 79 mm case, mounting depth, strain relief, connector and screwdriver access, rear airflow and vibration allowance. Confirm the actual PCB label, DC 7–36 V input and A/B polarity on receipt. Leave J706 for CAN2 and flex. Prewire and strain-relieve the two terminal groups inside the mount. Leave the user one locking plug.

```
 Mating faces, rotated so cavities 1–3 are the lower row
 plug 43025-0600                 header J705 43045-0602
  [4 B] [5 –] [6 –]              [6 –] [5 –] [4 B]
  [1 +] [2 –] [3 A]              [3 A] [2 –] [1 +]
   ^ moulded 1                                 ^ square pad
 1  red    20 AWG  ====================== DC group 13  +
 2  black  20 AWG  ====================== DC group 13  −
 3  white  22 AWG  ~~~~~ twisted ~~~~~~~~ RS485 group 16  A
 4  blue   22 AWG  ~~~~~ 120 Ω pair ~~~~~ RS485 group 16  B
 5 and 6 empty. Do not populate. 13 and 16 are diagram callouts.
```

Verify orientation against the first-circuit identifier and a de-energized continuity coupon before applying power. The [housing drawing](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43025/430250600_sd.pdf) governs. Use four [43030-0007 tin contacts](https://www.molex.com/en-us/products/part-detail/430300007), 1.42–1.85 mm OD and 2.54–2.92 mm strip with [63819-0000 tooling](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/applicationtoolingspecificationpdf/638/63819/ATS-638190000-001.pdf). Check crimp height and pull force per tool table for each wire lot. Inspect insulation grip, strand containment, latch engagement and secondary retention. Specify flexible automotive jacket, 2.0 m ±50 mm including 100 mm breakout, ≤15 mm untwist. Trial fit and verify terminal acceptance, temperature and abrasion protection. Disconnect power before mating. No vehicle feed to 5 V, VOUT or USB.

Measure each isolated conductor end to end and every other pair for shorts. Reject power loop >0.20 Ω including contacts at operating temperature. R1111 120 Ω and the far switch on should give approximately 60 Ω across the de-energized attached pair. Confirm idle bias, opposite marking conventions, ground offset, common mode and loading with either end off.

## Current budget and protection

Use [the revised concurrent power limits](REWORK.md) for first-article planning. Earlier isolated branch stresses below provide comparisons only.

At the provisional 2.25 W screen load and 90% conversion assumption expect 208 mA at 12 V, 313 mA at 8 V. The hot 0.20 Ω loop loses 42 mV and 8.8 mW at 210 mA or 200 mV and 200 mW at 1 A. [Sweep](checks/harness.csv) excludes board loss. A 7 V source has no headroom. Budget logger input separately. At 4.95 W and an assumed 80% logger efficiency, both branches draw about 1.09 A at 8 V or 0.73 A at 12 V before other losses and transients. Verify ASC feed, upstream fuse, F1.3 and both returns against total and measured inrush.

RAW_12V splits ahead of F101. Follow F1101 1.25 A, D1111, Q1103/U1103 cutoff, then [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf). R1104 12 kΩ gives approximately 1 A nominal. Neither the limit nor the fuse rating establishes coordination. Check clamp energy, switch SOA, hot fuse derating and fault clearing time. Capture DISPLAY_EN, SHDN, LINE_GOOD, FLT_N, protected output, terminal voltage and reset at boot, crank, overvoltage, open circuit, hot plug, protected overload and reversed harness. R1108 biases off. Readback of the MCP GPIO is not an output voltmeter. Reset the ESP alone with the MCP retained and block SPI deliberately on an isolated fixture. If the accessory stays powered outside valid conditions, add an independent rail-qualified inhibit before release. Check both CAN2 modes and USB backfeed.

## Navigation

U403 feeds GPS_3V3 via R401 on its input. U401.4 uses the [PA1616D internal diode and 470 Ω path](https://cdn-shop.adafruit.com/product-files/5186/5186_PA1616D_Datasheet.pdf), C406 100 nF local bypass, R412 100 Ω and rear [KEMET FMR0H104ZF](https://search.kemet.com/download/specsheet/FMR0H104ZF). Probe R412 both ends relative to TP405, divide differential voltage by measured resistance, and record TP404 and TP403 simultaneously. Verify the supplied module has this charge path, isolation with R401 open and off-state leakage. A retained RTC cannot supply the MCU, tracking or PPS. Test cold reconfiguration, antenna bias and RF reception with and without sky.

Factory manual after reflow, 5 mm pitch, positive to pad 1, allow at least 11 × 7 × 12 mm plus case, solder and vibration clearance. Verify supplier lead drawing, polarity, allowable hand solder profile, rear enclosure and owner access to U401 before ordering. Rated 5.5 V and −40 to +85 °C. Do not assume the 1 kHz ESR or room-temperature typical 18 µA describes a hot DC backup.

[Curve samples](checks/backup.csv) integrate RC charge and constant current discharge. Room scenario uses 100 mF, 50 Ω, 28 µA combined, 3.3 V and a 0.30 V diode. [The ngspice sweep](bench/retention/README.md) includes C406 startup and reaches 6.56 mA additional peak in the modeled trials. A discharged 2 s start followed by 10 s off gives 0.088 V in the room case. Expect a cold start. After five minutes powered, the same circuit predicts 2.455 V after a 30-minute outage at room conditions. The cold and aged cases fall below 2 V. Characterize the initial outage and qualify any between-session claim separately. Check startup, leakage and reverse current on the actual module. The [rework procedure](bench/retention/README.md#assembly-and-reversible-isolation) isolates the reservoir without rerouting.

## CAN and station

F1.6 CANH, F1.5 CANL. Verify continuity GPIO5 → R301 (CRCW06030000Z0EA) → TP303 → U301.1, and R303 and R307 10 kΩ to 3V3 on TXD and standby. SJ301 open and R306 absent. Reject unintended termination. Check profile 7/H2 banner and recording. Use a separate acknowledging node and independent analyzer for power-on, bootloader, brownout, corrupt settings, upgrade, recovery and normal 500 kbit/s traffic. Require zero driven frames, ACK and active errors. Track TXD and STB with the differential bus. No vehicle TX or virtual CAN bridge authorized. Physical inhibition is gone.

## Model limits and layout

* R123.2 remains on 5V_SOURCE. The shunt offset is 1.2 + 4.096 × 15800 / 17130 = 4.97798 V. The [ratio comparison](checks/ratio.csv) separates arithmetic sensitivity from qualification. Opposing 0.0725% envelopes shift about ±0.426 mV. One possible allocation is 100 ppm initial, 500 ppm temperature at 5 ppm/K over 100 K and 125 ppm drift. Verify drift, TCR and working voltage by actual grade. Static drops are 0.318 and 3.778 V, dissipations about 0.08 and 0.90 mW. The 0.1625% option costs about another 0.53 mV. Keep both exact parts pending new bias, ripple, startup and thermal replay for any substitution.
* [Regulator replay](checks/regulator.csv.gz) against E9 native connectivity and BOM reproduces 13,632 expected passes and 32 intentional failures. Minimum lower and upper reserves 18.356 and 10.375 mV. Worst ripple 81.86 mV and peak 1.880 A. The 0.00789 ns residual depends on the solver floor and timestep. Verify timing on hardware. The E6 parameter envelope cannot bound unmodeled variations. The [thermal sweep](checks/heat.csv) includes cases above 125 °C. At the prior 8 V, 0.99 A, 85 °C condition, 140.85 °C exceeds target. Do not authorize this continuous envelope. Measure enclosure thermal resistance with display and recharge active, derate current using the corresponding 125 °C column, or improve heat spreading and repeat.
* [64 forward paths](checks/rails.csv) compare matched copper cases without return drops. Return-field analysis samples 477 gap sections. Longest SCK interruption is about 0.451 mm. R409 moves 0.465 mm for via clearance. Preserve the antenna keepout. C123 changes two endpoints only. [CAM comparison](checks/ipc.json) covers 278 nets and 860 plated barrels. No opens, shorts or unmatched groups. Compare manual paste omissions to [exclusions](checks/excluded.json). Actual stencil, mask registration, DFM and receiver margins are pending.
* [USB sweep](checks/modes.csv) reproduces the E8 79.99–103.32 Ω range. Outer trace 0.21 mm and gap 0.23 mm describe the model section, not the entire launch. [Unclamped SPI cases](checks/steps.csv) reach 4.86 V. Scope both ends under simultaneous display, CAN and SD activity. Evaluate 22–47 Ω at each driver if receiver excursion or settling fails. No fitted damping claimed. Retain voltage supervision. Do not use an unprotected vehicle divider on a shared measurement channel or rely on a voltage sample for safe SD shutdown.
* Shared excitation remains a common failure domain. Limit total continuous load to 75 mA. Sensor sweep spans 4.9198–5.0877 V under modeled cases. Test every accessory short and recovery with simultaneous oil capture. Reject pressure on rail failure. Separate protected auxiliary branches if pressure availability during a short becomes mandatory.

## Request for quotation • unsent

[Exact line list](assembly/sourcing.csv) includes owners, supplier codes, dated history, missing codes, feeder assumptions and unresolved allocations. Request separate 25 twice yearly and pooled 50 pricing, lead, stock reservation, lifecycle, MOQ, attrition, currency, taxes, freight and validity. Include 356 SMT and 10 manual placements per start, stencil, fixtures, assembly, electrical test, yield losses and U401 owner cost separately. No alternate is approved. Confirm both H-grade controllers including [exact LTC4367 ordering lead](https://www.digikey.com/en/products/detail/analog-devices-inc/LTC4367HMS8-TRPBF/5699886), C907, R1205, C407 and all unmatched lines. Ask for cut tape or consignment first. Historical 5,000 and 1,000 MOQ leads for R122 and R123 imply cash 5000 × quoted 0805 price + 1000 × quoted 0603 price. No valid unit prices yet.

[Budget](assembly/budget.csv) uses historical matches only. At $150 retail, 30% margin, $5 reserve and 24 sales per 25 starts, the priced subset alone is $1.95 over allocation per start. Pooling 50 leaves $8.63 for 45 unpriced lines and all other expenses on exact matches alone. Counting four plausible connector aliases brings the historical subset to $97.30, already $1.30 over the allowance. Quote the 28141 BOX separately including mounting, cable, housing, four terminals, assembly, flashing and test. No reserved inventory.

Request an orderable JLC six-layer stack and signed cross-section for 70/35/35/35/35/70 µm copper, nominal 0.203/0.160/0.574/0.160/0.203 mm dielectrics. Obtain Dk, loss, thickness, finished widths/gaps and tolerance by layer, copper profile, annular rings, drill compensation, registration, mask web, resin and via treatment. Require explicit 0.15 mm outer-track approval at 70 µm, IMU common mask and separate paste, USB 90 Ω differential launch and coupon proposal with TDR. [Public limits](https://jlcpcb.com/capabilities/pcb-capabilities) do not establish this stack. No CAM edits approved. Incorporate any change in native rules and rerun routing, planes, drop, thermal, impedance and CAM before release.

### Backup alternatives evaluated

For a single ideal capacitor at 3.0 V with 28 µA total load, 30 minutes requires at least 50.4 mF. Even ignoring ESR, R412 and drain during charging, the module's 470 Ω alone allows at most 2 / (470 × ln 3) = 3.87 mF to reach 2 V in 2 s from zero. The two bounds do not overlap. Changing capacitance alone cannot resolve this.

[Staging screen](checks/staged-concept.csv) compares 240 alternative cases. These circuits are absent from the board. A small local fast stage with a separate 680 Ω controlled charge path for the isolated slow reservoir passes all 60 room scenarios but fails all 60 elevated-drain cases using the internal source alone. Adding a reverse-blocking assisted charge path with 330 Ω plus 5 Ω assumed fast ESR passes 24 of 60 elevated-drain cases. At 1.5 mF and 220 mF **effective**, 3.15 V supply, 75 µA total drain and 80 mV per assumed isolation stage, the model gives 2.488 V after the first outage and 2.160 V after 600 s charging and 1800 s off. Initial combined charge current is 18.23 mA. At 300 s the long outage still fails. These figures assume near-ideal reservoir selection, no charge sharing and bounded off-state drain. Proof requires measured module behavior, isolation losses, allowable startup load and available rear height before selecting the topology. The owner selected the removable single capacitor. The staged alternative is retired.

Request **two separate USB coupons** retaining 0.35 mm same-layer ground setback. Specify 0.15 mm width on 0.38 mm center pitch on In3.Cu and 0.21 mm width on 0.44 mm pitch on B.Cu. Compare the nominal 88.71–89.75 and 90.93–92.07 Ω windows after compensation. Seven of twelve wider model trials miss 81–99 Ω. These trials have no statistical weights. Confirm returns and both connector orientations on the actual stack. Measure the F1 voltage independently during power-loss tests. All six multiplexed channels are assigned, so an input monitor would require additional protected conversion or displacing an existing measurement. No extra monitor is fitted.

## E9.5 controlled changes

Use the [current decision and operating envelope](REVISION.md) for electrical limits. See [the plotted contact comparison](checks/234/cam.txt) and [page 20](E9-visual-review.pdf#page=20). E95_R1401 and E95_R1403 add outward copper and mask only, with unnumbered paste apertures kept at the original centers. Their two numbered contacts move outward by 0.20 and 0.15 mm respectively. This changes contact datums, dry probe locations, the BOM footprint column, IPC and film hashes. Keep the original placement origins, rotations and resistor values. Do not mix the earlier board and new fixture. The C206 category ceiling is 105 °C. The artwork remains on hold for supplier review and first-article testing.

## E9.8 fixture F98

Use [these four coordinates](checks/07b/targets.csv) with the [drawing](E9-visual-review.pdf#page=20). Measure in millimetres from the native board origin, top view. Keep the two R1401 targets. Move R1403 pad 1 from X 44.250 to 44.238 and pad 2 from 41.150 to 41.162. Both stay at Y 71.520. These offsets apply only to the nest. Never adjust the BOM, placements, board lands or stencil to match a probe.

The original [F96 screen](checks/631/fixture.csv) left 7.54 µm above the mask reserve. Its paste clearance was 32.54 µm. Each micrometre toward the body adds one to the mask margin and consumes one at the paste edge. On the [1 µm grid](checks/07b/offsets.csv), 12 and 13 µm tie for the highest minimum surplus. Choosing 12 preserves the larger paste clearance. The [new screen](checks/07b/fixture.csv) at 20 µm total registration leaves 44.54 µm mask reserve against a strict >25 µm requirement, 20.54 µm paste clearance and 179.54 µm minimum shank clearance at R1403. The 39.54 µm trial fails. Apply the unrounded limits. Keep the 20 µm tooling target.

Include XY placement error of the probe relative to the finished land, datum shifts, rotation at each probe, local board distortion and repeat contact in the combined radial registration number. A separate 20 µm per axis can reach 28.28 µm before rotation or local variation. Treat tip radius, tilt and the process allowances below separately. Verify support, loaded force and contact resistance with repeated touchdowns on real reflowed samples. Reject any interference or damage. The model cannot predict the final fillet or contact reliability.

### Part and process assumptions

The stack and board are unchanged. The fitted-body screen uses 1.55 ±0.10 × 0.80 ±0.10 mm for R1401 RNCF0603TKY4K99 from the [Stackpole drawing, p. 3](https://datasheet.lcsc.com/datasheet/pdf/3baef92a569330713aa70baf92628f3d.pdf?productCode=C2480384#page=3) and 1.60 ±0.20 × 0.80 ±0.20 mm for R1403 PTFR0603Q1K00N9 from the [RESI family drawing, p. 2](https://xonstorage.z8.web.core.windows.net/pdf/resistortoday_ptfr0603b3k00n9_apr22_xonlink.pdf#page=2). Verify the exact ordering suffix, lot drawing and body dimensions with the supplier.

Use ±0.05 mm placement, 0.15 mm maximum fillet beyond the body, 0.05 mm inward mask loss, 0.025 mm copper loss, 0.05 mm outward paste allowance and a 0.15 mm neighbor keepout. The [case table](checks/82e/trials.csv) separates tip-to-fillet, perimeter, original paste and shank clearances. F96 was the original centred comparison. Use F98 for trials. The contact disk includes 0.03 mm tip radius, 0.02 mm registration and 0.50 × tan(2°) mm tilt sweep. An insulated R0.20 shank must clear both the worst body edge and neighboring courtyards. Confirm the stack on finished boards with the [station procedure](station/README.md).
