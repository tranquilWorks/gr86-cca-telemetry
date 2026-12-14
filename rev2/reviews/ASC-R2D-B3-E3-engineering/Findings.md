# B3-E3 engineering review

All 49 P1 and 10 P2 items are included. Fixed means the specific software, geometry or documentation defect was corrected. Partial means work remains. Layout, Bench and Supplier identify the next dependency. See [engineering notes](Engineering.md) and the [acceptance register](review/findings.csv).

## P1

| ID | Finding | Status | Result and next step |
|---|---|---|---|
| A05 | [Stencil transfer and thermal lands](review/foil.csv) | Supplier | Calculated transfer ratios for all 933 openings. D1201 improves from 0.663 to 0.795 at 100 µm. Confirm volume on large lands by print inspection before choosing foil. |
| A06 | [Hole registration margin](review/rings.csv) | Supplier | 42 header drills retain 0.265 mm nominal ring and four slots retain 0.260 mm. Require tool compensation, finished-hole coupons and actual registration. |
| A07 | [Small process margins](review/../evidence/webs.csv) | Supplier | Checked 1,558 faces with nominal web at least 0.100 mm. Obtain the actual radial error budget and reject nonpositive residuals. |
| A08 | [Tool and rework clearance](review/tight-courtyards.csv) | Partial | Moved R931 and R1215. J706 gap grew to 0.1025 mm. R1214 to R1215 is now 0.090 mm. Check all 99 directed tight neighbors with actual nozzle and rework tools. |
| A09 | [Fit and retention](review/footprints.csv) | Supplier | Flagged missing native models. Require mated STEP, retaining force, cable bend, cutouts and mounting interference checks. |
| A12 | [Lot economics and supply](review/../forms/material.csv) | Supplier | 137 line solicitation with four lot sizes. Allocation, gross cost, yield and margin remain unconfirmed. |
| P04 | [Card evidence selection](review/../service/tools/test_manifest.py) | Fixed | Complete family inventories on both sides of the event, card and trace binding and a pre-marker lead above two seconds. Added five adversarial tests. Physical durability remains in FA16. |
| P05 | [Insufficient numerical guard](review/numeric.csv) | Partial | All 13,632 required rows passed again. Extended sweep found one coarse failure. Local refinement converged for ripple. Broader extreme voltages remain timestep-sensitive. |
| P06 | [Front and converter loading](review/input.csv) | Partial | Ran 120 nominal and stress combinations across two extra series resistances. Still need measured loss and simultaneous load feedback. |
| P07 | [Remote undervoltage detector](review/paths.csv) | Layout | U121.2 to U123.5 remains 97.476 mm. Relocate the detector and feedback cluster to the input capacitor. |
| P08 | [Fuse, diode and thermal headroom](review/load.csv) | Bench | Modeled fuse and diode dissipation across 36 operating points. Measure inrush, continuous heat and fuse clearing on the H2 loom. |
| P09 | [Transient protection coordination](review/connector-pins.csv) | Bench | Raw exposure at F1.3 remains. Establish the upstream fuse and source impedance before pulse testing the connector and downstream clamps. |
| P10 | [5 V hot loop](review/paths.csv) | Layout | SW to L121 remains 9.46 mm. Compact U121, L121, D121 and ceramics on one side and check SW overshoot and loop area. |
| P11 | [Shunt-assisted feedback](review/resolve.csv) | Bench | Retained the short front feedback route. Resolve the ripple discrepancy by simultaneous low-loading FB, SW and branch-current captures. |
| P12 | [Reservoir impedance assumptions](review/branch-E3.csv) | Partial | Widened reservoir paths. C131 and C136 positive path estimates fell to 16.565 and 20.141 mΩ. Measure the full AC path with both banks active. |
| P13 | [3.3 V regulator and distribution](review/capacitors.csv) | Partial | C152 return barrel distance is now 0.90 mm. Widened supply routing. Validate the far 3V3 rail during radio and card bursts. |
| P14 | [Isolation, bulk and discharge](review/nets.csv) | Partial | Shortened 3V3_ENABLE to 148.638 mm. Measure C206 discharge, switch sequencing and backfeed on interrupted restart. |
| P15 | [Combined power-good signal](review/coupling.csv) | Layout | PG remains shared and follows 3V3 for 10.619 mm. Separate driver test access and add isolating links before combining again. |
| P16 | [Key-off and backfeed](review/../First-article.md) | Bench | Check powered USB, sensor and data combinations after key-off. Bound settled battery draw and rail decay. |
| R01 | [Return planes](review/reference.csv) | Layout | Mapped gaps after refill. SD clock still has 3.124 mm off adjacent ground. Reserve one continuous plane and reroute crossings. |
| R02 | [Layer changes and stitching](review/transitions.csv) | Partial | 33 more ground vias. CAN2 SCK return at the target is 0.82 mm. MISO worst is 1.45 mm. Check remaining high-distance transitions. |
| R03 | [Clearance rules versus signal spacing](review/coupling.csv) | Partial | Added a repeatable parallel-run screen and regression limits. Final limits depend on the fabricator stack and edge rates. |
| R06 | [USB D+ and D−](review/paths.csv) | Partial | Added returns and matched local chamfers. Multiple data transitions remain. Simplify both routes together after stack confirmation. |
| R07 | [USB entry and host sensing](review/paths.csv) | Layout | D1201 and the long VBUS route still need a compact entry layout with a short shell return and connector-side sense divider. |
| R08 | [Expansion SPI coupling](review/parallel.csv) | Partial | SCK to INT longest segment is 14.987 mm at 0.290 mm. MOSI to INT narrowed to 0.283 mm. Measure both aggressors together. |
| R09 | [SD bus beside quiet nets](review/parallel.csv) | Partial | SD clock to DRDY gap increased to 0.435 mm. AIN0 still follows clock on In2. Check conversion noise during writes. |
| R10 | [Socket bypass and protection](review/paths.csv) | Partial | New socket feed reduced C803 to contact 4 from 21.36 to 7.711 mm and four changes to two. Move detect protection nearer pin 9. |
| R11 | [Persistent media recovery](review/../firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) | Bench | Reviewed retry paths. Preserve closed data and verify seated-card recovery for transient failures separately from permanent media faults. |
| R12 | [Vehicle CAN passivity](review/../forms/article.csv) | Bench | Preserved DNP termination and bias configuration. Prove silent CAN operation through boot, flashing, reset and power loss. |
| R13 | [Expansion CAN asymmetry](review/paths.csv) | Layout | Added a local protection return. D1001 paths remain 12.415 and 6.256 mm. Route both contacts through adjacent protection together. |
| R15 | [Shared 400 kHz I²C](review/rise.csv) | Bench | Calculated the 400 kHz capacitance budget. Measure both edges at the far ends and include fixture capacitance. |
| R16 | [Reset and straps](review/transitions.csv) | Partial | Added a reset return. Scope EN, raw reset and straps with fixture attached and removed. Do not populate C203 by default. |
| R17 | [GNSS quiet area](review/regions.csv) | Layout | Patch In1 coverage is 98.344 percent. Clear buried digital crossings from the patch projection and compare acquisition and carrier to noise. |
| R18 | [External antenna network](review/paths.csv) | Bench | Resolve the RF stack, matching and cable loss using a calibrated launch before changing L406. |
| S01 | [Oil input ESD path](review/Oil-entry.pdf) | Partial | Moved D501 behind J701. Each contact now has a 3.215 mm clamp branch with no layer changes. Check discharge current, residual voltage on the separate front route and the other ports. |
| S02 | [Fault and leakage coordination](review/efuse.csv) | Bench | Select leakage and surge limits together. Check adjacent inputs during one-port shorts and open returns. |
| S03 | [ADC reference and bypass placement](review/capacitors.csv) | Layout | C905 to U903 still spans 28.793 mm. Place bypass and reference caps against their pins and shorten the quiet routes. |
| S04 | [Precision, settling and contamination](review/analog.csv) | Bench | Computed resistor-only gain extremes and 6.085 ms nominal settling to 0.1 percent. Measure leakage, filter and multiplexing error. |
| S05 | [Shared excitation sense](review/branch-E3.csv) | Partial | R507.2 to J704.1 estimates 103.65 mΩ. Measure differential excitation at each remote port with the real return and harness. |
| S06 | [U1401 output filter and feedback](review/branch-E3.csv) | Layout | C1406 is still 51.543 mm from U1401.8. Put effective capacitance directly at the output pair and keep feedback Kelvin-connected. |
| S07 | [Sensor loop evidence](review/port.csv) | Partial | 384 new distributed RC trials passed with an assumed controller. Verify loop response by measurement with realistic source impedance. |
| S08 | [eFuse overvoltage and current limit](review/efuse.csv) | Partial | OV reset can require less than 5.034 V. A 37.4 kΩ trial raises both thresholds. Check the maximum allowed sensor voltage before selecting a divider. |
| S09 | [Hachi frequency input compatibility](review/frequency.csv) | Partial | The fitted divider can miss a 3.3 V high from 4.7 kΩ. Tested an alternate divider on paper. Confirm Hachi drive, fault and leakage limits. |
| D02 | [Probe loop and net identity](review/probes.csv) | Partial | Mapped 40 test pads and 15 component contacts with return candidates. Dedicated local pairs need board space and access review. |
| D03 | [Version selection](review/../README.md) | Fixed | Published one E3 start page with revision, CAD, firmware, CAM, hashes, issue list and order hold. Prior packets remain archived. |
| D04 | [Voltage terminology](review/../Engineering.md) | Partial | Separated battery, local nodes, allowed interruption and logging recovery. Product restart time and data-gap limits await acceptance. |
| D06 | [Manufacturing acceptance](review/../Manufacturing.md) | Supplier | Added RFQ and inspection requirements. Obtain signed process tolerances and agreed editions and class. |
| D07 | [Vehicle environment](review/../Engineering.md) | Bench | Outlined mounting, cold/hot, RF, vibration, power and data tests. Final severity depends on installation. |
| D08 | [Configuration and fixture coverage](review/rebuild.json) | Partial | Rebuilt profile 6 harness 2 from pinned source. All four images matched. Exercise real GPIO, sensor calibration and fixture interlocks. |

## P2

| ID | Finding | Status | Result and next step |
|---|---|---|---|
| A10 | [Panel and two-sided process](review/placements.csv) | Supplier | Issued the two-face placement register. Approve panel rails, real fiducials, process order and retention of underside parts. |
| A11 | [Inconsistent capacitor descriptions](review/purchasing.csv) | Partial | Normalized the three exact order ratings in purchasing. Mixed voltage labels remain in native part values. Keep exact MPNs locked. |
| R04 | [Square turns near connectors](review/bends.csv) | Fixed | Removed all seven candidate square connector bends. Checked the full board again after plotting. |
| R05 | [Acute and redundant routing](review/vertices.csv) | Partial | Eliminated all 81 flagged two-arm bends. Inspect the 41 short, overlapping or junction candidates separately. |
| R14 | [Oscillator margin](review/regions.csv) | Bench | The 30 pF pair allows about 3 pF stray at CL18. Confirm startup, drive and frequency across temperature. |
| R19 | [Module keepouts and owner fit](review/footprints.csv) | Supplier | Preserved ESP overhang and U401 owner-only assembly. Verify enclosure RF clearance, separate install and cold acquisition. |
| R20 | [Motion sensor stress](review/capacitors.csv) | Bench | C1301 and C1302 nearest barrels are 4.471 and 3.709 mm. Compare noise and bias before and after fastening and vibration. |
| S10 | [Display remnants and status](review/connector-pins.csv) | Bench | Kept J705 DNP and default pulls intact. Exercise D401 and the seven status indicators under GNSS load before pruning the display option. |
| D05 | [Drawing completeness](review/Locator.pdf) | Partial | Generated top and mirrored bottom locators and a contact register. Keyed wire views require the actual mating harness drawings. |
| D09 | [Reproducible release checks](review/../tools/review_check.py) | Partial | Added regression checks for routing, coupling, web, evidence, power studies and build identity. Actual machine transforms and impedance still require external evidence. |
