# GR86 Rev 2 E9.13 • focused review

**HOLD purchasing, fabrication and vehicle use. U121 remains an engineering blocker.** The two placement repairs and five catalog mappings are locally verified. A permitted write can reach repeated current limiting at nominal commanded on-time even while the regulated voltage passes. No regulator part, limit, firmware, connector position or operating rating was changed to obtain a pass.

[Editable candidate](../../../qualification/E913/README.md) · [Assignment](PERSISTENT.md) · [File comparison](changes.csv) · [Commands and times](jobs.csv) · [Offline verification](verify_focus.py) · [Checkpoint](PROGRESS.md)

| Finding | Decision | Evidence |
|---|---|---|
| Seven missing catalog identities | **Locally verified** for five MPNs on six sites. **Supplier pending** for live checks, R155 and C407. | Both placement sets and all six supply plans agree with the native fields. [Cross-check](../../../qualification/E913/sourcing/dec18-crosscheck-HOLD.csv) |
| J701 pins 1 and 3 enter D501's rear courtyard | **Locally verified** for geometry. **Bench pending** for joints, tool access and TVS response. | Two reproduced intrusions become zero. Minimum nominal courtyard margin +0.155 mm. [Before and after on both faces](../../../qualification/E913/checks/placement/D501-HOLD.png) |
| C532.2 nearly touches the OIL_5V limit | **Locally verified** | Both plotters give 0.2998 mm, up from 0.2098 mm. Reserve over 0.200 mm is 0.0998 mm. [Both faces](../../../qualification/E913/checks/placement/C532-HOLD.png) |
| U121 operating mode | **Blocked** for design acceptance. **Bench pending** for real timing, thermal path and recovery. | The corrected +15% case still clips on nearly every cycle. A nominal write challenge also clips at the minimum specified current threshold. [Operating-mode assessment](../../../qualification/E913/checks/power/README.md) |

## Candidate identity and scope

Working branch `design/asc-r2d-e913-finalize` at [f290cf6](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/f290cf6c9d6ed08103e74cf7641274d267125165) was one commit ahead of [918be7e](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/918be7e1f5ac8ee170505450d1de78477e2ad38a) and zero behind. GitHub compared only this assignment, its replay and the review index. Undoing those three paths on a temporary Git tree recovered the reviewed root `b5e94a0b9f32ba7a1dceb1d78257261497160af0`.

| Object | Verified identity |
|---|---|
| Sealed E9 tree | `a576d0bf82674cf92384fe4c27f157e2b2beba29` |
| Sealed E912 tree | `9a0c5783ab2cbd8fff2ad932e291db378d6af21d` |
| Sealed E912 review and receipts | `56e5a24c0e6dcd597a9ebc94bf11809e864aa033` |
| E913 Git tree, 553 files | `c86669ae021b219a9b6e173f3a81fd9aea3e728e` |
| [Manifest](../../../qualification/E913/SHA256SUMS) SHA-256 | `9d949de6843f01661d5b83614c1a3feab63e8fd849585cd6ad1e55889a1d34c4` |
| E913 PCB SHA-256 | `4ccea7685a29d970b7bd8790f4d8f46f35624d0ebdffa6034cc4f5894863bb6d` |

Direct Git transport was unavailable in the execution environment. The GitHub connector supplied the branch, comparison, files and Git object identities. The working checkout contained the complete E912 product and every sealed support input. It lacked unrelated repository history. The literal full-history `git merge-base` command was unavailable locally. GitHub ancestry and the reverse tree comparison provided the cross-check. In a full clone, use `git merge-base --is-ancestor 918be7e1f5ac8ee170505450d1de78477e2ad38a HEAD` and `git rev-parse HEAD:rev2/qualification/E912`.

The [prior receipt check](../3e4f6ba/E912/verify_record.py) ran once over 858 product and 1,447 support files. It verified two previous 27-job receipts and 330 matching products. The [independent readback](../3e4f6ba/E912/readback.json) reproduced byte for byte. These are E9.12 records only.

Changes are confined to `rev2/qualification/E913/`, new records beside this assignment and `rev2/reviews/CURRENT.md`. The [path ledger](changes.csv) records every candidate file, role, prior digest and current digest. The generator still builds from E9. The direct E9.12 comparison is in [scope.json](../../../qualification/E913/checks/placement/scope.json). Existing package names and the historical project filename remain usable. The 21 schematic sheets carry current identity and native fields. Of 46 updated footprint files, 44 change revision tags and two change sourcing metadata. The retained TDK sheet and loop inputs have separate [hashes and reuse conditions](../../../qualification/E913/checks/power/reuse.json).

## Procurement and assembly

[Selection](../../../qualification/E913/tools/selection.py), [buck parts](../../../qualification/E913/tools/buck_parts.py), sourcing, market screens, receipt checks and tests now keep a catalog identity, acquisition route and warehouse intake ID separate. The dated [review ledger](../../../qualification/E913/tools/jlc-dec18.csv) is distinct from older lists. R128 C844895, R153 C2097541, R151 C2076038, L121 C6089378 and R511/R521 C4231814 propagate across the native design and both manufacturing variants. The [supply review](../../../qualification/E913/sourcing/README.md) records part-level supporting sources and exact follow-up commands. Direct live JLCPCB pages returned no readable listings. Treat the public quantities and preorder minima as dated observations only.

The [independent joins](../../../qualification/E913/sourcing/readback-HOLD.csv) cover 414 native records and 367 fitted sites. Preferred is 356 SMT and ten manual factory sites plus owner U401. The only exception transfers C407 to the owner after documented approval. A and B are six months apart. Net preferred factory quantities are 9,150 per 25 or 18,300 pooled. The exception gives 9,125 or 18,250. Both builds consume feeder loss even if purchased together. The partial $4,870.2686 per 50 is $97.41 per start before 60 factory lines, PA1616D and 13 services. It already exceeds the illustrative $96 all-in allowance at 48 sales and $150 retail.

R151's 56 observed units leave six before loss. All 13 preorder groups have receipt risk. Keep C127 and C128 at TDK CGA6M1X7S1A336M200AC / C3833292 with 2.08 mm gap and 1.08 × 2.30 mm lands. Confirmed C128.1 to opposing GND via at 0.245 mm. Keep R155 4.70 kΩ with R156 2.00 kΩ. Neither the 4.99 kΩ value nor the zero-stock Vishay contingency is fitted.

## Placement and routing

The [negative control](../../../qualification/E913/checks/placement/E912-courtyard-control.txt) used a scratch copy of the issued board with `pth_inside_courtyard` promoted from ignore to error. That is the only change to the project rules. D501 moved 0.80 mm right to (71.85, 77.75), 180° on the back. C532 moved 0.09 mm up to (18.80, 25.35), 180° on the front. Both C532 escapes now meet pad centers. Of 5,004 prior segments, 4,993 remain. Eleven were removed and twelve added. All 808 prior vias remain. There is one new 0.30 mm drill in a 0.60 mm GND land at (69.69, 77.75). All 79 zone definitions and the other 418 footprints are unchanged.

| D501 protection measure | E9.12 | Extension alone, rejected | E9.13 |
|---|---:|---:|---:|
| Return to closest stitch, mm | 1.058 | 1.858 | 1.2225 |
| Return width, mm | 0.60 | 0.60 | 0.80 |
| Return length / width, squares | 1.763 | 3.096 | 1.528 |
| Signal / supply length, mm | 3.215 / 3.215 | 4.015 / 4.015 | 4.098 / 4.015 |
| Signal / supply length per width | 9.187 / 6.431 | 11.472 / 8.031 | 8.538 / 6.084 |
| Local signal / supply loop, mm² | 2.930 / 2.783 | 3.690 / 3.543 | 2.116 / 2.341 |
| Via J701.2 signal / supply loop, mm² | 5.442 / 4.905 | 6.202 / 5.665 | 5.401 / 4.591 |

[Calculated paths](../../../qualification/E913/checks/placement/paths.csv) use pad-center lines, a direct package connection to pin 3 and straight projected closure from the stitch, also via J701.2. Extension alone adds 0.8 mm at the ends. The selected layout turns earlier with 45° segments, widens the two channels from 0.35 / 0.50 to 0.48 / 0.66 mm, and retains the original stitch beside the new one. The nearest return is 0.165 mm longer than before. Lower length per width and smaller projected areas on both channels support this local choice. The small 0.041 mm² signal improvement via J701.2 is no guarantee of lower transient inductance. [TI ESD752 layout guidance](https://www.ti.com/lit/ds/symlink/esd752.pdf#page=10) favors proximity and a short wide return. Real current spreading, package leads and the harness require a bench comparison.

[Access measurements](../../../qualification/E913/checks/placement/access.csv) show 0.420 mm from the nearest finished-hole edge to the nominal courtyard and 0.7527 mm minimum between connector and TVS mask openings. The nearest GND drill to D501.3 moves from 0.135 to 0.335 mm clear. The new stitch is clear of both mask openings, with 0.592 mm front and 0.335 mm rear clearance from the hole edge. [All five land, opening and paste areas](../../../qualification/E913/checks/placement/apertures.csv) are unchanged. C532.1 now clears OIL_5V by 0.3948 mm. The two C532 pads clear the nearest via drills by 1.275 and 1.324 mm. The C504 courtyard gap remains 0.08 mm. The [solid screen](../../../qualification/E913/checks/solids.csv) gives 0.554 mm between C532 and C504 under paired 100 µm / 2° sensitivity. D501 and J701 solids are visual proxies. Inspect solder fillets and actual iron, nozzle and fixture clearance on first articles.

The first full refill changed remote ground chords. [Diagnostic record](layout-repair.json) preserves both sets of hashes and the measured discrepancy. The [generator](../../../qualification/E913/tools/local_fill.py) accepts only the reviewed two ground contour fingerprints, anchored endpoints and ≤5 µm chord deviations before keeping issued vertices outside the edits. The largest displacement was 4.72 µm. A fresh independent KiCad 10 refill and connectivity check remains mandatory. Final [film comparison](../../../qualification/E913/checks/film-delta.csv) has zero area difference outside the windows on the 1 nm plot grid and zero across the TDK window on all eleven layers. Inner copper and outline are unchanged. The drill difference is precisely the new stitch. A fresh editor refill can retessellate those remote curves.

## Power decision

The [issued replay](u121-issued.json) and [candidate replay](../../../qualification/E913/checks/power/u121.json) match across every result field. For 2.5 / 1.25 ns steps the issued nominal case gave 0 / 594 complete periods at both steps. Under +15% commanded timing it gave 558 / 556 and 559 / 558. The event and complete-period windows have different endpoints. The [corrected allocation](../../../qualification/E913/checks/power/operating-mode.csv) moves the 8 mA downstream allowance to the digital input while retaining one explicit local branch. It gives 0 / 594 at both nominal steps and 557 / 557 and 558 / 558 under stress. The stress factor is a sensitivity assumption. Actual timing bounds remain unknown.

At nominal timing with the permitted write load, typical switch resistances and the specified minimum threshold, step refinement yielded 3, 138, 303, 401 and 428 cutoffs over 565–567 complete periods. [Resolution study](../../../qualification/E913/checks/power/edge-resolution.csv) shows the count is sensitive to time discretization. The typical threshold control had zero cuts. Model clipping at a credible corner blocks acceptance even though all original guarded voltage, timing and ≥13 mV feedback checks pass. Guarded write margin to 125 °C at 60 °C ambient is +15.78 °C at 43.4 °C/W and −14.38 °C at 70 °C/W. Require timing and thermal evidence. [The proposed 15 µH trial](../../../qualification/E913/checks/power/README.md#thermal-and-design-decision) remains analytical only.

## Verification record

The [command log](jobs.csv) reports wall seconds, including the failed attempts. [Reproduction instructions](../../../qualification/E913/README.md#reproduce-the-focused-checks) define the paths, order and tools. Times overlap for independent tasks. Zero seconds means below the wall-clock reporting resolution.

| Work | Wall seconds | Result |
|---|---:|---|
| Prior receipt check, readback, four-case control, pre-edit courtyard control | 0.473 / 0.691 / 6.053 / 5.689 | Receipts and independent bytes match. Both placement violations reproduced. |
| `build.py` → `native.sh` → `cam.sh` → `crossplot.sh` | 5 / 17 / 56 / 29, then 5 / 17 / 55 / 29 | One layout repair after the initial film gate failed. Both stages used separate scratch. Final regeneration matches CAD, parts and delta. |
| Film gate and diagnosis | 4 failed, 23 diagnostic, 19 retest | A scratch diagnostic first lacked the tools import path. The corrected diagnostic located the remote chord differences. Final film gate passed. |
| Final land, drill, FMR, connector, process, TDK, port, GLB and solid checks | 7 / 1 / <1 / 1 / 4 / 1 / <1 / 1 / <1 | 103 critical land sites, nine headers, 20 owner pads, four shell joints, 13 port defect controls. No new spacing flag. |
| Sourcing and market, synthetic returns, independent joins | <1 / <1 / 1 failed / 20 retest / <1 | Fixed the synthetic preorder fixture to supply the actual observed MOQ. Kept the minimum check. Rejected 40 bad population inputs and 131 bad return inputs. |
| Candidate replay, metered checks, single comparator resolution follow-up | 6 / 17 / 21 | Four control cases, 14 metered cases including those controls, three finer time steps on one write corner. Current-mode blocker retained. |
| Placement readback, cropped film rendering | 5 / 8 | Compared both faces at each edit, then visually inspected both sheets. |

No new ERC findings. The [U153 PG exclusion](../../../qualification/E913/checks/all-erc.json) is byte-identical to E9.12. [KiCad 9](../../../qualification/E913/checks/drc.txt) and [KiCad 10](../../../qualification/E913/checks/drc10.txt) report zero violations, open pads or parity errors. The 1,147 pin assignments are identical. Only the five moved pad centers differ among 1,165 numbered pads. [Controlled](../../../qualification/E913/checks/ipc.json) and [independent](../../../qualification/E913/checks/diagnostic-10-HOLD.json) films each recover 279 nets and 861 plated barrels, with zero opens, shorts, unmatched probes or unclassified conductors. The [historic sliver control](../../../qualification/E913/checks/diagnostic-10-polygons.json) still detects three. The four same-net geometry advisories remain unchanged, including the [USB_DM tee](../../../qualification/E913/checks/dfm/parallel.csv). Do not infer stack acceptance from connectivity.

The product manifest and `verify_focus.py` readback passed. `git diff --check` and `git diff --cached --check --find-copies-harder -C100%` check working changes and staged paths. A plain all-additions scan also reports inherited whitespace in 34 unchanged STEP and footprint files. Those files match the sealed inputs byte for byte and were preserved.

## Decisions needed outside this pass

1. **JLCPCB supply, assembly and cost** — Confirm all five dated listings and both missing IDs. Check R155 via DigiKey `738-RNCF0603TKY4K70CT-ND` and C407 via Element14 UK through JLCPCB only. Confirm loss, MOQ, pack, signed allocations, receipts and full costs for A+B and pool. Get explicit D101 C7310058 PowerDI5 SMT acceptance despite the wave listing, plus factory soldering of all four J1201 shell stakes and all headers.
2. **Fabricator and assembly approval** — Obtain compensated six-layer 2 oz outer / 1 oz inner construction, 81–99 Ω USB including tolerance, coupon and TDR. Confirm the existing USB tee, finished TDK lands, stencil, mask, capped vias, Micro-Fit 1.02 ±0.05 mm pin and 3.00 ±0.05 mm latch holes, insertion gauges and rear access. No speculative stack reroute.
3. **Engineering and first articles** — Resolve U121 before release with guaranteed bounds or an approved trial. After separate authorization capture switch timing, winding current, feedback, all four voltages, temperatures and recovery. Verify TVS behavior, solder joints and tooling. Decide C407 manual process, shipping, permissible charging duty and actual retention. No 30-minute guarantee. Preserve accepted crank interruption with autonomous restart and a timestamp gap. Restrict prototype operation and storage to 0–60 °C until parked-cabin evidence exists. Keep [I01 and issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) open.

**Deferred** to the next qualification decision are the full integrated/challenge pair, broad electrical grids and container build. The old container result was planning only. Require a new E9.13 qualification decision and updated physical records before release. No orders, uploads to manufacturing, reservations, supplier messages, hardware operations or changes to `main` were made in this pass.
