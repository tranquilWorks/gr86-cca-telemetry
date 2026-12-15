# GR86 telemetry · E9 routing review

**15 December 2026 · Accept the routing study. Keep fabrication on hold.**

[Change from fd248ae to 894fe28](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/fd248ae66f6c78e9d0efcc397cb44979b8421451...894fe28246026fc9f802fc9426002c0f5e98da22) · [Trial and replay](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/894fe28246026fc9f802fc9426002c0f5e98da22/rev2/qualification/E9/bench/outer160) · [Draft RFQ](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/894fe28246026fc9f802fc9426002c0f5e98da22/rev2/qualification/E9/bench/procurement/RFQ.md)

The native PCB, BOM and firmware remain at the previous baseline. The trial gives us a working alternative if JLCPCB requires 0.160 mm exterior routing. Keep quoting the original E9. Obtain a priced stack drawing and written fabrication and assembly decisions before committing the alternative. No quote, order or manufacturer upload was made.

## What the replay established

All 944 manifest entries matched. Host suite and ERC passed. The repository replay completed with its expected hold status of 2. Local runs used KiCad 9.0.8 and 10.0.8. The repository records 9.0.9 and 10.0.6.

| Check | Routing violations | Fixed pad violations | Disconnects or mismatches |
|---|---:|---:|---:|
| E9 with project rules | 0 | 0 | 0 |
| Widen only, enforce 0.160 mm | 152 | 9 | 0 |
| Reworked trial, enforce 0.160 mm, both versions | 0 | 9 | 0 |
| Scratch check, 0.150 mm between pads of each affected device only, 0.160 mm routing | 0 | 0 | 0 |

The last row isolates the issue. It grants no production exception. The trial changes 80 nets and moves 160 vias. KiCad 9 plots and drills matched 279 nets and 860 plated barrels with zero opens, shorts or unmatched records. All 51 sampled USB ground distances were unchanged. The largest added path resistance was 0.1492 mΩ. The rail comparison uses the previous load cases and provides no new peak-current margin.

## Decisions for the fabricator

1. **Resolve the process minimum.** The [capability table](https://jlcpcb.com/capabilities/Capabilities?type=1) lists 0.150 mm multilayer 2 oz tracks and gaps, and 0.150 mm different-net SMD pad clearance. The [copper guide](https://jlcpcb.com/help/article/jlcpcb-copper-weight) lists 0.160 mm for 2 oz FR4. Ask which limits apply to the quoted process. Flag the C532 pad 2 to OIL_5V artwork gap of about 0.1498 mm on the original and 0.1605 mm in the trial. Resolve the small rounding discrepancy explicitly.
2. **Separate copper, mask and paste.** U1301 has seven 0.150 mm pairs (3–4, 5–6, 8–9, 9–10, 10–11, 12–13, 13–14). U1401 has two (9–10, 10–11). The capability table lists 0.200 mm pad spacing for a 2 oz mask bridge. Request review of U1301's shared mask opening and separate paste apertures, and U1401's −0.050 mm mask margins on pads 9–11. Approve final mask registration and stencil with the assembler. Preserve the package land patterns pending that review.
3. **Ask for the closest catalog alternative alongside the requested stack.** E9 specifies 70/35/35/35/35/70 µm copper and 0.203/0.160/0.574/0.160/0.203 mm dielectrics. Of six displayed options in the [JLCPCB calculator](https://jlcpcb.com/pcb-impedance-calculator), JLC061621-7628B came closest, with 70/30/30/30/30/70 µm copper and 0.203/0.150/0.624/0.150/0.203 mm dielectrics. Ask for finished copper tolerances, dielectric properties, etch compensation, actual reference planes and orderability for two 25-board lots. Recheck DC drop and thermal limits if inner copper changes.

### USB check for JLC061621-7628B

Live calculator inputs were rigid six-layer 1.6 mm, 2 oz outer and 1 oz inner, coplanar differential, 0.230 mm edge gap and 0.350 mm pour setback, with width/spacing complement off. Widths are in mm. Estimates at existing widths come from bracketing the impedance target in the width solver.

| Section | E9 width | Width solved for 90 Ω | Approximate nominal at E9 width |
|---|---:|---:|---:|
| L6 over L5 | 0.2100 | 0.2637 | 98 Ω |
| L4 between L3 and L5 | 0.1500 | 0.1646 | 94 Ω |
| L4 between L2 and L5 | 0.1500 | 0.1679 | 94 Ω |

L6 has only about 1 Ω nominal headroom to 99 Ω in this model. This is a screening estimate for the alternative stack. Verify where L3 copper actually participates. Ask for modeled manufacturing extremes and separate L6 and L4 impedance coupons with TDR acceptance of 81–99 Ω. Do not widen traces on the existing centers using these values. That would reduce the edge gap and invalidate the calculator inputs.

**Routing decision.** Retain E9 if the original artwork and stack meet all requirements. If the supplier accepts the pads but needs 0.160 mm routing, promote the trial into a new candidate after resolving USB geometry. If the pad gaps are rejected, qualify a compatible fabrication process or review package land patterns with the component vendor and assembler. Rebuild and recheck all manufacturing outputs after any change.

## Verification work that remains

- **CAM reproducibility.** KiCad 10.0.8 refill and export produced three extremely thin, unlabelled In2.Cu polygons in both original and trial artwork. The section check stopped. The KiCad 9 replay passed. Keep the qualified fill/export path pinned and investigate before switching generators. In rev2/qualification/copper6.py use a non-inserting lookup such as labels.get(key, set()) for the visitor. The current defaultdict read can make unprobed groups disappear from the subsequent count. Report areas and coordinates and retain the failure on unclassified copper.
- **Commissioning.** CAL REF still depends on an oil signal already invalidated by the excitation check. The adverse-gain example rejected 170 of 170 baseline settings at a single modeled corner. That is a test case, not a predicted production yield. Read fresh excitation independently, preserve operating interlocks and test the complete command through save and reboot.
- **Power and restart.** The startup/SD-write example uses 926.4 mA against a proposed 930 mA test limit. A concurrent 20 mA antenna would give 946.4 mA. Resolve actual antenna load, C206 charging overlap and peak scheduling. Measure at F1 through both protection paths, check U202 reset release, and demonstrate automatic logger and display recovery with a truthful time gap. Continued logging through crank is optional.
- **Timing and display.** The example GNSS position and speed timestamps still trail solution time by 110 ms. Reject conflicting fix evidence and flag invalid session joins. Invalidate stale lap deltas across partial updates. Simulated update rate fell to about 19.8 Hz with service jitter.
- **Production.** Confirm the 156 material lines, supplier allocation, installed cost, rear C407 clearance, mating and fixture access. Keep factory work inclusive of manual positions except owner-installed U401. Qualify a small first article before the 25-unit batch.

This review covers host tests, synthetic probes, design files, CAM reconstruction and calculator models. It provides no measurements on assembled hardware or supplier acceptance.
