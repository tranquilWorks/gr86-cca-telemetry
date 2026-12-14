# Review inventory

[Disposition](README.md) · [Workbook](Review.xlsx) · [Board atlas](Board-atlas.pdf) · [Measurement definitions and references](Methods.md)

Each entry gives a location, evidence, proposed change and a way to close it. P0 applies at the identified gate. P1 needs a design or qualification decision. P2 covers refinement. The lead column suggests a discipline. All actions are proposals.

## Start with these eight

| ID | Gate | Decision |
|---|---|---|
| [A01](#a01) | Before article | Open bores in wet solder |
| [A02](#a02) | Before assembly | Cropped factory prints |
| [A03](#a03) | Before purchase | First article material gates |
| [A04](#a04) | Before assembly | Placement origins and facing |
| [D01](#d01) | Before production | Release evidence |
| [P01](#p01) | Before production | Brownout cycling at battery input |
| [P02](#p02) | Before accepting FA26 | Two switching verdicts disagree |
| [P03](#p03) | Before accepting crank results | Invalid startup can pass |

[Assembly and purchasing](#group-a) · [Power and test integrity](#group-p) · [Routing and interfaces](#group-r) · [Sensors and application](#group-s) · [Documentation and qualification](#group-d)

<a id="group-a"></a>

## Assembly and purchasing

<a id="a01"></a>

### A01 · Open bores in wet solder

**P0** · Measured · Layout + CM · E1 04, 05

Seven 0.30 mm drills intersect both mask and paste. U121.8 and C125.2 each expose 60.56% of the bore, R153.2 exposes all of it. R161.2, R163.2, C155.2 and C157.1 also intersect. Tenting settings do not restore a closed opening in these films.

- **Proposed change** — Move the vias onto short, wide dogbones outside the solderable land and the fabricator’s registered mask web. Keep the U121 switch loop compact. For unavoidable holes obtain an explicit filled, planarized, copper-capped process and revised quote.
- **Close when verified** — Replot both masks and pastes, intersect finished bores including registration tolerance, require zero unapproved overlap. Review SPI and section or X-ray the first joints.

*Evidence and reference keys* · overlap · stencil · FAB

<a id="a02"></a>

### A02 · Cropped factory prints

**P0** · Measured · Documentation · E1 02, 04, 05, 17

Both A4 assembly plots use the absolute origin at an edge. Twelve front and six rear fitted anchors fall outside. C206 text starts at 600.68 pt, J1201 at 615.28 pt and U153 at 609.62 pt on a 595.296 pt page. The CPL coordinates themselves reconcile.

- **Proposed change** — Fit the entire outline and protruding hardware to sheets with margins. Mirror the rear once, mark view direction, print designators only with leaders for dense groups, add key, polarity and DNP overlays. Leave the manufacturing origin unchanged.
- **Close when verified** — Rasterize the actual release PDFs. Assert bounds for all outlines, fitted anchors and text extents. Review a 1:1 detail for each dense area, with all 315 factory references and U401 identifiable.

*Evidence and reference keys* · assembly-pages · placements · factory/drawings

<a id="a03"></a>

### A03 · First article material gates

**P0** · Open · Purchasing · E1 03, 04, 19

The archived exceptions call for H-grade U101, R1404, R125 and R122/R123. U101 and R1404 show zero in the snapshot. C136889 is a candidate for R125. Catalog mappings alone do not reserve stock.

- **Proposed change** — Buy or consign the exact HMS8 grade, the 14.3 Ω 10 ppm part, the 1206 10 kΩ part and the precision feedback pair against written confirmation. If a ratio changes, rerun voltage and temperature limits before changing the BOM.
- **Close when verified** — Obtain exact manufacturer, suffix, traceability, quantity with feeder loss, minimum buy, price and expiry. Reconcile all seven uncoded lines through the assembler.

*Evidence and reference keys* · parts · sourcing-exceptions.csv · PREC

<a id="a04"></a>

### A04 · Placement origins and facing

**P0** · Measured · CAD + CM · E1 02, 06, 07, 09, 13, 17

All 315 positions, sides, angles and contact datums match native CAD. Eleven anchors are over 0.5 mm from the center of the pad-center bounds. Eight are through-hole including F1 and J701–704. U201, J1201 and Q101 differ by 3.620, 1.303 and 1.053 mm. This screen cannot locate a pick nozzle.

- **Proposed change** — Split the eight through-hole operations from SMT in the process traveler. Get the CM’s component-library origins and rotation zero. Keep J1201 in the mixed process. Validate U201 antenna direction, Q101 tab, diodes and polarized cans on both sides.
- **Close when verified** — Approve a transformed pick preview against pads and pin 1 on an asymmetric sample on each side. Check header keying and USB shell solder separately. No automatic centroid shifts.

*Evidence and reference keys* · placements · footprints · PNP

<a id="a05"></a>

### A05 · Stencil transfer and thermal lands

**P1** · Measured · CM · E1 03, 04, 05, 06, 10, 17, 19

All 923 paste islands map to fitted pads. The three D1201 openings each give area ratio 0.663 on a hypothetical 120 µm foil. U121 tab paste covers 5.422 of 9.214 mm² exposed, U151 covers 3.590 of 5.683 mm². Using total copper as denominator changes the answer.

- **Proposed change** — Have the assembler optimize actual foil, wall finish and paste. Trial a local 100 µm step for D1201 if necessary, with ratio about 0.80. Check windowing and via treatment on U201, U501, U1401, U152 and U153 against their own drawings.
- **Close when verified** — Record stencil thickness and measured transfer by pad. Approve exposed-pad void distribution, fillets and shorts against package-specific criteria and selected workmanship class.

*Evidence and reference keys* · stencil · log/assembly · STENCIL

<a id="a06"></a>

### A06 · Hole registration margin

**P1** · Measured · Fabrication · E1 02, 06, 07, 17

42 header holes use 1.02 mm drills with nominal ring 0.265 mm, only 0.011 above the project rule. Four USB slots have 0.26 mm nominal ring. The 66 smallest 0.20 mm via bores give a 1.67/0.20 geometry ratio of 8.35 before tool compensation.

- **Proposed change** — Set finished hole and slot limits from maximum tails and plating. Ask the shop for drill, capture and annular budgets for two-ounce outer foil. Increase capture diameter where needed. Get written consent for small drills or consolidate to 0.30 mm when clearances allow.
- **Close when verified** — Approve compensated drill table, plated-slot process, section coupons, connector insertion and retention. Do not treat the nominal rule margin as a registration allowance.

*Evidence and reference keys* · drilling · fabrication-dimensions.md · FAB

<a id="a07"></a>

### A07 · Small process margins

**P1** · Measured · Layout + CM · E1 07, 14, 17

The UART0_RX bore at 71.000, 4.790 is only 0.0347 mm from the J201.4 mask opening. Its annulus overlaps the same-net land. There is no paste here. The smallest gap between distinct mask islands is 0.200 mm. Same-net proximity can escape foreign-copper rules.

- **Proposed change** — Move the UART via away from the probe land. Use the fixture vendor’s contact keepout for same-net features too. Agree on mask registration, dam width and any ganged openings before changing expansion globally.
- **Close when verified** — Overlay returned masks with drill tolerances. Check contact planarity and repeated pogo engagements. Keep the seven open bores in A01 separate.

*Evidence and reference keys* · overlap · GR86_Rev1.kicad_dru · FAB

<a id="a08"></a>

### A08 · Tool and rework clearance

**P1** · Measured · Mechanical · E1 02, 05, 10, 13, 14, 17

92 fitted references have a nearest same-side courtyard under 0.25 mm away. These are directed rows. C931/R931 are 0.010 mm apart, J706/R1215 0.020, R513/U502 and D102/R108 0.030, C801/U801 0.0375. Expanded courtyard DRC is clean.

- **Proposed change** — Recover clearance beside the harness, shields and large hot parts first. Rotate passives away from header solder operations and give the iron and nozzle access. Keep low-inductance bypass placement where the actual tool fits.
- **Close when verified** — Review body maxima, tolerance, nozzle, selective-solder pallet and rework sweep with the assembler. Do not equate courtyard distance with body spacing.

*Evidence and reference keys* · tight-courtyards · IPC

<a id="a09"></a>

### A09 · Fit and retention

**P1** · Open · Mechanical · E1 02, 04, 05, 06, 09, 10, 13, 17

28 fitted footprints have no native 3D model entry, including J1201, J801 and J701–704. The factory STEP describes seven power envelopes. The board has six 4.4 mm mounting bores. PCB-only views cannot validate cutouts.

- **Proposed change** — Build a manufacturing assembly with keyed plugs, cable bend and latch sweeps, card insertion and eject, Type-C plug, U.FL cable, antenna overhang, rear C131/C507 and standoffs. Support harness forces at the enclosure. Keep strain away from MLCCs and U1301.
- **Close when verified** — Check max and min PCB thickness, body and solder heights, screw heads and washer sweeps. Dry fit FA19, then repeat vibration and connector cycles while logging.

*Evidence and reference keys* · footprints · drilling · MECH

<a id="a10"></a>

### A10 · Panel and two-sided process

**P2** · Open · CM · E1 02, 05, 06, 09

130 factory placements on top and 185 below plus the owner-installed GNSS. No dedicated board fiducial footprint was found. The free circular markers are silk. Panel fiducials may be supplied by the CM.

- **Proposed change** — Agree panel rails, asymmetric fiducials per process face, tooling, support, breakout and reflow order. Keep tabs off antenna and connector edges. Check second-pass retention for C131, C507, L151 and the module.
- **Close when verified** — Approve panel drawing, both side recipes, warpage, first-off optics and retention. Confirm U401 stays out of factory paste and CPL.

*Evidence and reference keys* · footprints · stencil · IPC

<a id="a11"></a>

### A11 · Inconsistent capacitor descriptions

**P2** · Measured · CAD + purchasing · E1 04, 05, 06, 09, 13, 14, 19

GCM188R71H104KA57D and GCM188R71H224KA64D appear as 16 and 50 V. MCAST32MSB7226KPNA01 appears as 10 and 25 V. Exact ordered ratings are 50, 50 and 25 V respectively. Divergent text can weaken alternates.

- **Proposed change** — Separate minimum circuit requirement, rated voltage and schematic purpose. Derive the standardized purchasing description from the exact MPN. Track the same MPN across multiple approved footprints. Preserve leading zeros on Molex and fuse identifiers.
- **Close when verified** — Compare all references again as strings across XML, quote, BOM, CPL and feeder import. Block alternate dielectric, rating or DC bias changes without review.

*Evidence and reference keys* · parts · CAPS

<a id="a12"></a>

### A12 · Lot economics and supply

**P1** · Open · Purchasing · E1 01, 04

The snapshot shows 109 of 134 lines covering nominal 25, five short and 20 unknown before feeder loss. Historical $153.11 per unit drops to $142.3606 under one U121 consignment scenario or about $132.22 pooled at 50. At $150 the first option leaves $7.64 before omitted costs.

- **Proposed change** — Request true landed quotes for article, pilot and two 25-unit lots including PCB, stencil, feeder attrition, precision resistors, programming, owner work, test, enclosure and freight. Cost a separate display-free layout and common stock passives after matching electrical requirements.
- **Close when verified** — Show margin against the actual selling price and warranty target. Net availability, margin and yield must use dated quotes. Keep the prototype economics separate.

*Evidence and reference keys* · parts · cost-scenarios.csv · FA35

<a id="group-p"></a>

## Power and test integrity

<a id="p01"></a>

### P01 · Brownout cycling at battery input

**P0** · Reproduced · Power · E1 03, 04, 05

Only 20 of 24 issued returns are clean. All 24 eventually regulate. The 8.260 V shelf with 0.25 Ω loop and 0.99 A output produces 115 stress or 61 R135 +1% U121 enable edges at 1.25 µs. Historical front sweep has 22 failures of 58. These count converter transitions, not ESP resets.

- **Proposed change** — Prototype the separate upstream re-arm threshold and local U123 dropout memory, with defined key-off clearing, default inhibit on loss of bias, hysteresis larger than measured load release and a qualified re-arm dwell. Do not freeze 10.832–11.217 V as a product requirement or just lower R135.
- **Close when verified** — Bracket both directions across the failing band and full input range with cold and hot losses, slow ramps, fast dips and real H2 loads. Require no repeated switching, at most one permitted clean reboot, automatic new records and preserved previous logs.

*Evidence and reference keys* · replay · power-decision.md · FA16/23/24/30

<a id="p02"></a>

### P02 · Two switching verdicts disagree

**P0** · Reproduced · Model + test · E1 04

The native pass expression uses maximum window-mean frequency. FA26 tests the shortest settled period. Timing line 205 hot at 16 V and 0.99 A averages 544.894 kHz loaded yet contains a 915 ns period. Two dense simulated captures fail the issued FA26 reducer, including 911.25 ns at 0.625 ns step.

- **Proposed change** — Use one predeclared CCM definition, thresholds and valid windows for model and bench, and report actual SW edges alongside commanded pulses. Test every eligible interval. Review short cycles with TI. Sweep R121, L121 and the ripple network together if the criterion holds.
- **Close when verified** — Run the saved rejection fixtures, then demand passing replacements across CCM windows with uncertainty, including ripple, pulse timing, transient and thermal regressions. Separate pulse skipping and current limit explicitly.

*Evidence and reference keys* · timing-check · witness · FA26 · BUCK

<a id="p03"></a>

### P03 · Invalid startup can pass

**P0** · Reproduced · Test · E1 04, 06, 13

The issued analyzer accepts ESP_EN 100 ms early, sustained 2.80 V without reset and a 5 ms mount. An isolated reviewer patch catches those. Both versions still accept 4.65 V or 5.90 V at TP122 for 35 ms with PG high after reset and zero socket supply spanning the claimed mount.

- **Proposed change** — Check regulated intervals from measured PG assertion with justified settling time, voltage bounds and uncertainty. Require valid socket supply and a physically possible boot, discharge, contact, mount and header sequence. Reject inconsistent chronology before computing success.
- **Close when verified** — Make each mutation a negative regression against the distributed station ZIP, check valid reboot and continuous cases, then correlate pin timestamps with firmware events.

*Evidence and reference keys* · analyzer · log/station · FA16/23/24

<a id="p04"></a>

### P04 · Card evidence selection

**P1** · Reproduced · Test + firmware · E1 06, 13

Supplying a fourth corrupt GR1 family or an extra family carrying the witness still returns accepted for the three selected files. The original marker leads the dip by 50 ms, shorter than the 100 ms batch and 1 s sync intervals.

- **Proposed change** — Capture a before and after directory manifest. Bind serial, binary, clock sync, lineages and all segments to one trial. Fail unexplained new sessions and duplicate tokens. Require a durable pre-marker. Allow only the defined interrupted tail.
- **Close when verified** — Exercise missing, duplicate, reordered, torn, zero-byte, swapped-card and stale families and a long enough post-marker stream. Verify no reinsertion, phone or second key operation.

*Evidence and reference keys* · analyzer · station/tools/crank_capture.py · FA16/27

<a id="p05"></a>

### P05 · Insufficient numerical guard

**P1** · Reproduced · Model · E1 04

Released minimum 4.900522 V at UVLO 736 hot leaves 0.522 mV against the 4.90 V floor. Repeats give 4.925652, 4.925383 and 4.926109 V as step shrinks. The upper aggregate extreme is 5.094313 V. Different switching phases change minima.

- **Proposed change** — Align events to physical load edges, sweep relative switching phase, refine the local timestep until both extrema converge and retain the least favorable converged result. Add component, probe and model-error budgets separately.
- **Close when verified** — Record voltage envelopes versus phase, solver and step. Require entire guarded interval inside 4.90–5.10 V while regulating. Explicitly include the row 238 unload and both reservoir impedances.

*Evidence and reference keys* · timing-check · verification-index.json · FA26

<a id="p06"></a>

### P06 · Front and converter loading

**P1** · Model limit · Power · E1 03, 04, 05

The front deck uses 300 µF, assumed 80% conversion, fixed 78 mΩ fuse and behavioral control. The Rq101 term is 0.075 × 3.34 Ω plus a modeled FET. R101 in keycycle.cir is 11.374 kΩ against 12.1 kΩ fitted. Five coupled cases play back VIN one way.

- **Proposed change** — Bind nominal and stress values separately with provenance. Replace overlapping FET terms with measured VGS and temperature curves. Feed instantaneous input current back to the harness and include the actual switching, boot and reservoir demand at 8.260 V and neighboring plateaus.
- **Close when verified** — Check current, local VIN, EN, PG, reset and rail residuals against synchronized hardware at hold, startup and return. Use held-out captures for validation.

*Evidence and reference keys* · front/full_input.py · keycycle.cir · tools/coupled.py · FET

<a id="p07"></a>

### P07 · Remote undervoltage detector

**P1** · Measured · Layout · E1 03, 04

U123 at 80.0,82.3 is far from U121 at 47.0,26.5. U121.2 to U123.5 is about 97.48 mm through six changes. OUTA to R125 is 84.88 mm with four. The 1.5 MΩ positive feedback and sense filter sit by sensor plugs.

- **Proposed change** — Move U123, C133–135 and R132–135 next to the U121 input ceramic. Kelvin-sense local converter VIN and local ground away from SW. Place R125/R126 and C132 at EN. Keep the upstream battery monitor a distinct circuit.
- **Close when verified** — Measure both ends of VIN, local return, INA and OUTA together. Bound noise, ground offset, humidity leakage, delay and threshold spread against hysteresis on both slopes.

*Evidence and reference keys* · paths · nets · UV

<a id="p08"></a>

### P08 · Fuse, diode and thermal headroom

**P1** · Screen · Power · E1 03, 04

The 1 A F101 is upstream of the 1 A rated U121. At the 0.99 A output stress, one archived active state gives 0.721 A battery current and 0.758 V D101 drop, about 0.55 W there. Output current alone cannot size F101.

- **Proposed change** — Build an input current and temperature budget at actual minimum voltage, hot loss, maximum simultaneous SD, radio, GNSS and port demand. Check fuse time-current and I²t against startup, shorts and the upstream loom fuse. Consider a lower-loss qualified reverse stage only after surge review.
- **Close when verified** — Record dwell and pulse currents, diode and switch case temperature and trip selectivity in the final box. Preserve cable protection and headroom through tolerance. No automatic fuse upsize.

*Evidence and reference keys* · modeled-drops.csv · FUSE · BUCK · FA04/22

<a id="p09"></a>

### P09 · Transient protection coordination

**P1** · Open · Power + EMC · E1 02, 03, 21

D105 is after D101, D103 on PROTECTED_12V and D102 on the resistor-fed controller. F1101.1 is still raw ahead of F101. U101, Q101 and TVS nameplate voltages alone do not establish clamping or safe dissipation.

- **Proposed change** — Map every raw and protected stub, shorten entry and surge return, size upstream fuse and clamp energy against the selected source impedance. Check U101 bias and SHDN injection, gate clamp, Q101 linear SOA, D101 reverse stress and resistor pulse energy.
- **Close when verified** — At a qualified isolated bench log terminal residuals, clamp current, gate stress, energy and temperatures through selected reverse, jump, load dump and supply pulses. Verify no unsafe output or damage and post-event recovery.

*Evidence and reference keys* · lands · unfitted · INPUT · AUTO

<a id="p10"></a>

### P10 · 5 V hot loop

**P1** · Screen · Layout · E1 04

C123 is 2.15 mm from VIN by track, C122 about 4.49 mm through a via. U121.8 to L121.1 spans 9.46 mm including lands. D121 is underside, SW copper totals 18.20 mm and one SW bore cuts paste. The short front-only FB net is worth keeping.

- **Proposed change** — Rotate L121 toward pin 8, keep C124 across BST and SW, place the effective high-frequency input capacitance directly across VIN and power ground. Move D121 beside SW and return if feasible. Keep R124/C125/C126 injection separate from the power path.
- **Close when verified** — Compare loop area, switch overshoot, FB injection and near-field emission before and after. Confirm the high-frequency ceramic still meets biased capacitance guidance and thermal pad conduction.

*Evidence and reference keys* · paths · overlap · BUCK

<a id="p11"></a>

### P11 · Shunt-assisted feedback

**P1** · Model limit · Power · E1 04

R122/R123 and U122 establish a nonstandard offset path. The native screen requires ≥120 µA shunt current. The 7–8 ms complete-cycle sample has a minimum positive-current FB excursion near 13.27 mV across all rows. That leaves little instrument allowance at the 12 mV floor.

- **Proposed change** — Recalculate shunt current, initial knee, dynamic impedance and leakage with temperature. Sweep R124/C125/C126 for the TI typical 20 mV target and 12 mV minimum. Keep the shunt return quiet and accessible.
- **Close when verified** — Check cold, hot and minimum VIN start, settled per-cycle ripple and DC error with a low-C probe. Use the actual per-cycle minimum minus twice the FB uncertainty.

*Evidence and reference keys* · cycle-screen · board/driver/model.py · SHUNT · BUCK

<a id="p12"></a>

### P12 · Reservoir impedance assumptions

**P1** · Model limit · Power · E1 04, 10

Archived 100 °C C131 path estimates give 26.482 + 11.119 mΩ plus R131 33 mΩ before ESR. C507 estimates give 84.565 + 9.208 mΩ. These screens warrant rechecking the 40 and 75 mΩ low cases. A single path and local mesh cannot bound all parallel paths.

- **Proposed change** — Separate ESR, forward copper, return, R131, vias and ESL in the netlist. Extract the full mesh, measure the fitted branch over frequency and preserve C131_RETURN through R131. Move reservoirs or widen feeds if actual impedance is excessive.
- **Close when verified** — Validate with four-wire and impedance measurements, unloaded and precharged steps, phase extremes and cold ESR. Check no fixture return shorts the damping resistor.

*Evidence and reference keys* · results/copper.json · reservoir-ground.json · FA26/33

<a id="p13"></a>

### P13 · 3.3 V regulator and distribution

**P1** · Screen · Layout · E1 05

U151 SW stays on the back. C152 is 2.26 mm routed to VIN but the nearest GND barrel is 2.62 mm from its return. +3V3 uses 734 mm of track and 35 vias. R153.2 to U201.2 is about 67.1 mm.

- **Proposed change** — Provide a short, wide VIN bypass return and adjacent stitching, compact L151 and FB divider, and a broad low-impedance distribution path. Preserve R157 10 kΩ adjustable selection and R153 current access. Avoid sharing the sense path with pulsed loads.
- **Close when verified** — Check loaded DC loss and dynamic impedance from regulator to ESP, SD, ADC and sensor bus. Verify actual pin voltage, current limit, heat, mode and sequencing under radio bursts and file writes.

*Evidence and reference keys* · paths · capacitors · MAIN · FA23

<a id="p14"></a>

### P14 · Isolation, bulk and discharge

**P1** · Screen · Power · E1 05, 06

U152 SNS runs 28.25 mm and ISO enable 35.80 mm. 3V3_ENABLE totals 166.17 mm. U153 charges 680 µF C206 through R158. R166/R167 are each 330 kΩ. In the separate reset model 36 of 72 low5 minima are below 4.90 V, down to 4.7808 V with a 4.90 V Thevenin drive. This stresses downstream behavior without predicting regulated TP122.

- **Proposed change** — Cluster dividers with their pins, route PG and SNS away from switching, measure CT slew, reverse-current cutoff and SNS dropout. Check R158/R165 pulse energy and Q152/Q153 timing for retained charge and rapid re-key.
- **Close when verified** — Test controlled startup, partial charge, repeated keying, output-driven input and fully unpowered states. Scope CT, PG, both sides, reservoir and discharge current. Use the coupled rail for voltage acceptance. Preserve the negative hard-connected cases.

*Evidence and reference keys* · nets · reset · SWITCH · FA06/23/24

<a id="p15"></a>

### P15 · Combined power-good signal

**P1** · Screen · Layout + test · E1 04, 05, 06, 10, 19

U121.6 and U151.8 share CORE_RAILS_GOOD with three test points, U1401 enable and U501 control. This 213.85 mm, nine-via net runs 10.62 mm beside +3V3 at 0.152 mm. TP124, TP153 and TP507 cannot distinguish the drivers.

- **Proposed change** — Provide separate local PG pickups before removable combining links or use a qualified logic combiner with defined power-off behavior. Ensure a defined inhibited state and check pull-up domains, thresholds and backfeed.
- **Close when verified** — Force either rail low independently. Prove no false enable or phantom powering. Record individual and combined states during startup, overload and brownout.

*Evidence and reference keys* · nets · parallel · FA04/24/26

<a id="p16"></a>

### P16 · Key-off and backfeed

**P1** · Open · Power + test · E1 03, 05, 06, 09, 17

The front model itself disclaims parked-current prediction. VEH_IGN_SENSE has a DNP branch, U401 backup is open, USB VBUS and external data may stay live, and the logger contains multiple stored-energy paths.

- **Proposed change** — Define parked-current and discharge-time budgets at connector level. Check ignition present without main, USB only, service probe, powered sensors, CAN and antenna attached. Isolate offending inputs or use powered-off tolerant buffers.
- **Close when verified** — Measure all supply and signal currents after discharge at temperature. Require repeatable fresh start and no held-up logic or unexpected manual recovery.

*Evidence and reference keys* · unfitted · front/keycycle.cir · FA06/15/24

<a id="group-r"></a>

## Routing and interfaces

<a id="r01"></a>

### R01 · Return planes

**P1** · Measured · Layout · E1 01, 04, 05, 06, 13, 15, 17

The inner foils carry 736.58 and 2101.34 mm of tracks. Ground fills plus copper cover about 83.64% and 73.31%. Front SD_CLK has 3.12 mm aggregate centerline off adjacent ground. In2 CAN2_SCK has 27.10 mm off the near rear ground pour. The far plane may still carry return.

- **Proposed change** — Reserve In1 for contiguous ground. Keep main clocks and USB on front wherever possible. Give rear signals a continuous In2 reference corridor. Move low-speed branches and power away from those corridors before considering a higher layer count.
- **Close when verified** — Overlay every fast run and return path on final CAM with antipads. Resolve long slots first, document unavoidable local pad voids. Use a field solver or measurements at unavoidable discontinuities.

*Evidence and reference keys* · reference · regions · FAST

<a id="r02"></a>

### R02 · Layer changes and stitching

**P1** · Screen · Layout · E1 06, 08, 13, 14, 15, 17

749 vias include 279 ground and 470 others. The CAN2 clock change at 70.355,22.365 has nearest GND barrel 4.05 mm away. CAN2 MISO reaches about 6.54 mm. Several transitions also change the nearest reference.

- **Proposed change** — Delete unnecessary transitions. For remaining fast changes place a return via alongside each signal or balanced pair, aiming for about 1 mm center distance where legal. Bridge different reference rails through a suitable local AC return or avoid switching references.
- **Close when verified** — Review the actual current loop on both layers for each transition. Check barrel and antipad coupling, and verify eye or edge quality. Nearest distance is a triage metric.

*Evidence and reference keys* · transitions · FAST

<a id="r03"></a>

### R03 · Clearance rules versus signal spacing

**P1** · Measured · Layout · E1 01, 06, 13, 15, 17

The general 0.15 mm clearance and 0.25/0.60 mm protected/raw rules address proximity. Shortest foreign track-to-track edge measured 0.1517 mm. No enforced impedance, maximum uncoupled distance or return continuity criteria were found.

- **Proposed change** — Define explicit classes for USB, RF, CAN, SPI, SD, FB, sense, SW, raw and protected. Start unrelated clock-to-victim spacing near three dielectric heights where practical, about 0.61 mm on these outer layers. Set final limits by edge rate, budget and stack analysis.
- **Close when verified** — Add repeatable DRC and geometry checks for class coverage, pair exceptions, SW keepouts and coupled runs. Document each exception. Do not apply a three-height screen between intentional pair members.

*Evidence and reference keys* · parallel · widths · .kicad_dru · FAST

<a id="r04"></a>

### R04 · Square turns near connectors

**P2** · Measured · Layout · E1 02, 03, 13

Seven candidate 90° vertices within 2 mm of a same-net connector land. F1.3 at 6.300,17.500, J801.3 at 81.827,64.425, J801.7 at 81.827,68.825 and J801.1 at 80.123,62.225 are power or data. Three more are J801 shield or ground.

- **Proposed change** — Leave each land centered and straight. Move the first turn clear of the solderable land, then use two 45° bends or a tangent arc, preserving the feed width and pair spacing. Keep ground paths direct and wide.
- **Close when verified** — Review marked vertices on finished copper, check mating orientation and re-run same-net, sliver and mask rules. A perpendicular entry into a pad is normal. Do not add inductance just to round a ground tie.

*Evidence and reference keys* · launches · bends · FAST

<a id="r05"></a>

### R05 · Acute and redundant routing

**P2** · Measured · Layout · E1 01, 05, 06, 17

There are 83 square and 38 acute shared-endpoint bend candidates. Filtering obvious tees, overlaps, tiny legs and foldbacks leaves 65 square and 16 acute for inspection. Six zero-degree events and 340 segments under 0.05 mm suggest cleanup. 3V3_ENABLE doubles back at 42.700,13.300 on In2.

- **Proposed change** — Remove redundant same-net runs first. Straighten the two USB_DM jogs around 66.5,7.0 and 65.9,7.6 together with DP. Rework tight wedges at +3V3 44.14,20.576 and ESP_EN 51.6,25.4 on the back. Preserve tuning intentionally present.
- **Close when verified** — Diff unioned copper, connectivity and paired path delay after cleanup. Inspect inside corners at fabrication resolution. Counts describe CAD vertices, not a count of etched defects.

*Evidence and reference keys* · vertices · bends · widths

<a id="r06"></a>

### R06 · USB D+ and D−

**P1** · Screen · Layout + CM · E1 06, 17

J1201 A-side to the 22 Ω parts is 75.58/75.56 mm including estimated verticals. B-side is 76.08/76.07 mm. Excellent scalar match hides five changes per main path, differing layer exposure, extra MCU transitions and local widths around 0.18–0.24 mm.

- **Proposed change** — Retain R1203/R1204 at U201. Move J1201 toward the module if the case permits, otherwise run a coupled pair with identical transitions, short reversible joins and nearby ground vias. Consolidate geometry independently for each layer.
- **Close when verified** — Obtain a 90 Ω differential solution with the actual finished stack and copper profile. Verify coupon and board TDR, both plug orientations, full-speed eye and traffic under load. Do not tune using total branched length.

*Evidence and reference keys* · paths · reference · USB · ESP

<a id="r07"></a>

### R07 · USB entry and host sensing

**P1** · Screen · Layout + EMC · E1 17

D1201 is on the opposite face, with about 3.68–5.50 mm path to individual contacts. VBUS runs 135.31 mm of track with six vias across the board to R1205. The CC resistors are local. All shell contacts need a deliberate discharge path.

- **Proposed change** — Route each pair through the protector immediately at entry, give the protector and shell a short return, and evaluate enclosure bonding. Bring the high-value 267 kΩ/100 kΩ divider and U1201 near entry. Route the buffered valid signal across the board.
- **Close when verified** — Check VBUS-present threshold near 4.56 V nominal before hysteresis, plug bounce, USB only, dead board injection, host leakage and ESD with scope on reset and SD. Preserve independent 5.1 kΩ CC pulls.

*Evidence and reference keys* · paths · nets · COMP · FA15

<a id="r08"></a>

### R08 · Expansion SPI coupling

**P1** · Measured · Layout · E1 06, 14, 15

CAN2_SCK and CAN2_INT_MCU run parallel on In2 for 21.502 mm at 0.163 mm edge gap from 49.439,41.212 to 64.644,26.007. SCK totals 64.65 mm, mostly In2. MOSI also follows INT over 16.54 mm. SPI is configured for 4 MHz but edge rate controls coupling.

- **Proposed change** — Rotate or shift U1001 toward the ESP pin group. Route SCK on a referenced face with interrupt separated or crossing on an orthogonal referenced layer. Leave source-series tuning positions for SCK/MOSI at ESP and MISO at U1001.
- **Close when verified** — At minimum and maximum supplies observe ringing, false interrupts, timing and SPI readback under continuous traffic and concurrent SD. Choose resistance from measured edges.

*Evidence and reference keys* · parallel · transitions · module · SPI

<a id="r09"></a>

### R09 · SD bus beside quiet nets

**P1** · Measured · Layout · E1 06, 13, 14, 18

SD_CLK parallels ADC_DRDY_N over 6.567 mm at 0.152 mm on front and ADC_OIL_AIN0 for 6.85 mm at 0.362 on In2. SD_CMD parallels IMU_INT_MCU for 6.02 mm. DAT0 is front-only. The released bus uses one data bit.

- **Proposed change** — Keep R807 near the MCU, keep CLK on a single referenced face if possible, move command and DAT0 together and route DRDY, interrupts and analog outside the corridor. Prioritize clock separation over matching unused data lines.
- **Close when verified** — Measure at J801 with worst cards and burst writes at nominal and fallback speeds. Record CRC retries, jitter, false-ready counts and quiet-input spectra with and without traffic.

*Evidence and reference keys* · parallel · paths · ESP · FA14/16

<a id="r10"></a>

### R10 · Socket bypass and protection

**P1** · Screen · Layout + firmware · E1 13

U801.6 to J801.4 is 5.70 mm. C803 is physically near pin 4 but its routed path is about 21.36 mm with four changes. C804 is about 6.96 mm. D801.4 to detect pin 9 is 18.97 mm. Detect has six vias on an 88.92 mm net.

- **Proposed change** — Put high-frequency and bulk capacitors directly on the socket supply and return loop, with feed through the pads. Shorten the CD clamp branch. Keep pull-ups on switched supply and inspect discharge through R809 and data pins.
- **Close when verified** — Test contact chatter and write surges. Verify rail fully discharges, no data-line backfeed, orderly mount and automatic restart with a seated card after each specified dip.

*Evidence and reference keys* · paths · capacitors · FA16

<a id="r11"></a>

### R11 · Persistent media recovery

**P1** · Screen · Firmware + test · E1 13

The documented firmware can wait for removal after some persistent errors. This can defeat a clean power recovery despite acceptable waveforms.

- **Proposed change** — Specify recoverable versus permanent card faults. Use bounded automatic recovery with power-off, pin isolation, backoff and a new session when safe. Preserve old data, stop on irrecoverable media and expose a latched fault.
- **Close when verified** — Run sacrificial cards through repeated in-write dips and forced mount and sync failures. Require unattended recovery for specified recoverable faults and no silent overwrites.

*Evidence and reference keys* · crank-review.md · FA16/30

<a id="r12"></a>

### R12 · Vehicle CAN passivity

**P1** · Measured · Layout + test · E1 02, 08

The main paths from F1 to U301 are both rear copper, about 12.09/11.63 mm. Total CANH/CANL lengths 20.79/30.41 mm include branches. R301 and R306 are omitted, SJ301 open. TXD is biased by R303.

- **Proposed change** — Retain the hardware TX break and omitted termination. Shorten TP and termination branches, put D301 on the through route, keep H/L balanced and keep standby defined through loss of 3.3 V. Lock the population variant in inspection.
- **Close when verified** — On an isolated terminated bus with a separate ACK node confirm receive and absence of logger ACK, dominant pulses or unintended termination across reset, firmware update, key-off and unpowered operation.

*Evidence and reference keys* · paths · unfitted · CAN · FA03/10

<a id="r13"></a>

### R13 · Expansion CAN asymmetry

**P1** · Screen · Layout · E1 02, 15

J706.5 to U1002.7 uses front then back, about 11.03 mm. The other line uses In2 then back, 10.54 mm. D1001 paths are 12.42/6.26 mm. R1006 is omitted. Similar lengths here do not imply equal impedance or common-mode response.

- **Proposed change** — Use a common routing layer with matched transitions from J706 through a symmetric D1001 to U1002. Match the cable environment. Terminate only at bus ends. Keep optional kit wiring separate from vehicle CAN.
- **Close when verified** — Verify the specific GJP loom, stub, rate, termination and modes. Scope differential and common mode at both ends under faults and unplug. Confirm recovery and no coupling to CAN1.

*Evidence and reference keys* · paths · CAN · FA08/11

<a id="r14"></a>

### R14 · Oscillator margin

**P2** · Screen · Layout + clock · E1 15, 21

Y1001 is a 20 MHz CL18 pF part. C1001/C1002 are 30 pF each, giving 15 pF series and about 3 pF remaining for parasitics. DISPLAY_FAULT_MCU_N runs about 4.2 mm within the crystal courtyard projection on In2.

- **Proposed change** — Keep crystal and matched load capacitors close to pins with a quiet ground return. Clear unrelated routing from below oscillator nodes. Establish actual stray capacitance, crystal ESR and allowed drive before retuning.
- **Close when verified** — Measure buffered CLKO using TP1001, frequency and startup at cold and hot, including slow ramps. Verify oscillator gain margin with the vendor method without loading the crystal pins.

*Evidence and reference keys* · regions · parts · SPI

<a id="r15"></a>

### R15 · Shared 400 kHz I²C

**P1** · Screen · Layout + test · E1 06, 14, 18, 20

SCL totals 111.84 mm and seven vias, SDA 91.91 mm and six. R901/R902 are 2.2 kΩ. With +1% resistance, the 300 ns rise-time budget gives about 159 pF total by 0.8473 RC.

- **Proposed change** — Shorten stubs to U905, U1301 and U601. Keep away from CLK and SW. Budget actual pins, tracks and probes, then select pulls using both worst-case VOL sink and rise time. Provide a recoverable stuck-bus path.
- **Close when verified** — Capture 30–70% rise and fall, VOL and setup at the farthest receivers. Exercise simultaneous conversion, FIFO and LED updates, including an interrupted transaction.

*Evidence and reference keys* · nets · module · I2C

<a id="r16"></a>

### R16 · Reset and straps

**P1** · Screen · Layout + test · E1 06, 07

ESP_EN totals 130.98 mm with ten vias and runs beside UART0_RX at 0.162 mm for 6.773 mm. C203 is deliberately DNP. GPIO0 has external access, IO3, IO45 and IO46 are unconnected. The fixture can change release timing.

- **Proposed change** — Keep U202 and reset pull close to U201, isolate the long J202 and J201 service stubs at the branch, add defined return contacts. Preserve CT high timing and qualify any added RC rather than repopulating C203 by habit.
- **Close when verified** — Measure at U201 with and without the adapter at hot, cold and marginal power. Check reset assertion, no early enable, boot straps and intended 180–420 ms supervisor release delay.

*Evidence and reference keys* · nets · parallel · RESET · ESP · FA05/23

<a id="r17"></a>

### R17 · GNSS quiet area

**P1** · Measured · Layout + RF · E1 09, 17

GPS_PATCH_CLEAN_GROUND covers front, In1 and back only. Inside x 47.7–61.3, y 0–17.4, In2 carries 9.00 mm USB_DP, 9.70 USB_DM, 15.05 enable, 11.43 +3V3 and 2.94 CAN1_STB. In1 retains 98.34% ground coverage here, which helps shielding.

- **Proposed change** — Route USB and enable around the patch while keeping the pair together. Extend the non-ground routing restriction to In2 if confirmed by the GNSS integration drawing. Maintain continuous specified ground under the patch.
- **Close when verified** — Compare internal and external antenna C/N₀, acquisition and PPS with USB idle and transferring, BLE and SD active. If shielding suffices, retain a measured exception.

*Evidence and reference keys* · regions · GNSS · FA12/21

<a id="r18"></a>

### R18 · External antenna network

**P1** · Screen · RF · E1 09

J401, D402 and L406 share 6.14 mm of back routing. L406 to U401.11 adds 5.30 mm and a layer change. The nearest return at the RF via is 0.786 mm away. The 1.6 nH series part is about j16 Ω at GPS L1 before parasitics.

- **Proposed change** — Solve the 50 Ω path with actual mask and coplanar gaps. Preserve bias safety, minimize the ESD stub and keep a tuning footprint. Verify the series element with measured module, connector and cable data before changing it.
- **Close when verified** — Use a bias-safe VNA fixture with the final cable and antenna, log return loss, antenna current, open/short behavior and sky comparison to the previous network.

*Evidence and reference keys* · nets · transitions · GNSS · FA21

<a id="r19"></a>

### R19 · Module keepouts and owner fit

**P2** · Open · RF + assembly · E1 06, 09

U201 uses the edge overhang strategy. PA1616D U401 has no factory paste and backup pin 4 is floating, so a cold acquisition after key-off is expected. An owner fit is a separate assembly process.

- **Proposed change** — Keep metal, harness and carrier board out of the ESP antenna volume in the actual enclosure. Provide U401 orientation, moisture, solder and inspection instructions. Keep the backup pin open unless parked budget and startup requirements justify a redesign.
- **Close when verified** — Check GNSS supply ripple under the module limit of 50 mVpp, cold time to fix, PPS, BLE range and receiver performance in the installed enclosure. Verify U401 VCC and ground joints under magnification.

*Evidence and reference keys* · module · footprints · GNSS · ESP · FA12/19

<a id="r20"></a>

### R20 · Motion sensor stress

**P2** · Screen · Mechanical + layout · E1 18, 19

U1301 is about 7.25 mm center to center from L1401. DISPLAY_DE crosses the projected courtyard on In2. C1301/C1302 power connections are under 1.9 mm but nearest ground barrels are 5.50/3.71 mm. A local ground pour may carry the return.

- **Proposed change** — Place the IMU on a stiff quiet region away from coil heat, contact forces and mounting strain. Keep symmetric lands, quiet under-package routing and adjacent ground return vias outside the land pattern. Mark vehicle axes.
- **Close when verified** — Compare zero-rate bias and vibration spectrum with switching, installed torque, temperature and harness movement. Verify sign, orientation and FIFO timing after any relocation.

*Evidence and reference keys* · regions · capacitors · MEMS · FA13

<a id="group-s"></a>

## Sensors and application

<a id="s01"></a>

### S01 · Oil input ESD path

**P1** · Measured · Layout + EMC · E1 02, 10, 14

J701.3 to D501.1 is 126.36 mm planar, about 131.06 mm through five changes. J701.3 to R511 is only 46.60 mm. The shared clamp’s other line to J701.1 is 119.86 mm. D901 also reaches J703.3 by about 24.77 mm. These are long branches for fast discharge current.

- **Proposed change** — Move D501 to J701. Route connector to clamp to RC in that order with a short, wide ground return and adjacent vias. Split dual clamps if needed to serve each jack locally. Keep surge current away from U502 and ADC returns.
- **Close when verified** — Inspect the actual discharge loop, then apply the agreed positive and negative connector tests with populated loom. Log residual voltage at the protected load, data errors and resets.

*Evidence and reference keys* · paths · FAST · PROTECT · ESD

<a id="s02"></a>

### S02 · Fault and leakage coordination

**P1** · Screen · Analog · E1 02, 10, 14

ESD752 is a 24 V working-standoff device. This can suit an automotive line but does not tightly limit a 5 V sensor rail. Four ports share U501 and OIL_5V, so one fault can affect all readings.

- **Proposed change** — Build a fault matrix for signal-to-battery, signal-to-ground, excitation backdrive, lost return, reversed plug and dead board. Calculate residual injection through the 1 MΩ branches and clamp paths. Add a qualified low-leakage secondary clamp or per-port isolation where limits require.
- **Close when verified** — Check pin limits and hot leakage with every power order. Verify recovery and invalid flags on all affected channels plus no permanent accuracy loss after stress.

*Evidence and reference keys* · lands · PROTECT · EFUSE · FA09/27

<a id="s03"></a>

### S03 · ADC reference and bypass placement

**P1** · Measured · Layout + analog · E1 10, 14

ADC_EXC_REFP totals 48.87 mm and six vias, ADC_OIL_AIN0 43.15 mm and four. C523 to REFP is 6.43 mm via one change and C513 to AIN0 is 4.08 mm. C901 to AVDD is 5.25 mm and C905 to U903 supply about 28.79 mm by routed centerline.

- **Proposed change** — Group U502, U903/904 and U905 in a quiet region. Put each 100 Ω and 4.7 nF network at its ADC pin with the capacitor closest. Place AVDD/DVDD and op-amp ceramics directly at their pins with a common quiet reference and no plane slit.
- **Close when verified** — Check differential reference noise and loading, mux settling after large jumps and grounded-input spectra with clock, CAN, SD and radio combinations. Probe at ADC pins.

*Evidence and reference keys* · nets · paths · capacitors · ADC

<a id="s04"></a>

### S04 · Precision, settling and contamination

**P1** · Screen · Analog + calibration · E1 10, 14

1 MΩ over 4.02 kΩ with 220 nF gives τ≈0.881 ms. Nominal DC gains are 0.804785 for oil and reference, 0.724707 for auxiliaries. A 10 µV input offset corresponds to roughly 2.50 mV at the sensor. Even 1 nA at this node represents about 1 mV upstream.

- **Proposed change** — Budget resistor ratios and tracking, board leakage, input current, amplifier offset and headroom, source impedance, conversion noise, aliasing and bandwidth. Keep high-impedance copper short, clean and guarded where justified. Check the grounded spare follower for crosstalk.
- **Close when verified** — Validate zero, span, intermediate values, step response and alternating extremes at temperature and humidity. Store as-found and calibrated residuals independently per channel.

*Evidence and reference keys* · parts · lands · AMP · ADC · FA09/29

<a id="s05"></a>

### S05 · Shared excitation sense

**P1** · Screen · Analog + test · E1 02, 10, 14, 19

R521 senses board excitation. It does not measure at the remote sensor return. Positive copper estimate through the worst J704 path is 0.313783 Ω at 100 °C, about 23.53 mV if all 75 mA uses that route. This excludes harness, return, eFuse and shunt.

- **Proposed change** — Cluster U501 and reservoir toward the port bank. Give sensors short, low-impedance branches with separate Kelvin pickup for the pressure channel. Budget common-ground shift and worst load distribution. Consider remote sensing only if required by the error budget.
- **Close when verified** — Measure TP505, ADC reference and each remote B-to-A together. Verify 4.90–5.10 V locally, 4.75–5.25 V remote per FA33. Verify pressure with the specified Honeywell part, final loom and traceable reference.

*Evidence and reference keys* · results/copper.json · paths · FA18/29/33

<a id="s06"></a>

### S06 · U1401 output filter and feedback

**P1** · Screen · Power · E1 10, 19

The 0.8 V divider with 5350 Ω above and 1014.3 Ω below targets 5.01966 V. L1401 is 1.5 µH. TI’s effective C to L guidance calls for ≥18 µF at 1.8 µH. Of 76 µF local nominal C1404–1407 only C1407 is about 2 mm routed to a VOUT pin. C1406 reaches about 51.54 mm.

- **Proposed change** — Move sufficient biased output capacitance next to pins 7/8 and ground. Keep C1408 at the input. Move R1401–1404 and C1409 to the sense side, away from L1/L2. C1409’s output connection currently goes about 29 mm.
- **Close when verified** — Use the actual bias, temperature and aging curves at 5 V, ESL and copper. Validate startup, PFM and PWM behavior, buck/boost transition and load steps at the local pins. Do not count remote reservoir capacitance as local at high frequency.

*Evidence and reference keys* · capacitors · paths · EXC · FA33

<a id="s07"></a>

### S07 · Sensor loop evidence

**P1** · Model limit · Power + model · E1 10, 19

768 rows reproduce 4.907705–5.091610 V with roughly 32° minimum modeled phase margin. The loop is an assumed continuous PI response swept over bandwidth and damping. U1401’s actual internal compensation and the input interaction are unmeasured.

- **Proposed change** — Model distributed output ceramics, C1409 effective capacitance, U501 current limit and startup, four lead impedances and true supply interaction. Use a validated converter model or measured transfer functions. Review loop gain and damping, especially at transition.
- **Close when verified** — Correlate Bode and load-step results hot and cold. As a design target seek ≥45° phase and ≥10 dB gain margin where a linear measurement is valid, with separate nonlinear mode-change tests. Record any justified exception.

*Evidence and reference keys* · replay · sensor_screen.py · feedback.py · EXC

<a id="s08"></a>

### S08 · eFuse overvoltage and current limit

**P1** · Screen · Power + test · E1 10, 19

U501 TPS26600 has a distinct OIL_EFUSE_RTN including exposed pad, MODE and timing returns. R501–504 program UV and OV, R505 120 kΩ programs current. Both barely-above-5 V limits and 75 mA normal loading merit corner analysis.

- **Proposed change** — Preserve the RTN versus GND distinction in copper, heatsinking and scope hookups. Compute guaranteed trip, limit, dv/dt charging and retry behavior over hot, cold, bulk tolerance and external drive. Define how U501 flag invalidates shared sensor channels.
- **Close when verified** — Measure short, hot plug, cold charge, backdrive, recovery and thermal cycling with all four ports. Confirm a fault cannot silently corrupt an otherwise valid pressure reading.

*Evidence and reference keys* · lands · EFUSE · FA22/27/33

<a id="s09"></a>

### S09 · Hachi frequency input compatibility

**P1** · Screen · Application · E1 02, 17

R1217 and D1203 are DNP. R1218 is a bleed, not a raw-line pull-up. With U1202’s nominal 1.242 V reference halved and 10 kΩ + 100 kΩ feeding 27.4 kΩ, ideal input crossing is about 3.114 V. A 3.3 V driver leaves little high margin before tolerance and loom loss.

- **Proposed change** — Identify the actual Hachi output stage and guaranteed high/low at J706. Specify external pull-up if required. For open drain qualify the optional pull network or a dedicated interface. Rebalance threshold and hysteresis if low-voltage drive is supported.
- **Close when verified** — Sweep amplitude, source resistance, cable capacitance, frequency and duty cycle. Verify fuel temperature, ethanol mapping, timeout and fault behavior. Use GJP decoding only on its documented matching stream.

*Evidence and reference keys* · lands · parts · COMP · FA34

<a id="s10"></a>

### S10 · Display remnants and status

**P2** · Screen · Application + layout · E1 11, 16, 20, 21

J705 and display power are DNP but R1108, R1127 and R1129 are fitted. The harness, U601 and U201 still connect to parts of the option. STATUS_LED also follows GPS_TX_RAW at 0.258 mm gap for 9.77 mm.

- **Proposed change** — Preserve option default pulls until software and pin defaults are verified. On a dedicated base spin remove abandoned raw, ignition, display UART and DE branches after an interface diff. Pull LED routes away from GNSS and analog. Check D401 plus all seven logger indicators.
- **Close when verified** — Verify safe expander power-up, no false display state, LED polarity, brightness and expiry, with daytime and night visibility, then check parked current again.

*Evidence and reference keys* · unfitted · module · parallel · FA07/31

<a id="group-d"></a>

## Documentation and qualification

<a id="d01"></a>

### D01 · Release evidence

**P0** · Open · Test lead · E1 01, 12

The first-article traveler contains 35 UNTESTED rows. Replay logs and fixture simulations supply no physical results. The original order hold remains warranted.

- **Proposed change** — Separate authorization for a single instrumented control, a modified pilot and production. Define required signatures for each. Make every physical result identify serial, exact design and image, loom, setup, calibration, uncertainty and immutable raw capture.
- **Close when verified** — Complete each applicable FA row with a signed result and record exceptions explicitly. Repeat affected rows after any change and qualify a pilot before production.

*Evidence and reference keys* · traveler · verification-index.json

<a id="d02"></a>

### D02 · Probe loop and net identity

**P1** · Measured · Test + layout · E1 04, 05, 06, 12

TP122 to same-face GND TP123 is 9.543 mm. TP121 to that ground is 27.341 mm and TP203 to the nearest same-side ground TP is 46.779 mm. FB, SW and raw reset are not independent dedicated probe pairs. R128 separates source and distribution.

- **Proposed change** — Add adjacent ground contacts for TP122, +5V and ESP 3V3. Provide low-capacitance local SW and FB access without long stubs. Use differential or spring-ground techniques and document permissible ground nodes. Add raw reset and socket supply access.
- **Close when verified** — Publish fixture coordinates, simultaneous probe photo and deskew/uncertainty sheet. Demonstrate results independent of probe lead arrangement. Avoid loading the ripple network and shorting R131 or U501 RTN.

*Evidence and reference keys* · probes · FA23/24/26/33

<a id="d03"></a>

### D03 · Version selection

**P1** · Measured · Documentation · E1 01, 04, 12

E1 is a verified drawing-only update. Its PDF and the earlier factory schematic have different presentation. The native filename retains Rev1, other repository landing pages still describe older revisions and the issued firmware archive differs from loose source.

- **Proposed change** — Publish a single current start page with E1 issue, reviewed control, profile 6 source and binary hashes, linked factory ZIP and explicit supersession. Mark all old order packs archival. Keep comparison sources immutable.
- **Close when verified** — From a clean checkout have a second reviewer find and verify PCB, schematics, station, exact code, CPL and approved order status without inference from filenames.

*Evidence and reference keys* · receipts · sheets · control-identity.json

<a id="d04"></a>

### D04 · Voltage terminology

**P1** · Measured · Documentation · E1 01, 03, 04, 06

The E1 overview warns about repeated resets. The strongest counted failure is U121 enable cycling in an input model. Battery, F1, local converter input, TP122 and TP121 are distinct. The 8.260 V battery shelf does not specify normal 7 V battery service.

- **Proposed change** — Add a diagram of measurement nodes and an operating-state table for normal logging, brief crank interruption, sustained low input, key-off, restart qualification and failed recovery. State the allowed gap and maximum restart time for the product.
- **Close when verified** — Every threshold and plot names its return, load, duration, uncertainty and model or hardware status. Distinguish EN edges, PG, reset release, CPU boot and durable recording.

*Evidence and reference keys* · E1 README · crank-review.md · FA24/30

<a id="d05"></a>

### D05 · Drawing completeness

**P2** · Measured · Documentation · E1 01, 02, 07, 12

All 405 symbol references occur on their assigned E1 PDF pages. All 474 direct PDF link destinations resolve to page objects. This structural check cannot establish that every authored caption, same-net pin or cross-reference is meaningful. 209 fitted native references are hidden.

- **Proposed change** — Keep E1’s linked hierarchy. Auto-generate the probe directory with face, pin, coordinates, bounds and return, add connector mating and wire-side views, label sensor channel and fuse orientation, and print a service locator plate with polarity.
- **Close when verified** — Run the author’s link checks after replot and independently sample end-to-end paths, legibility at print scale, polarity, LED color and connector keying. Check references hidden on board against the locator.

*Evidence and reference keys* · sheets · probes · footprints · E1 checks

<a id="d06"></a>

### D06 · Manufacturing acceptance

**P1** · Open · Quality + CM · E1 01, 02

Zero native and expanded DRC findings do not define supplier yield or an IPC acceptance class. Nominal copper plus dielectrics sums to 1.636 mm before masks against the 1.6 mm project description. The allowed finished range is 1.47–1.67 mm.

- **Proposed change** — Freeze stack, prepreg after press, finish, foil roughness, Dk, etch and impedance tolerances with the shop. Specify fabrication, inspection and assembly editions/class in the RFQ. Review IPC-6012/A-600 and J-STD-001/A-610 applicability. Do not presume class 3.
- **Close when verified** — Receive approved build sheet, impedance and section coupons, finished 60/30 µm copper minima, ≥20 µm plating, ≥90% width, test results, deviations and lot traceability.

*Evidence and reference keys* · widths · drilling · IPC · FAB

<a id="d07"></a>

### D07 · Vehicle environment

**P1** · Open · Compliance · E1 02, 03, 08, 09, 13, 15, 17

No hardware evidence establishes supply transient survival, emissions, BCI immunity or ESD performance in the selected loom and enclosure. Modules and several ICs have different temperature and qualification grades. The ESP N8R2 specifies −40 to +85 °C ambient.

- **Proposed change** — Define mounting zone, enclosure heating, current, uptime and test severity with the integrator. Tailor an electrical, RF, thermal, vibration and ESD plan. Record permitted deviation during crank separately from damage, bus interference and data loss.
- **Close when verified** — Test the complete system during RF and card activity with both buses monitored. Retain logs for supply, contact and air ESD, emissions, radiated and conducted immunity, temperature, shock and vibration. Do not infer certification from component grades.

*Evidence and reference keys* · AUTO · ESD · EMC · MECH · ESP

<a id="d08"></a>

### D08 · Configuration and fixture coverage

**P1** · Open · Quality + firmware · E1 06, 07, 13, 15, 17

The released board.h defaults to profile 6 with GR86_FULL_DISPLAY absent. Profile 5 is a build option and loose historical source is easy to select. The fixture DC study has 128 archived cases, separate from ADC end-to-end calibration.

- **Proposed change** — Build from the pinned archive in CI with profile and H2 contract assertions. Bind the correct image, station, calibration and recovery files to serial and board. Add readback of GPIO16 PPS, CAN listen-only, GPIO37/48 faults and USB valid in commissioning.
- **Close when verified** — Verify erased-state preservation, retry on the correct unit only, calibration-only recovery, ADC reference traceability, raw and decoded frames, power interruption, and every supported harness configuration on hardware.

*Evidence and reference keys* · module · build-identity.json · FA05/08/09/32/34

<a id="d09"></a>

### D09 · Reproducible release checks

**P2** · Open · CAD + verification · E1 01, 12

The inherited verification compares connectivity and flags inactive checks. It does not test projection gaps, mask and bore intersections, plotted bounds, stack-specific signal rules or actual manufacturing mappings.

- **Proposed change** — Keep the strict native parity job. Add focused geometry checks, the DFM tests here and station rejection fixtures to CI. Pin KiCad, libraries and renderer. Require reviewed baselines for exceptions and changed DNP state.
- **Close when verified** — Run clean rebuild with injected faults for wrong side, shifted pin 1, DNP paste, swapped BOM code, clipped print, missing return, wet bore, short period and invalid power chronology. Retain expected failures.

*Evidence and reference keys* · log · receipts · analyzer · witness

[Back to the summary](README.md) · [Sources and measurement definitions](Methods.md)
