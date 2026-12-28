# E9.23 • GR86 two-board pilot

Implement this brief end to end. Start with [E9.22](../../qualification/E922/README.md) at `23db14f851359f88b35f7575c2c9f7d8eda11269` on `design/asc-r2d-e922-pilot`. Its checked [CAD](../../qualification/E922/cad), [order inputs](../../qualification/E922/order), [H2](../../qualification/E922/H2.md) and [bench limits](../../qualification/E922/BENCH.md) are the reference. Older root links and generators may target a different board. Preserve E922 for comparison. Deliver the next coherent issue in `rev2/qualification/E923` and push it on the pilot branch. Keep the quoted originals recoverable. Follow repository instructions and preserve unrelated local edits.

**Success means two affordable, easy-to-build personal loggers.** Preserve the 2025 GR86 ASC adapter, fused H2, passive CAN on both buses, RaceChrono BLE, oil and three auxiliary inputs, GNSS with backup, IMU, flex, SD recovery, optional wired BOX/display, USB and programming. Keep the protection changes, pinout, form factor and working firmware. Target PA1616D as the only hand-fit part. Prefer a sound existing circuit to speculative savings.

## 1 • Get C407 back onto factory assembly

The prior signed-in two-unit quote excluded only C407. JLCPCB showed stock for Eaton PHV-5R4V474-R, C2620686, but had removed it from assembly. Catalog stock alone failed us. Check real PCBA selection and availability including setup quantities for two before committing to a replacement.

- First check whether the exact part can be placed again. Then screen equivalent vertical, two-lead 0.47 F modules. Start with [CDA CHT-5R5L474R-TW](https://en.cda-cap.com/wp-content/uploads/2025/09/EN_Bus_Elx_DS_4037_CHT_Series.pdf#page=3), 5.5 V, **DA straight leads**. [C5251033](https://item.szlcsc.com/5967475.html) is a lead to investigate. Catalog dimensions and tolerance conflict with the family data. [C27636819](https://jlcpcb.com/partdetail/CDA-CHT_5R5L474R_TWCA/C27636819) says /CA, a wired version in the family drawing. Neither code is approved. Confirm exact suffix, drawing, temperature, shipping eligibility, assembly process and actual matching.
- CAD has 11.8 mm pitch, 1.50 mm finished holes, 2.60 mm lands, rear allowance 17.3 × 9.0 × 14.5 mm. DA nominal pitch is 11.5 mm. Stack worst-case lead and drill tolerances, height, vent, restraint, adjacent TP303 and enclosure clearance. Pad 1 positive. Allow a small local footprint change if it closes factory sourcing. No forced leads or exposed cell substitutes.
- Check the actual E922 U405 → R413 180 Ω → C407 → R412 330 Ω → U401.4 path. Adapt [the old model](../../qualification/E921/auxiliary/hold.py) to the current exported netlist and fitted regulator. Recompute charge, inrush, ESR, capacitance limits, aging, hot leakage, reverse drain and rejoin. Compare the existing 298 s effective charge, 1,800.025 s outage and 2.05–4.25 V receiver window, including short restart sensitivity. Long-soak leakage alone cannot establish this. Record measured work still pending.
- Fit a verified substitute in source, BOM, CPL and drawings if sound. If none qualifies, retain Eaton and finish everything else. Price the explicit two-lead owner-fit fallback separately. Never hide an empty site, remove backup or force a major redesign.

## 2 • Make the populated board readable

Use F.SilkS and B.SilkS. Leave solder mask openings, copper and paste unchanged for cosmetics. Preserve the [original logo](TranquilWorks_Continuous_Sine.svg). Import the [single-ink silkscreen artwork](TranquilWorks_Silk_28mm.svg) as filled geometry, printed in white. It has no background or live mask. Do not substitute typed lettering.

- Delete the old TW graphic, 355 board-level front polygons in X 53.300–61.300, Y 48.300–52.411 mm. Check identity before deleting. Leave footprints intact. Replace the old front text grouping with the wordmark and **Grind2Grid LLC** centered directly underneath. Put the personal credit in the drawing title block. Try a 28 × 4.874 mm mark with upper left at (39.5, 64.8) and LLC baseline area centered at (53.5, 71.1), native KiCad Y down. This clears front component bounding boxes on E922. Check actual artwork and the three letter counters after import.
- Clear the rear central block (revision, PASSIVE CAN, NUMBERS = TP, Bxxx note) and rear MAIN. Move revision identification to a discreet edge and the input function to the front. Keep safety, keying, polarity, pin 1 and termination marks.
- [legend.csv](legend.csv) maps 101 references and faces including every probe, LED, port and IC. Prioritize **all 42 probes** by signal at the actual pad on its own face, even after assembly. Replace numeric-only labels and the B502 hint. TP509 is EF RTN, never GND. Keep TP401/501 probe offsets. Keep short, distinct names, # for active low, leaders or a nearby keyed legend in tight areas. Record every abbreviation and unavoidable exception on a full-size probe map.
- Make ANALOG1 OIL through ANALOG4, ASC IN, DISPLAY 485, FLEX CAN2, GPS, IMU, USB-C, SD, controls, antenna, all seven LEDs and useful circuit functions obvious. J701–704 run right to left on the front. Give remaining ICs and service parts functional labels wherever legible. Keep reference IDs in CAD, BOM, CPL, fabrication layers and annotated service drawings.
- Use [standard printing](https://jlcpcb.com/capabilities/pcb-capabilities) with ≥1 mm text height, ≥0.15 mm strokes and clearance to mask openings, >0.15 mm gaps. Inspect exported legends on actual mask and populated views on both faces, including mirrored rear, hidden labels, clipped ink, cutouts and connector shadows.

## 3 • Draw connected circuits in editable KiCad

Deliver **at most ten electrical sheets including the root**. A workable split follows. Move probes and connectors onto their circuits. A separate assembly and service appendix can include the harness table, probe map and bench log.

| Sheet | Circuit to draw |
| --- | --- |
| 1 | Wired H2 and ASC mating faces, F1, CAN1 and distribution to the other sheets |
| 2 | Main protection, 7.4 V converter, feedback, bootstrap and filter |
| 3 | Logic 3V3, sequencing, sensor 5 V and eFuse |
| 4 | ESP32-S3, reset, boot, UART and USB-C through to MCU pins |
| 5 | GPS, backup, antenna, PPS and IMU |
| 6 | Oil pressure from J701, excitation, filtering, ADC and reference |
| 7 | J702–704 auxiliary channels, status expander and LEDs |
| 8 | SD power, interlock, clock, isolation and socket |
| 9 | Passive CAN2 FD and flex input at J706 |
| 10 | BOX cutoff, feed and RS-485 at J705 |

Use proper functional symbols, wires, junctions, shared rails, nearby decoupling, values, units, pin numbers and restrained cross-sheet references with destinations. Draw power and signal flow left to right. Keep feedback loops visible. Use labels for real crossings, global rails and shared buses. Reject pages of disconnected labeled pins, one-passive islands, tiled old PDFs and a root that is only an index. Trace the buck loop, C407 charge path, J701 to ADC and USB to MCU by eye on the rendered sheets. Review every sheet for collisions and readable text at print size. Deliver searchable vector PDF with bookmarks and matching native sources.

## 4 • Resolve the connector and USB risks

**Orientation.** The supplier preview made seven sockets look backwards. Actual E922 locating holes agree with the intended edges. On the front F1 and J706 open left, J701–705 down. Locators are 4.32 mm outward from the pin-1 row. Check vendor mechanical drawings, plug access, pin nets, NPTHs, PTHs, emitted drills, body centers and both placement views. Test that rotating each 180° fails. Preserve all nine header offsets and the common front CPL frame with Y up. Mark mouths and pin 1. Correct only demonstrated rotation offsets. Check J801 right, J401 RF land, J1201 rear opens up, its two pegs and four recessed shell joints. Require [placement review](https://jlcpcb.com/help/article/how-to-check-and-confirm-parts-placement-before-assembly) with automatic confirmation disabled. Leave factory approval to the owner.

**USB.** Target [90 Ω differential ±10%](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) with low discontinuity. Check both plug orientations. A6/B6 share D1201.1 → R1204 → U201.14. A7/B7 share D1201.2 → R1203 → U201.13. Include the MCU-side nets. Extract actual paths, stubs, skew, gaps, vias, pours and return continuity. Model B.Cu over L5 (0.24/0.20 mm main width/gap), asymmetric L4 between L3 and L5 (0.18/0.20), F.Cu over L2 and breakouts separately. Use [JLC06161H-7628](https://jlcpcb.com/impedance), actual dielectric, copper, etch and mask tolerances and the [supplier calculator](https://jlcpcb.com/pcb-impedance-calculator). Inspect return vias near the MCU transitions at X 70.375/71.645, Y 12.93 mm. Nearest ground via centers are 2.80/3.27 mm away. Add nearby stitching or adjust only the affected segments if demonstrably helpful. Report before/after and the cost of supplier control. Keep modeled results separate from a factory guarantee.

## 5 • Finish and verify once

- Run deterministic work on local CPUs in parallel where independent. Cache inputs and results by hash. Keep long logs local. Use compact diffs, rendered crops and a small resume note with completed checks, open items and next action. Reuse the existing toolchain. No model setup, unrelated redesign, repeated full audits or waiting loops. Fix concrete failures and rerun affected tests. A supplier or login blocker must not stop independent work.
- Use the nets, probes, connector geometry and functional label table as local checks. Compare canonical sets of (reference, pin) on each net before and after hierarchy changes, including NCs, DNPs, hidden power pins and named interfaces. Preserve symbol/PCB links and re-open the saved project. Run ERC, refilled DRC, schematic parity, CAM connectivity and placement/BOM checks. Compare fabrication geometry against E922 outside intentional local changes. Record deltas. Keep firmware unchanged and run the quick regression. Preserve existing hold conditions and physical test items.
- Regenerate clean CAD, drawings, service maps, front/rear assembly previews, parts list, Gerbers/drills, BOM, CPL, checksums and one matched pilot bundle. Verify extraction and file hashes. For a **private JLCPCB quote only**, only the checked CAM ZIP, BOM and CPL may be uploaded. Five fabricated, two assembled both sides, Standard PCBA. Recheck selections, quantities, fees and shortages. Keep any account evidence private. No other uploads, supplier messages, reservations, cart submission, purchases, approvals or production. If access is unavailable, provide exact pending checks. Never present the previous quote as current.
- Push verified work without overwriting unrelated changes. Verify the remote SHA. Return the commit, drawing and bundle locations, two-unit total and difference, owner tasks and remaining decisions. Distinguish verified CAD, supplier-dependent items and hardware tests. Stop there.
