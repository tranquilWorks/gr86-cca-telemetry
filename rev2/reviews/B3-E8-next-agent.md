# B3-E8 follow-up for the next local build

**Engineering hold.** Branch the successor from the current `design/asc-r2d-e8` tip including these instructions. The hardware baseline is `abdea73bdda5dc18c24e77aa5c36019c2b783d4d` for the issued [six-layer E8 design and evidence](../qualification/E8/README.md). The [board](../qualification/E8/cad/GR86_Rev1.kicad_pcb) SHA-256 is `b6b004772b686401986277c2e2d0d58be6d44b711e5db8b023d2286508630f4e`. H2 and base profile 6 identify the E8 starting point. E6 purchase and station data do not identify this board.

## Approved changes for the successor · 2026-12-14

Build one logger population with powered RS485 fitted, a separately purchasable Waveshare ESP32-S3-Touch-LCD-4.3B screen, capacitor-backed PA1616D VBACKUP and factory-fitted R301. Keep CAN1 listen-only by default. The screen is optional in use. No extra display power connection, battery charging or manual startup command should be necessary.

1. Read [hardware, sourcing and harness instructions](B3-E8-successor-hardware.md) before the schematic freeze. Update every population, protection and power-budget assumption affected by these decisions.
2. Preserve the four closure items below. Their quantities and test results describe the baseline only.
3. Implement and verify [logger, screen, calibration and desktop telemetry work](B3-E8-successor-telemetry.md) against the new revision. Use its acceptance table for the return package.

Start sourcing and the stack inquiry in parallel. Resolve the fixture interface before freezing schematic changes. Set the actual fabrication rules before rerouting. Produce a separately identified candidate with reproducible edits. Keep supplier responses, model results, and physical evidence distinct. These four items do not supersede the remaining E8 checks.

## 1. Make the 25-board order repeatable

Target two builds of 25 a year. The owner fits U401 PA1616D only. Include the eight factory manual placements as well as the 313 machine placements in the assembly quote. Reconcile any population changes. Avoid adding owner rework or a permanent calibration jumper installation step.

Start from [the sourcing snapshot](../qualification/E8/checks/sourcing.csv). Of 138 lines, 38 are unpriced including 15 missing supplier codes. The December 9 figures are historical. An empty field does not establish obsolescence.

| Priority | Starting evidence | Required disposition |
|---|---|---|
| R122 and R123 | RNCF0805TTW1K33, 1.33 kΩ and RNCF0603TKY15K8, 15.8 kΩ. Both 0.01%. Prior MOQ leads of 5,000 and 1,000 need fresh quotes. | First seek verified small-quantity equivalents and an assembly path. If unavailable, compare alternative ratios or tolerances against the error budget. Include TCR, drift, package, working voltage, price and minimum cash outlay. |
| U101, C907, R1205 | Historical stock versus buy quantity including allowance was 0/25, 6/29 and 11/41. | Verify the exact H-grade LTC4367HMS8#TRPBF and capacitor and resistor MPNs. Check JLC allocation, global sourcing or approved consignment and lead time. |
| Remaining BOM | Include R1404, R125, C124, R133, R124 and every unmatched line. | Return a dated machine-readable table with reference, exact manufacturer and MPN, assembler code, lifecycle evidence, available stock, MOQ, feeder allowance, price breaks, lead time, procurement route, alternate and blocker. Quote 25 and pooled 50 separately. |

Keep the U122 offset feedback topology. R123 pad 2 returns to 5V_SOURCE. Check the nominal relation Vout ≈ Vfb + Vz × R123/(R122 + R123), then include bias current, ripple network, temperature, load, transitions, startup and crank. A nominal ratio match alone cannot qualify a replacement. Update model inputs and verify against the candidate netlist and BOM. Repeat the regulator sweep (13,632 baseline passes, 32 negative controls expected to fail), timing and thermal review. Report worst margins and any additional corners.

**Exit evidence** — Exact orderable BOM and assembly quote with costed alternates or an explicit list of unresolved allocations. Include fabrication, manual operations, owner parts, test and freight. Keep unavailable supplier evidence open.

## 2. Establish the fabrication process before routing

Request an orderable JLCPCB six-layer stack identifier and a written stack drawing for this copper weight. The E8 model assumes 70/35/35/35/35/70 µm copper and 0.203/0.160/0.574/0.160/0.203 mm dielectric separations. Obtain finished copper and etched cross-section tolerances, pressed dielectric thickness, material and Dk, finished board thickness, registration, minimum track and gap by layer, drill compensation, annular ring, via treatment, mask web and resin or plating constraints. Explicitly check **0.15 mm outer tracks at 70 µm**. Reconcile the IMU shared mask opening and separate paste apertures with assembly DFM.

For controlled 90 Ω differential USB request both coupon geometries. In3.Cu uses 0.15 mm width at 0.38 mm center pitch and B.Cu uses 0.21 mm at 0.44 mm pitch on the long runs. Preserve the 0.35 mm same-layer pour setback and check reference continuity. Recompute against supplier corners and compensation. The E8 nominal estimates are 88.71–89.75 Ω and 90.93–92.07 Ω. Seven of twelve wider modeled trials leave 81–99 Ω. That is a sensitivity result, not a yield estimate.

If the supplier requires a different stack, document the delta, encode the rules first and repeat routing, return-path, power-drop, thermal and impedance checks. Report all CAM edits. Capture the accepted drawing, DFM response and simulated bounds before ordering. Keep measured coupon TDR, actual launches and both USB orientations as distinct first-article checks.

## 3. Provide a repeatable pressure calibration interface

Trace [the excitation supply](../qualification/E8/cad/Sensor_Supply.kicad_sch) and [measurement path](../qualification/E8/cad/Oil_Pressure.kicad_sch) alongside [the oil model](../qualification/E8/firmware-source/firmware/rev1/cca_telemetry/src/oil_model.h). U1401 regulates about 5.02 V through U501, TP510 and R507 to TP505. TP505 feeds all four ports and the EXC measurement. The existing two-point fit requires at least 100 mV raw separation per path, about 124.3 mV at the connector at nominal gain. Changing the 12 V input or loading a healthy regulated rail is not a demonstrated EXC stimulus.

**Do not parallel a source with the live excitation output.** First demonstrate a controlled trim or a fixture-isolated stimulus path in the schematic with default operating state, current limits, fault behavior, settling, no backfeed and accessible contacts. Preserve the monitor and fault checks. A possible alternative is a separately justified one-point EXC model with bounded gain and offset over temperature, updated firmware, data versioning and regression tests. Do not weaken existing criteria simply to pass commissioning.

### Proposed semi-automatic station procedure

1. Use a deterministic script with a simulated-instrument mode, instrument identity and range checks, manual confirmation of connections, output-off startup and guaranteed shutdown on error. Record DUT ID, firmware hash, instrument IDs, calibration dates, raw observations and verdict. Read the existing calibration first. Use UART0 through J201 for commands. Power through F1. Use TP504 for the measurement return. TP509 is the private U501 return.
2. Disconnect the sensor. Drive J701.3 relative to J701.2 with a current-limited DC-capable AWG or DAC. Confirm the actual voltage at the connector with an independent calibrated meter, including high-impedance versus 50 Ω configuration. Confirm valid readings before saving each point. Use the approved EXC method separately. Abort on stale data, faults or insufficient span.
3. Use `CAL ADC SIG 0 <V>` and `CAL ADC SIG 1 <V>`, then the corresponding EXC commands with measured volts. Sweep independent intermediate points and operating extremes in both directions. Include instrument uncertainty and repeatability. Submit conservative residual bounds via `CAL VERIFY SIG <V>` and `CAL VERIFY EXC <V>`. Each must meet the 1–25 mV firmware bounds and the combined ratio limit of at most 0.006 across the range. Check the tighter bound for a shorter calibrated span. Repeat the sweep after reboot and check `CAL SHOW`, device identity, validity and retained calibration.
4. Test the actual 15 ft one-way harness. Measure supply and return drops separately, sensor-end differential excitation and signal relative to both returns. Include hot cable, connectors, concurrent auxiliary loads and engine-running interference. Verify the 95 mV harness allocation, 4.90–5.10 V board, 4.75–5.25 V remote and 75 mA total continuous limits. Include the remote ground offset in the pressure error calculation.
5. Retain the Honeywell nominal curve unless measured pressure standards are available. Reserve `CAL 0` and `CAL 1` for valid physical endpoints referenced to the sealed-gauge specification. An electrical sweep alone cannot qualify the transducer. Verify open, short and recovery behavior on a protected fixture and save a per-unit report. Never assume key-on ambient is zero.

**Exit evidence** — Show that a production-populated board can complete the entire procedure without solder rework or bypassing a fault. Return the fixture drawing, script, dry-run and failure tests, and measured residuals when hardware is available. Leave physical verification open until then.

## 4. Center the two ground track ends near C123

KiCad CLI 10.0.8 with the E8 project library reproduced two `track_not_centered_on_via` warnings, zero errors and zero unconnected pads. Both 0.60 mm F.Cu GND tracks share the vertex (43.5500, 23.8500) mm, 0.0429 mm from the 0.60/0.30 mm via center. Copper overlaps. There is no indicated open circuit.

| Object | UUID | Edit in the next candidate |
|---|---|---|
| Via | `d4e4376d-5a34-5ffe-b43a-b001e056a8b0` | Keep center (43.5671, 23.8107) mm and geometry unchanged |
| Track | `4b8449df-a297-4130-aca9-d012cc6e0821` | Snap start to the via center |
| Track | `bf754b46-1982-4834-acb1-9c1fcf5d778d` | Snap end to the same center |

A temporary copy with just those two endpoint edits passed `kicad-cli pcb drc --refill-zones --severity-all -o trial.rpt GR86_Rev1.kicad_pcb` under 10.0.8 with zero reported violations and zero unconnected pads. This trial did not alter E8. Implement the fix in the successor generation flow, since [the E8 generator](../qualification/build_e8.py) starts from E7. Assert the original net, geometry and edit count. Refill and save, inspect the local copper and drill overlay, compare nets, run the pinned KiCad 9.0.9 checks and KiCad 10 with project libraries, then regenerate plots and hashes. Keep rules enabled.

## Return package

Publish updated human-readable schematics with wired signal flow, connector cavity and power-domain notes, fitted and omitted parts, and test-point callouts. Export a schematic-only PDF and a visual packet showing copper layers, both soldermask faces, assembly orientation, 3D views and missing or approximate models. Check PDFs against the native candidate and identify the revision on every sheet.

Return a separately identified candidate and a disposition for every item above and in both linked plans. List the changed files, verification commands, numeric limits, observed worst case, remaining evidence owner and unresolved decisions. Preserve E8 for comparison. Keep the order on hold until required supplier, bench, vehicle and human evidence is available.
