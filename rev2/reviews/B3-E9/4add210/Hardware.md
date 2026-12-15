# PCB corrections and fabrication decisions

Paths start at [E9](../../../qualification/E9/). Work from the candidate source and generator together. Keep the baseline and the engineering hold traceable. Separate the PG change from any routing, stack or part substitution so a reviewer can isolate a new discrepancy.

## H1 · Ground U153 PG and prove the exact net change

**Reason.** U153 is the TPS22953QDQCRQ1 in the C206 charging path. [TI §9.3.3 and pin table](https://www.ti.com/lit/ds/symlink/tps22953-q1.pdf) specify grounding an unused PG output and the exposed thermal pad. E9 explicitly leaves U153.7 disconnected. The same part at U152 uses PG to drive 3V3_ENABLE. A substitution across both instances could prevent startup. No field failure has been demonstrated.

1. **Assert the baseline.** In [tools/build.py](../../../qualification/E9/tools/build.py) scope the schematic edit to the Power_3V3 sheet and the U153 instance. Match its symbol UUID and PG pin. Verify exactly one no-connect at (485.14, 294.64) mm in the present sheet. Retain E8 as the immutable input. Fail if the source has drifted. Remove only that no-connect and place a readable wire and GND power symbol with fresh deterministic identifiers and unique power reference. In the exported PDF inspect PG, adjacent pins, labels and wire crossings.
2. **Implement in the PCB generator.** Resolve U153 pads by number. Assert the original PG net, the back copper side, pad 11 and pad 5 on GND, pad 8 on +3V3 and U152.7 on 3V3_ENABLE. Set U153.7 to the pad 11 GND net. Remove the orphan net only after confirming no other member. Connect pad 7 center to an interior point of pad 11 at the same Y using a 0.160 mm B.Cu segment. The test coordinates were (80.05, −4.00) to (79.10, −4.00) mm in KiCad board coordinates. Derive from the pads to avoid a rear-side mirror error. The existing route helper uses 0.200 mm. Add an explicit width parameter with its old default or create this segment separately. Avoid changing adjacent tracks, thermal paste, mask and drill geometry. Rebuild connectivity and refill after all edits.
3. **Resolve the intentional ERC finding.** The direct tie triggered one [pin-to-pin diagnostic](validation/pg-erc.txt) between the open-collector U153.7 and power-output F1.1 on GND. Review the schematic and data sheet. If using a KiCad exclusion, bind it to this exact rule and pin pair, record the rationale, part and page, archive the pre-exclusion diagnostic and verify the exclusion survives clean regeneration. Assert that the active error count is zero and the excluded set contains only reviewed items. Preserve genuine pin types and global checks. If project rules require zero exclusions, use a reviewed two-net copper tie with explicit footprint, DRC and electrical-test treatment. That alternative needs its own net expectations. Never silently suppress the entire class.
4. **Change the maintained checks.** Extend `tools/populate.py` and source tests to assert PG behavior from both XML and board independently. The isolated direct tie changed exactly one pin among 1,145 exported assignments. The IPC comparator counts the previous isolated contact, so [tools/sections.py](../../../qualification/E9/tools/sections.py) will currently stop at 279. After confirming the membership change, update the new direct-tie candidate’s expected count to 278. Require 860 barrels on this isolated branch, intact GND connectivity and zero opens, shorts, unmatched records and unprobed groups. Validate per-pin membership as well as counts. A change elsewhere requires its own reviewed delta.

### Independent H1 check

[Refilled DRC](validation/pg-refill-drc.txt) · [CAM report](validation/pg-cam.json) · [Positive and seven negative controls](validation/pg-tests.txt)

A temporary KiCad 9.0.8 refill and fresh IPC and plot comparison reproduced 278 nets, 860 barrels and zero connectivity defects. The synchronized schematic passed parity. The KiCad 10.0.8 DRC and parity result is [here](evidence/pg-experiment-drc.txt). The only ERC error described above remains open. The experimental CAM report used the unchanged L4 USB paths for the supplemental projections. Use newly extracted geometry on the actual candidate. These reports support feasibility only. No revised board or plots are in this handoff.

Run [check_pg.py](validation/check_pg.py) from the repository root on the isolated change before combining other edits. Set `K9` to the pinned CLI, `PCB_PROJECT` to the corrected root schematic, and `CAM_RUN` to a fresh complete matching CAM run with test.d356 and ipc.json. Use a binary-preserving shell for the baseline XML.

```sh
set -eu
review=rev2/reviews/B3-E9/4add210
scratch=$(mktemp -d)
git show 4add2103da6b975fb8aa2f303ef913f2ef345d9a:rev2/qualification/E9/checks/native.xml > "$scratch/before.xml"
"$K9" sch export netlist --format kicadxml -o "$scratch/after.xml" "$PCB_PROJECT"
python3 "$review/validation/check_pg.py" "$scratch/before.xml" "$scratch/after.xml" \
  "$CAM_RUN/test.d356" "$CAM_RUN/ipc.json"
```

The helper checks schematic assignments, five IPC pad labels and the linked comparison report. It cannot certify a real copper connection independently of the full CAM run. Keep the negative cases for unchanged PG, accidentally grounding U152, stale IPC, extra nets, unprobed copper, opens and mismatched report hash.

## H2 · Set the copper and USB process before committing the route

Prepare updated [supplier questions](../../../qualification/E9/bench/procurement/RFQ.md) now. The earlier E9 plots identify the quotation baseline only. Bind the final DFM reply to the actual candidate, copper, lot and stack. Record the supplier’s process revision, material, finished thicknesses, dielectric tolerances, Dk, loss, registration, via, mask and paste limits, impedance method and any proposed CAM edits. Explicitly mark unanswered items pending.

| Supplier decision | Design action | Required evidence |
|---|---|---|
| Original geometry accepted | Keep the lower-change routing with H1. Resolve the reconstructed C532.2 to OIL_5V gap of 0.149800 mm explicitly. | Written minimum finished gap and disposition of all exterior tracks and pad gaps. No rounding to a pass. |
| 0.160 mm routing required, specific 0.150 mm pad gaps accepted | Rebase [the trial](../../../qualification/E9/bench/outer160/README.md) on H1, review its 80 changed nets, 160 moved vias, C404 jog and R1216 neck. Verify the C532 gap near 0.160499 mm again. | Enforce width and clearance on both outer layers. Restrict any approved clearance exception to identified pad pairs. Require zero unexpected errors. |
| Specific pad gaps rejected | Compare an acceptable process against a manufacturer-reviewed land pattern or alternate package. | Repeat land, stencil, wetting, drawing, sourcing, layout and first-article checks. A package edit needs its own approval. |
| Supplier has no accepted stack or geometry | Keep options isolated. Request comparable toleranced alternatives. | No manufacturing release inferred from nominal DRC or a calculator. |

[JLCPCB capabilities](https://jlcpcb.com/capabilities/Capabilities?type=1) lists multilayer 2 oz at 0.150 mm and a separate 0.200 mm mask-bridge criterion. The [copper guide](https://jlcpcb.com/help/article/jlcpcb-copper-weight) lists 0.160 mm. Ask separately about copper width, track gap, trace-to-land, land-to-land, mask registration and stencil. U1301 pairs are 3–4, 5–6, 8–9, 9–10, 10–11, 12–13 and 13–14. U1401 pairs are 9–10 and 10–11. Review the shared IMU mask, distinct paste apertures and negative 0.050 mm mask expansion on U1401 pads 9–11.

Compare the two [stack and impedance cases](../GR86_E9_894fe28_Review.md). The proposed JLC061621-7628B changes internal copper and dielectric geometry. The approximate 98 Ω bottom and 94 Ω inner results are nominal estimates. For each case model actual L3 coverage over L4, deeper references, launches and plane transitions, etch and spacing extremes, and same-layer pours. Keep the 0.230 mm edge gap and 0.350 mm pour setback as calculator inputs unless explicitly reswept. If adjusting widths, recalculate pitch as width plus gap, review skew and clearance and rerun P4, thermal and drop estimates. Obtain the proposed compensated drawing and separate L4 and L6 coupon plan before order. Check the delivered TDR traces independently against 81–99 Ω on each layer before qualification.

## H3 · Rebuild, inspect and bind the release data

- Use the pinned 9.0.9 CLI and matching pcbnew for generation, fill and plot. Retain the independent KiCad 10 check. Run [VERIFICATION.md](../../../qualification/E9/VERIFICATION.md) in a complete checkout, including E8, shared analysis tools and review dependencies. Compare two clean rebuilds. Recreate CAD, parts, delta, XML, reports, plots, drills, paste, IPC, BOM, placements, schematic and assembly PDFs. Review output polarity and underside views.
- Replace pins for the new candidate in `bench/outer160/build.py` only after reviewing each source diff. Audit `tools/sections.py`, `tools/paths.py`, `tools/stack_review.py`, `../rails.py`, `bench/outer160/compare.py` and other count or geometry checks as a group. Preserve assertions. Record why a changed count follows from a specific edit.
- The historical trial and negative export replay return 2 for different reasons. Inspect each report. The trial has exactly nine named land gaps. The independent KiCad 10 original and trial exports each contain three unclassified In2.Cu polygons. Preserve detection even for tiny groups. Investigate any changed count, unexpected clean result or new failure before accepting a generator update. Keep trial, negative-control and candidate outputs separate.
- For the selected design require no unexplained violations or unclassified copper, no unintended net or part changes, correct return projections and signed exceptions where applicable. Update checksums, build provenance, supplier drawings and traveler together. Never issue a mix of pre- and post-H1 files.
