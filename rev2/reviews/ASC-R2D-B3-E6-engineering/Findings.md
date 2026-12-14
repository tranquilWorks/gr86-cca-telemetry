# B3-E6 engineering review

All 49 P1 and 10 P2 items are included. Fixed means the specific software, geometry or documentation defect was corrected. Partial means work remains. Failed identifies a reproduced regression. Bench and Supplier identify outstanding evidence. See the [open work and original acceptance tests](review/open-actions.csv). See [engineering notes](Engineering.md) and the [acceptance register](review/findings.csv).

## P1

| ID | Finding | Status | Result and next step |
|---|---|---|---|
| A05 | [Stencil transfer and thermal lands](review/print.csv) | Supplier | Swept 80–130 µm foil on both faces. D1201 improves from 0.663 at 120 µm to 0.795 at 100 µm. Inspect print volume and thermal lands before choosing foil. |
| A06 | [Hole registration margin](review/process.csv) | Supplier | At a hypothetical 100 µm combined radial loss the smallest via ring is 50 µm and slot ring 160 µm. Require the actual process stack and section coupons. |
| A07 | [Small process margins](review/process.csv) | Supplier | All 1,578 mask and paste face checks have ≥100 µm nominal gap. A 100 µm loss exhausts one face in each screen. Require a positive residual with signed registration limits. |
| A08 | [Tool and rework clearance](review/tight-courtyards.csv) | Partial | The 109 directed records match E5. The minimum gap remains 0.03 mm. Confirm nozzle clearance and rework access with the assembler. |
| A09 | [Fit and retention](review/footprints.csv) | Supplier | Flagged missing native models. Require mated STEP, retaining force, cable bend, cutouts and mounting interference checks. |
| A12 | [Lot economics and supply](review/budget.csv) | Supplier | Modeled cost ceilings for $100–150 selling prices including one lost unit per lot. Need exact landed quotes, yield, availability and channel costs on 137 MPNs. |
| P04 | [Card evidence selection](review/../service/tools/test_manifest.py) | Fixed | Complete family inventories on both sides of the event, card and trace binding and a pre-marker lead above two seconds. Added five adversarial tests. Physical durability remains in FA16. |
| P05 | [Insufficient numerical guard](review/../Power.md) | Fixed | The redesigned 5 V stage passes all 13,632 issued cases. The guarded phase, solver and component screens pass. See P06 and P11 for physical correlation. |
| P06 | [Front and converter loading](review/input.csv) | Partial | Ran 120 nominal and stress combinations across two extra series resistances. Still need measured loss and simultaneous load feedback. |
| P07 | [Remote undervoltage detector](review/monitor.csv) | Partial | Bounded local static thresholds across resistor and assumed bias, offset and output states. Scope local VIN, INA, OUTA, EN and return together to include lag and noise. |
| P08 | [Fuse, diode and thermal headroom](review/load.csv) | Bench | Modeled fuse and diode dissipation across 36 operating points. Measure inrush, continuous heat and fuse clearing on the H2 loom. |
| P09 | [Transient protection coordination](review/connector-pins.csv) | Bench | Raw exposure at F1.3 remains. Establish the upstream fuse and source impedance before pulse testing the connector and downstream clamps. |
| P10 | [5 V hot loop](review/switch-clearance.csv) | Partial | SW length is 13.988 mm. Its nearest same-face 5V_RIPPLE edge is 0.290 mm away. Check actual overshoot, loop emission and via heating. |
| P11 | [Shunt-assisted feedback](review/dem.csv) | Bench | The corrected zero-current rule and synchronous-slope update agree at 26.949 mV on main 3534 hot. Correlate FB, SW and branch currents across temperature. |
| P12 | [Reservoir impedance assumptions](review/branch-E6.csv) | Partial | Widened reservoir paths. C131 and C136 positive path estimates fell to 16.565 and 20.141 mΩ. Measure the full AC path with both banks active. |
| P13 | [3.3 V regulator and distribution](review/distribution.csv) | Partial | Estimated isolated U201 feed drop is 24.75 mV at 500 mA including R153. Measure far-end voltage under simultaneous radio and card bursts. |
| P14 | [Isolation, bulk and discharge](review/bleed.csv) | Partial | Swept bleed, capacitance and possible backfeed. A sustained 0.5 mA into 1 kΩ prevents decay below 0.5 V. Test all switch sequences. |
| P15 | [Combined power-good signal](review/coupling.csv) | Partial | Widened the gap to 3V3 from 0.152 to 0.406 mm over 10.619 mm. Drivers still share PG. Provide separate pickups and isolation for independent rail fault tests. |
| P16 | [Key-off and backfeed](review/../First-article.md) | Bench | Check powered USB, sensor and data combinations after key-off. Bound settled battery draw and rail decay. |
| R01 | [Return planes](review/Returns.pdf) | Partial | Checked 597 selected segments against plotted adjacent GND. SD_CLK has 1.352 mm of front and 10.352 mm of inner centerline off the selected projection. Verify actual return paths. |
| R02 | [Layer changes and stitching](review/transitions.csv) | Partial | CAN2 SCK returns are 0.820 and 1.151 mm away. MISO worst is 1.45 mm. Check remaining high-distance transitions. |
| R03 | [Clearance rules versus signal spacing](review/../qualification/parallel-review.csv) | Fixed | Locked class coverage for all 278 nets, intentional pair handling, 104 aggregate parallel screens and 62 switch records with actions. Field performance and stack qualification remain separate. |
| R06 | [USB D+ and D−](review/pair.csv) | Partial | USB paths through the series resistors total 79.799 and 79.795 mm excluding the resistor bodies. Five transitions before the resistors remain. Require actual stack, TDR and eye. |
| R07 | [USB entry and host sensing](review/Changes.pdf) | Partial | Moved seven parts to the front. VBUS pickup fell from 130.454 to 5.498 mm. Buffered valid grew to 139.016 mm. Check bounce, dead-board injection, ESD and reset with traffic. |
| R08 | [Expansion SPI coupling](review/parallel.csv) | Partial | SCK to INT longest segment is 14.987 mm at 0.290 mm. MOSI to INT narrowed to 0.283 mm. Measure both aggressors together. |
| R09 | [SD bus beside quiet nets](review/parallel.csv) | Partial | SD clock to DRDY gap increased to 0.435 mm. AIN0 still follows clock on In2. Check conversion noise during writes. |
| R10 | [Socket bypass and protection](review/paths.csv) | Partial | New socket feed reduced C803 to contact 4 from 21.36 to 7.711 mm and four changes to two. Move detect protection nearer pin 9. |
| R11 | [Persistent media recovery](review/../firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) | Bench | Reviewed retry paths. Preserve closed data and verify seated-card recovery for transient failures separately from permanent media faults. |
| R12 | [Vehicle CAN passivity](review/../forms/article.csv) | Bench | Preserved DNP termination and bias configuration. Prove silent CAN operation through boot, flashing, reset and power loss. |
| R13 | [Expansion CAN asymmetry](review/paths.csv) | Partial | Both CAN2 paths retain one transition each. D1001 branches are 4.392 and 3.292 mm. Confirm clamp response and 1.545 mm mismatch on GJP. |
| R15 | [Shared 400 kHz I²C](review/rise.csv) | Bench | Calculated the 400 kHz capacitance budget. Measure both edges at the far ends and include fixture capacitance. |
| R16 | [Reset and straps](review/transitions.csv) | Partial | Added a reset return. Scope EN, raw reset and straps with fixture attached and removed. Do not populate C203 by default. |
| R17 | [GNSS quiet area](review/regions.csv) | Partial | Moved CAN1_STB outside the patch. In1 ground is 98.344 percent. USB, 3V3 and enable still cross In2. Compare acquisition and PPS with active traffic. |
| R18 | [External antenna network](review/paths.csv) | Bench | Resolve the RF stack, matching and cable loss using a calibrated launch before changing L406. |
| S01 | [Oil input ESD path](review/Oil-entry.pdf) | Partial | Moved D501 behind J701. Each contact now has a 3.215 mm clamp branch with no layer changes. Check discharge current, residual voltage on the separate front route and the other ports. |
| S02 | [Fault and leakage coordination](review/efuse.csv) | Bench | Select leakage and surge limits together. Check adjacent inputs during one-port shorts and open returns. |
| S03 | [ADC reference and bypass placement](review/capacitors.csv) | Partial | Reduced C905 to U903.8 from 28.793 to 3.517 mm. Review C523 and C901 and measure ADC reference noise, channel settling and ground coupling. |
| S04 | [Precision, settling and contamination](review/analog.csv) | Bench | Computed resistor-only gain extremes and 6.085 ms nominal settling to 0.1 percent. Measure leakage, filter and multiplexing error. |
| S05 | [Shared excitation sense](review/distribution.csv) | Partial | Compared all four excitation paths. The longest drops 7.77 mV at 75 mA alone. Include shared load, differential return and loom in the final test. |
| S06 | [U1401 output filter and feedback](review/delta.csv) | Partial | Routed feedback to the C1406 land away from the load path. C1409 to U1401.8 fell from 29.078 to 11.845 mm. Verify biased capacitance, startup and loop response. |
| S07 | [Sensor loop evidence](review/port.csv) | Partial | All 384 distributed RC trials stayed within 4.923475–5.087244 V at J704 under assumed gains. Need measured source interaction and closed-loop response. |
| S08 | [eFuse overvoltage and current limit](review/efuse-charge.csv) | Partial | 144 ramp sensitivities leave at least 5.79 mA to the 85 mA reference point. Verify OV reset below 5.034 V, thermal retry, shorts, backdrive and logged validity. |
| S09 | [Hachi frequency input compatibility](review/frequency-edges.csv) | Partial | Rebalanced the reference with 169 kΩ at R1214. All 288 cases now cross, including 36 prior misses. Confirm actual Hachi drive, wiring, temperature and decode. |
| D02 | [Probe loop and net identity](review/probes.csv) | Partial | Indexed 40 test pads and 18 component contacts with nearest returns. Test physical access and correlation with short probe connections. |
| D03 | [Version selection](review/../README.md) | Fixed | Published one E6 start page with revision, CAD, firmware, CAM, hashes, issue list and order hold. Prior packets remain archived. |
| D04 | [Voltage terminology](review/../Engineering.md) | Partial | Separated battery, local nodes, allowed interruption and logging recovery. Product restart time and data-gap limits await acceptance. |
| D06 | [Manufacturing acceptance](review/../Manufacturing.md) | Supplier | Added RFQ and inspection requirements. Obtain signed process tolerances and agreed editions and class. |
| D07 | [Vehicle environment](review/../Engineering.md) | Bench | Outlined mounting, cold/hot, RF, vibration, power and data tests. Final severity depends on installation. |
| D08 | [Configuration and fixture coverage](review/rebuild.json) | Partial | Rebuilt profile 6 harness 2 from pinned source. All four images matched. Exercise real GPIO, sensor calibration and fixture interlocks. |

## P2

| ID | Finding | Status | Result and next step |
|---|---|---|---|
| A10 | [Panel and two-sided process](review/placements.csv) | Supplier | Issued the two-face placement register. Approve panel rails, real fiducials, process order and retention of underside parts. |
| A11 | [Inconsistent capacitor descriptions](review/../qualification/displayed-values.csv) | Fixed | Checked native BOM fields and corrected the remaining nine stale voltage labels on the printed sheets. Verified all 266 independent drawing fields. |
| R04 | [Square turns near connectors](review/bends.csv) | Fixed | Removed all seven candidate square connector bends. Checked the full board again after plotting. |
| R05 | [Acute and redundant routing](review/Corners.pdf) | Fixed | Inspected the 39 short legs and junctions on nominal copper and compared 1 µm grid unions, drill continuity and USB delay. All 1,706 paths resolve. See A06 and R19 for supplier tolerances. |
| R14 | [Oscillator margin](review/regions.csv) | Bench | The 30 pF pair allows about 3 pF stray at CL18. Confirm startup, drive and frequency across temperature. |
| R19 | [Module keepouts and owner fit](review/footprints.csv) | Supplier | Preserved ESP overhang and U401 owner-only assembly. Verify enclosure RF clearance, separate install and cold acquisition. |
| R20 | [Motion sensor stress](review/capacitors.csv) | Bench | C1301 and C1302 nearest barrels are 4.471 and 3.709 mm. Compare noise and bias before and after fastening and vibration. |
| S10 | [Display remnants and status](review/connector-pins.csv) | Bench | Kept J705 DNP and default pulls intact. Exercise D401 and the seven status indicators under GNSS load before pruning the display option. |
| D05 | [Drawing completeness](review/../qualification/Service.pdf) | Partial | Checked 536 destinations, 411 page references, 266 auxiliary values and 369 locator entries. Added mating and wire views. Verify the physical mating part, print readability and LED orientation. |
| D09 | [Reproducible release checks](review/../evidence/faults.csv) | Fixed | Clean packet check rejected all ten injected faults and re-scored P02. The local regression is repeatable. Hosted CI deployment remains separate. |
