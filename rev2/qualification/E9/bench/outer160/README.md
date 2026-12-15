# E9 outer copper trial • engineering hold

The [E9 board](../../cad/) includes H1. The 0.160 mm changes stay in scratch space. This experiment tests a possible supplier requirement of 0.160 mm for exterior tracks and different-net clearances on 70 µm copper. The [quotation](../procurement/RFQ.md) still describes the original E9 artwork. Do not send trial plots for manufacture.

| Scenario | Routing errors | Fixed land errors | Disconnects | Schematic mismatches |
|---|---:|---:|---:|---:|
| E9 under its [existing rules](../../cad/GR86_Rev1.kicad_dru) | 0 | 0 | 0 | 0 |
| Widen only, [KiCad 10](width-only.txt) | 152 | 9 | 0 | 0 |
| Trial routing, [KiCad 9](k9.txt) | 0 | 9 | 0 | 0 |
| Trial routing, [KiCad 10 with refill](k10.txt) | 0 | 9 | 0 | 0 |

## Supplier decision

All nine remaining violations measure 0.150 mm between front copper pads. U1301 has seven pairs (3–4, 5–6, 8–9, 9–10, 10–11, 12–13, 13–14). U1401 has two (9–10 and 10–11). These counts exclude same-net clearances. Ask for a separate decision on land spacing, mask registration, paste and copper compensation. A trace width approval alone is insufficient.

If the fabricator accepts the full original geometry, keep E9. If the fabricator requires 0.160 mm routing but accepts the exact land gaps, use this trial as input to a new layout review. If they require 0.160 mm throughout, qualify a different process or review a new land pattern with the component and assembly suppliers. Check [ST TN0018 §3.7](https://www.st.com/resource/en/technical_note/cd00134799-surface-mounting-guidelines-for-mems-sensors-in-an-lga-package-stmicroelectronics.pdf#page=12) and [TI RNM0015A](https://www.ti.com/lit/ds/symlink/tps63070.pdf#page=40) before changing land dimensions. No pads were trimmed or rules waived.

## Changes and evidence

* Widen all [708 exterior segments](../../checks/outer-review.csv) below the proposed minimum. Use the [coordinate edits](route.csv) in native nanometres to preserve shared track endpoints and via connections. The trial changes 80 routed nets, moves 160 vias and adds two segments at the C404 ground via. Between R1216 pads, reduce one OIL_5V segment from 0.542001 to 0.520 mm. Neither USB data pair nor component placement changes.
* [Six-layer artwork and drill comparison](ipc.json) matched 278 nets and 860 plated barrels with zero opens, shorts or unmatched records. [Return checks](sections.txt) cover 1,535 selected segments. Moved via lands have at least 0.1285 mm front and 0.1487 mm rear clearance to mask openings. This check covers moved vias only. All [51 USB samples](usb-pour.csv) match the original when track IDs are excluded. Ground distance includes nearby pads and vias. Both impedance coupons remain required.
* [Field results](fields.csv) use [477 projection gaps](gaps.csv) with 10 finer mesh repeats. The section model estimates local electrostatic behavior. It cannot qualify link timing, EMC or signal integrity. [25 single-load path estimates](paths.csv) show a maximum increase of 0.1492 mΩ. The largest modeled additional drop in [64 shared-path cases](drop.csv) is 0.000276 mV. These are comparisons under the existing rail stresses. The [simultaneous peak overload](../../REWORK.md) remains unresolved.

## Reproduce

From E9 with the [verification toolchain](../../VERIFICATION.md), set PY, K9, K10 and CAM and run the following.

    bash bench/outer160/replay.sh "$(mktemp -d)/study"

Use a new output directory outside E9. The script pins the CAD inputs and refills both copies. It exports scratch Gerbers, drills and an independent electrical test netlist, runs the return and field checks, and writes a [summary](summary.txt). The expected exit code is **2** after reporting the nine unresolved land gaps. Any other result needs review. Plot hashes are specific to the recorded run because export headers include timestamps. Before adopting any copper edits, review every moved route, stack tolerances and supplier exceptions, then rebuild the full candidate and all manufacturing and verification files.
