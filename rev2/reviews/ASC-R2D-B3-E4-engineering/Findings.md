# B3-E4 engineering review

All 49 P1 and 10 P2 items are included. Fixed means the specific software, geometry or documentation defect was corrected. Partial means work remains. Layout, Bench and Supplier identify the next dependency. See [engineering notes](Engineering.md) and the [acceptance register](review/findings.csv).

## P1

| ID | Finding | Status | Result and next step |
|---|---|---|---|
| A05 | [Stencil transfer and thermal lands](review/foil.csv) | Supplier | Calculated transfer ratios for all 933 openings. D1201 improves from 0.663 to 0.795 at 100 µm. Confirm volume on large lands by print inspection before choosing foil. |
| A06 | [Hole registration margin](review/rings.csv) | Supplier | 42 header drills retain 0.265 mm nominal ring and four slots retain 0.260 mm. Require tool compensation, finished-hole coupons and actual registration. |
| A07 | [Small process margins](review/../evidence/webs.csv) | Supplier | Checked 1,560 faces with nominal web at least 0.100 mm. Obtain the actual radial error budget and reject nonpositive residuals. |
| A08 | [Tool and rework clearance](review/tight-courtyards.csv) | Partial | 104 directed close neighbors versus 99 previously. Nine new entries on the rear have gaps of 0.11 mm or more. Minimum still 0.03 mm. Check actual nozzles and rework access. |
| A09 | [Fit and retention](review/footprints.csv) | Supplier | Flagged missing native models. Require mated STEP, retaining force, cable bend, cutouts and mounting interference checks. |
| A12 | [Lot economics and supply](review/../forms/material.csv) | Supplier | 137 line solicitation with four lot sizes. Allocation, gross cost, yield and margin remain unconfirmed. |
| P04 | [Card evidence selection](review/../service/tools/test_manifest.py) | Fixed | Complete family inventories on both sides of the event, card and trace binding and a pre-marker lead above two seconds. Added five adversarial tests. Physical durability remains in FA16. |
| P05 | [Insufficient numerical guard](review/cycle-minima.csv) | Partial | All required runs reproduced. Seven additional misses in 105 timing trials. At 0.625 and 0.8 ns the independent counter found 22 cycles below guard in each 1 µs offset run. Confirm on hardware. |
| P06 | [Front and converter loading](review/input.csv) | Partial | Ran 120 nominal and stress combinations across two extra series resistances. Still need measured loss and simultaneous load feedback. |
| P07 | [Remote undervoltage detector](review/Changes.pdf) | Partial | Moved the detector to the rear. VIN fell to 37.186 mm and release to 28.074 mm. Local R132 path grew to 10.254 mm. Verify sense offsets, return noise and delay before accepting. |
| P08 | [Fuse, diode and thermal headroom](review/load.csv) | Bench | Modeled fuse and diode dissipation across 36 operating points. Measure inrush, continuous heat and fuse clearing on the H2 loom. |
| P09 | [Transient protection coordination](review/connector-pins.csv) | Bench | Raw exposure at F1.3 remains. Establish the upstream fuse and source impedance before pulse testing the connector and downstream clamps. |
| P10 | [5 V hot loop](review/delta.csv) | Partial | Shortened SW copper from 17.278 to 13.988 mm. Pin 8 to L121 is 8.056 mm. One SW via and rear D121 remain. Measure overshoot, loop emission and thermal rise. |
| P11 | [Shunt-assisted feedback](review/resolve.csv) | Bench | Retained the short front feedback route. Resolve the ripple discrepancy by simultaneous low-loading FB, SW and branch-current captures. |
| P12 | [Reservoir impedance assumptions](review/branch-E4.csv) | Partial | Widened reservoir paths. C131 and C136 positive path estimates fell to 16.565 and 20.141 mΩ. Measure the full AC path with both banks active. |
| P13 | [3.3 V regulator and distribution](review/capacitors.csv) | Partial | C152 return barrel distance is now 0.90 mm. Widened supply routing. Validate the far 3V3 rail during radio and card bursts. |
| P14 | [Isolation, bulk and discharge](review/nets.csv) | Partial | Shortened 3V3_ENABLE to 148.638 mm. Measure C206 discharge, switch sequencing and backfeed on interrupted restart. |
| P15 | [Combined power-good signal](review/coupling.csv) | Partial | Widened the gap to 3V3 from 0.152 to 0.406 mm over 10.619 mm. Drivers still share PG. Provide separate pickups and isolation for independent rail fault tests. |
| P16 | [Key-off and backfeed](review/../First-article.md) | Bench | Check powered USB, sensor and data combinations after key-off. Bound settled battery draw and rail decay. |
| R01 | [Return planes](review/reference.csv) | Partial | Rerouted two LEDs. Outer SD_CLK lacking adjacent ground fell from 3.124 to 1.352 mm. Inner gaps remain. Check return continuity against the proposed stack. |
| R02 | [Layer changes and stitching](review/transitions.csv) | Partial | CAN2 SCK returns are 0.820 and 1.151 mm away. MISO worst is 1.45 mm. Check remaining high-distance transitions. |
| R03 | [Clearance rules versus signal spacing](review/coupling.csv) | Partial | Added a repeatable parallel-run screen and regression limits. Final limits depend on the fabricator stack and edge rates. |
| R06 | [USB D+ and D−](review/paths.csv) | Partial | Added returns and matched local chamfers. Multiple data transitions remain. Simplify both routes together after stack confirmation. |
| R07 | [USB entry and host sensing](review/usb-trial.csv) | Layout | Moving C1203 separately gave 20 placement options. Eight of nine direct rear connections hit obstacles in the trial. Reroute the supply and USB pair together and verify shell return, bounce and unpowered injection. |
| R08 | [Expansion SPI coupling](review/parallel.csv) | Partial | SCK to INT longest segment is 14.987 mm at 0.290 mm. MOSI to INT narrowed to 0.283 mm. Measure both aggressors together. |
| R09 | [SD bus beside quiet nets](review/parallel.csv) | Partial | SD clock to DRDY gap increased to 0.435 mm. AIN0 still follows clock on In2. Check conversion noise during writes. |
| R10 | [Socket bypass and protection](review/paths.csv) | Partial | New socket feed reduced C803 to contact 4 from 21.36 to 7.711 mm and four changes to two. Move detect protection nearer pin 9. |
| R11 | [Persistent media recovery](review/../firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) | Bench | Reviewed retry paths. Preserve closed data and verify seated-card recovery for transient failures separately from permanent media faults. |
| R12 | [Vehicle CAN passivity](review/../forms/article.csv) | Bench | Preserved DNP termination and bias configuration. Prove silent CAN operation through boot, flashing, reset and power loss. |
| R13 | [Expansion CAN asymmetry](review/Changes.pdf) | Partial | Both paths now use front and back with one transition each. D1001 branches are 4.392 and 3.292 mm. Mismatch increased to 1.545 mm. Confirm clamp response and margins on the GJP loom. |
| R15 | [Shared 400 kHz I²C](review/rise.csv) | Bench | Calculated the 400 kHz capacitance budget. Measure both edges at the far ends and include fixture capacitance. |
| R16 | [Reset and straps](review/transitions.csv) | Partial | Added a reset return. Scope EN, raw reset and straps with fixture attached and removed. Do not populate C203 by default. |
| R17 | [GNSS quiet area](review/regions.csv) | Partial | Moved CAN1_STB outside the patch. In1 ground is 98.344 percent. USB, 3V3 and enable still cross In2. Compare acquisition and PPS with active traffic. |
| R18 | [External antenna network](review/paths.csv) | Bench | Resolve the RF stack, matching and cable loss using a calibrated launch before changing L406. |
| S01 | [Oil input ESD path](review/Oil-entry.pdf) | Partial | Moved D501 behind J701. Each contact now has a 3.215 mm clamp branch with no layer changes. Check discharge current, residual voltage on the separate front route and the other ports. |
| S02 | [Fault and leakage coordination](review/efuse.csv) | Bench | Select leakage and surge limits together. Check adjacent inputs during one-port shorts and open returns. |
| S03 | [ADC reference and bypass placement](review/capacitors.csv) | Partial | Reduced C905 to U903.8 from 28.793 to 3.517 mm. Review C523 and C901 and measure ADC reference noise, channel settling and ground coupling. |
| S04 | [Precision, settling and contamination](review/analog.csv) | Bench | Computed resistor-only gain extremes and 6.085 ms nominal settling to 0.1 percent. Measure leakage, filter and multiplexing error. |
| S05 | [Shared excitation sense](review/branch-E4.csv) | Partial | R507.2 to J704.1 estimates 103.65 mΩ. Measure differential excitation at each remote port with the real return and harness. |
| S06 | [U1401 output filter and feedback](review/branch-E4.csv) | Partial | Moved C1406 behind the converter. Its pin 8 path is 6.118 mm and 3.332 mΩ. Check the other capacitors, biased capacitance and feedback with load steps. |
| S07 | [Sensor loop evidence](review/port.csv) | Partial | All 384 E4 distributed RC trials stayed within 4.923514–5.087285 V using assumed control gains. Measure source interaction and closed-loop response. |
| S08 | [eFuse overvoltage and current limit](review/efuse.csv) | Partial | OV reset can require less than 5.034 V. A 37.4 kΩ trial raises both thresholds. Check the maximum allowed sensor voltage before selecting a divider. |
| S09 | [Hachi frequency input compatibility](review/frequency.csv) | Partial | The fitted divider can miss a 3.3 V high from 4.7 kΩ. Tested an alternate divider on paper. Confirm Hachi drive, fault and leakage limits. |
| D02 | [Probe loop and net identity](review/probes.csv) | Partial | Mapped 40 test pads and 15 component contacts with return candidates. Dedicated local pairs need board space and access review. |
| D03 | [Version selection](review/../README.md) | Fixed | Published one E4 start page with revision, CAD, firmware, CAM, hashes, issue list and order hold. Prior packets remain archived. |
| D04 | [Voltage terminology](review/../Engineering.md) | Partial | Separated battery, local nodes, allowed interruption and logging recovery. Product restart time and data-gap limits await acceptance. |
| D06 | [Manufacturing acceptance](review/../Manufacturing.md) | Supplier | Added RFQ and inspection requirements. Obtain signed process tolerances and agreed editions and class. |
| D07 | [Vehicle environment](review/../Engineering.md) | Bench | Outlined mounting, cold/hot, RF, vibration, power and data tests. Final severity depends on installation. |
| D08 | [Configuration and fixture coverage](review/rebuild.json) | Partial | Rebuilt profile 6 harness 2 from pinned source. All four images matched. Exercise real GPIO, sensor calibration and fixture interlocks. |

## P2

| ID | Finding | Status | Result and next step |
|---|---|---|---|
| A10 | [Panel and two-sided process](review/placements.csv) | Supplier | Issued the two-face placement register. Approve panel rails, real fiducials, process order and retention of underside parts. |
| A11 | [Inconsistent capacitor descriptions](review/purchasing.csv) | Fixed | Corrected 18 native voltage labels. All 320 per-reference parts, footprints and codes match the control after that correction. Recheck feeder imports during supplier review. |
| R04 | [Square turns near connectors](review/bends.csv) | Fixed | Removed all seven candidate square connector bends. Checked the full board again after plotting. |
| R05 | [Acute and redundant routing](review/vertices.csv) | Partial | Eliminated all 81 flagged two-arm bends. Inspect the 41 short, overlapping or junction candidates separately. |
| R14 | [Oscillator margin](review/regions.csv) | Bench | The 30 pF pair allows about 3 pF stray at CL18. Confirm startup, drive and frequency across temperature. |
| R19 | [Module keepouts and owner fit](review/footprints.csv) | Supplier | Preserved ESP overhang and U401 owner-only assembly. Verify enclosure RF clearance, separate install and cold acquisition. |
| R20 | [Motion sensor stress](review/capacitors.csv) | Bench | C1301 and C1302 nearest barrels are 4.471 and 3.709 mm. Compare noise and bias before and after fastening and vibration. |
| S10 | [Display remnants and status](review/connector-pins.csv) | Bench | Kept J705 DNP and default pulls intact. Exercise D401 and the seven status indicators under GNSS load before pruning the display option. |
| D05 | [Drawing completeness](review/Locator.pdf) | Partial | Generated top and mirrored bottom locators and a contact register. Keyed wire views require the actual mating harness drawings. |
| D09 | [Reproducible release checks](review/../evidence/faults.csv) | Partial | Added a repeatable packet check and rejected all ten injected input faults. Real machine transforms, impedance coupons and deployment in CI remain open. |
