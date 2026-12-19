# B3-E9.12 • Engineering review record

**Local work completed for review. Order status remains HOLD.** The [assignment](../PERSISTENT.md) covers one logger, its interfaces and the [17 December JLCPCB evidence](../jlc/offers/README.md). Use [E912](../../../../qualification/E912/README.md) for all hardware, fabrication and assembly files. The earlier E9.11 directory, software profiles and qualification records remain intact. No quote was sent, part reserved or hardware operated.

[Offer decisions](#offer-decisions) · [Electrical findings](#electrical-findings) · [Independent readback](READBACK.md) · [Reproduction](#verification-on-one-candidate) · [Remaining decisions](#remaining-decisions)

## Configuration

| Item | Identity |
|---|---|
| Engineering parent on `design/asc-r2d-e911-sourcing` | [09695a99caf568877d6b26acf7d9ded55ee1a14d](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/09695a99caf568877d6b26acf7d9ded55ee1a14d) |
| Engineering commit on `design/asc-r2d-e912-bom` | [b6e9ac530c073067a3dee8e9c0df5f4e54c2a35c](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/b6e9ac530c073067a3dee8e9c0df5f4e54c2a35c) |
| Native board SHA-256 | `47a58c4d443af9c35d8a807fb25356628cd42eb8ef19091025d2c4cd660c705a` |
| Git tree at `rev2/qualification/E912` | `9a0c5783ab2cbd8fff2ad932e291db378d6af21d` |
| [Product inventory](../../../../qualification/E912/SHA256SUMS) SHA-256 | `d72925f276d4fd4921d6e6eec7c6e022987225f25f851da01fa760a9e0eb970f` |
| Sealed E9.11 subtree | `a576d0bf82674cf92384fe4c27f157e2b2beba29` |
| Local scoped parent and candidate | `a67265b0a3bcc263456219785d0f315408a4bacb` and `4b3e4ece07bad9c8b4ea588601f955153a1344b9` |

The validation mirror contained the exact prior E9 tree and [214 other product inputs](../../../../qualification/E912/tools/dependencies.git-blobs). Local ancestry also included development snapshots and excluded unrelated history. The historical replay used local E9.10 reference `806fb4339540f442a5011e5fbdf803d27a62b2ea` after checking the E9.10 tree against `df57ad0b23aa43ac29aba136e0addc989c912bec`. In a full clone use the normal E9.10 reference. The GitHub engineering commit adds the complete E912 tree to the existing sourcing branch state. The review commit contains receipts and an index outside the product. Compare file inventories and product trees across mirrors. The local commit names in the receipts identify those runs.

## Offer decisions

The native comparison found **22 proposed MPNs on 29 sites**. Fourteen sites use the offer for prototype analysis. Fifteen have revised selections, including return to the incumbent at R1121. Two offered MPNs require different decisions at different sites. The numbers below are candidate identities. Procurement must verify the exact manufacturer, suffix, reel and code before treating any line as orderable.

| Position | Offered MPN | E9.12 MPN | JLCPCB ID | Design action and calculation |
|---|---|---|---|---|
| R122 | RT0805BRD071K33L | TNPW080522K0BEEA | C4238160 | [Inspect 22 kΩ at the shunt anode before power.](../../../../qualification/E912/checks/regulator/before-after.csv) |
| R123 | RT0603BRD0715K8L | TNPW0603261KBEEA | C4253339 | [Inspect 261 kΩ to the regulated source. Check both joints.](../../../../qualification/E912/checks/regulator/independent-bias.csv) |
| R1121 | CPF1206B590KE1 | RT1206BRC07590KL | C870221 | [Keep the incumbent. Confirm working voltage and pulse rating.](../../../../qualification/E912/checks/protection/voltage-stress.csv) |
| R1404 | CPF0603B14R3E1 | As offered | C1696796 | [Include 25 ppm/K in the full divider and trim test.](../../../../qualification/E912/checks/sensors/feedback.csv) |
| C102 | 0603B472K101CT | C1608C0G2A682J080AC | C2183110 | [Use 6.8 nF C0G to control the gate ramp.](../../../../qualification/E912/checks/protection/pickup-summary.csv) |
| C124 | CL10B222KB8NNNC | As offered | C16033 | [Check the new balanced lands and bootstrap droop.](../../../../qualification/E912/checks/lands.csv) |
| C125 | FN18N222F500PBG | C0603C153G4GACTU | C26232255 | [Pair 15 nF with C126 and R124.](../../../../qualification/E912/checks/regulator/extremes.csv) |
| C126 | 0603N561F500CT | C0603C103F3GACTU | C2167903 | [Use 10 nF C0G. Confirm ripple and off time.](../../../../qualification/E912/checks/regulator/phase-control.csv) |
| C907 | CS2012X7R475K250NRE | As offered | C513766 | [Measure strain after removing the flexible termination.](../../../../qualification/E912/checks/lands.csv) |
| R121 | TD03G3482BT | RT0603BRD0723K7L | C861245 | [Check 23.7 kΩ with 6 µH at all timing corners.](../../../../qualification/E912/checks/regulator/dynamic.csv) |
| R133 | RT0603BRB07180KL | As offered | C860161 | [Check bias, UV thresholds and repeated recovery.](../../../../qualification/E912/checks/power/U123.csv) |
| R1101 | PTFR0805B137KP9 | As offered | C47115889 | [Require display cutoff before logger dropout.](../../../../qualification/E912/checks/protection/inlet-display.csv) |
| C504, C505, C506 | CL32B226KAJNNNE | CL32B106KBJNNNE | C138687 | [Limit sensor capacitance with 10 µF on each site.](../../../../qualification/E912/checks/sensors/endurance.csv) |
| C1401 | CL32B106KBJNNNE | CL32B226KAJNNNE | C309062 | [Move 22 µF to the regulator side of R128.](../../../../qualification/E912/checks/power/remote.csv) |
| C1402 | CL32B106KBJNNNE | As offered | C138687 | [Keep 10 µF on the distributed side.](../../../../qualification/E912/checks/regulator/remote.csv.gz) |
| R155 | TNPW060311K8BEEA | RNCF0603TKY4K70 | Global ID pending | [Use 4.70 kΩ with 2.00 kΩ at R156. Check life drift.](../../../../qualification/E912/checks/power/feedback.csv) |
| R513, R523 | PTFR0805B200KN9 | RNCF0805TKW10K0 | C4161841 | [Use 10 kΩ on both channels. Recalibrate together.](../../../../qualification/E912/checks/sensors/station-controls.csv) |
| U121 | LM5164DDAR | As offered | C477928 | [Require loaded current and hot junction evidence.](../../../../qualification/E912/checks/power/load.csv) |
| U152, U153 | TPS22953DQCR | As offered | C471046 | [Separate the two PG functions and measure both ramps.](../../../../qualification/E912/checks/power/restart.csv) |
| D103 | SMCJ24A | As offered | C224045 | [Unidirectional clamp. Review reverse fault clearing.](../../../../qualification/E912/checks/protection/reverse.csv) |
| D1101 | SMCJ24CA | As offered | C151279 | [Bidirectional clamp. Qualify the display branch separately.](../../../../qualification/E912/checks/protection/pulse.csv) |
| R1131 | RT0603BRD073K01L | PTFR0603B360RN9 | C2692831 | [Use 360 Ω in the revised display cutoff network.](../../../../qualification/E912/checks/protection/inlet-display.csv) |
| R169 | RT0603BRD073K01L | As offered | C705772 | [Keep the offered 3.01 kΩ here. Verify enable timing.](../../../../qualification/E912/checks/power/switch.csv) |
| R1213 | RT0603BRD0727K4L | As offered | C861274 | [Check rising and falling flex thresholds.](../../../../qualification/E912/checks/inputs/flex-DC.csv) |
| R501 | RT0603BRD0727K4L | As offered | C861274 | [Verify the actual oil UV and OV trips.](../../../../qualification/E912/checks/sensors/oil-trips.csv) |

Keep R110, R160, R503, R131, R136 and R1205 as originally fitted. L151 stays XGL6030-682MEC, J1201 stays USB4105-GF-A, U1102 stays THVD2410DR and R165 stays CRM2512-FX-4R70ELF. Keep both C3833292 capacitors. The [44 decisions](../../../../qualification/E912/checks/decisions.csv), [57 position records](../../../../qualification/E912/checks/positions.csv), [104 historical options](../../../../qualification/E912/sourcing/alternatives-HOLD.csv) and [51 consequential records](../../../../qualification/E912/checks/related.csv) give the rejected choices, limits and open evidence. The combined design has 79 fitted-site MPN differences from E9.11. Review [all 15 pin changes](../../../../qualification/E912/checks/review/pins.csv). Do not apply this BOM to an earlier board.

## Electrical findings

* **5 V.** A previous takeoff let L121.2 reach 5.100248 V while the C127 measurement passed. It missed 26 of 224 paired guards. The new routed split, 8.45 kΩ R124 and revised network held L121.2 at or below 5.092364 V on those trials. In the full distributed study the four regulated observation points span 4.918986–5.094800 V over 9,213 admitted cases. Minimum feedback ripple is 13.16743 mV against the 13 mV guarded floor. Confirm this narrow reserve, the switch waveform and the instrument return on a first article. Do not bridge R128 or R151. [Coupled results](../../../../qualification/E912/checks/regulator/split-summary.json)
* **Ceramics.** Both C127 and C128 retain the TDK suffix. The requested starting geometry would leave 25 µm at the original site. The new footprint, C128 position and return escape give 245 µm nominal to the C127 return. Keep the original 16.5, 39.6 and 97.02 µF cases plus 13.2 and 102.96 µF. The 390 bias, temperature, initial tolerance and age trials reach 102.168 µF. Another 336 nonlinear charge trials exercise individual curves and opposite extremes. See [continuous placement and capacitance bounds](READBACK.md#c127-and-c128).
* **Protection.** At 0–60 °C local ambient, the model calls for 12–16 V at F1, at least 10 V locally for continuous operation and a 75 mA shared sensor limit. The permitted U121 write case is 839.142 mA including 10 mA allowance. A forced, prohibited recharge during writing reaches 918.815 mA and the startup screen 913.071 mA against 930 mA. The D101 hypothesis leaves 10.15 mA at the 800 mA F101 peak limit. The older diode stress leaves just 1.10 mA. Require the exact diode drop, hot RMS current, fuse coordination, pulse and temperature results. [Limits and adverse cases](../../../../qualification/E912/checks/limits.md)
* **Restart.** U152 PG drives U154 MR. U153 PG stays grounded. Releasing RUN directly or by reusing the old timing capacitor would invalidate the startup interval. Demonstrate the 4.60 V loaded 25 µs floor at R160 and first pickup before switching. The 4.55 V converter floor alone can miss pickup. Verify 3V3 overshoot, freewheel decay, the R165 pulse train, C206 residual charge, five-second recording and BLE from the restored feed. [Design and restart](../../../../qualification/E912/REVISION.md#3v3-and-restart)
* **Navigation.** The C407 round-hole control missed all 264 modeled insertions. The revised rear part uses two plated slots and preserves front iron access. Verify actual leads, 20.9 µm modeled insertion reserve, case, polarity, post-reflow process and shipment. The precharged crank passes 128/128 extended trials. Only 68/128 retain 2 V over a half-hour stop following five minutes of charging. The [independent duty check](READBACK.md#c407-and-gps-backup) explains why charge and leakage still need approval.
* **Pressure and display.** The chosen response model clears 17,648 steps. A separate sweep of hypothetical controllers misses 8,213 of 19,584 cases. The real U1401 loop requires injection and load-step measurements. The installed oil model clears all 432 reference cases through 10 Ω added output resistance. At 22 Ω, 72/144 miss. Check loaded operation against the actual sensor, qualify paired trim and reject all six 40 mV injections. Keep the original 250 kbaud transceiver and measure the harness, termination, reset, false-frame behavior and visible updates. [Pressure](../../../../qualification/E912/REVISION.md#pressure) · [Harness](../../../../qualification/E912/REVISION.md#harness)
* **CAM.** Both KiCad runs have zero DRC violations or unconnected pads. The [single ERC exclusion](../../../../qualification/E912/checks/all-erc.json) concerns U153.7. Review [disabled checks](../../../../qualification/E912/checks/drc10.txt). Both [9](../../../../qualification/E912/checks/ipc.json) and [10](../../../../qualification/E912/checks/diagnostic-10-HOLD.json) reconstruct 279 nets, 860 plated barrels, no opens, shorts or unmatched points. Check the removed IMU return bend, C532.2 gap, remaining USB tee, fixture access and capped holes in the [comparison](../../../../qualification/E912/checks/review/copper-and-films.pdf). The USB and SD geometry remains subject to the supplier stack decision.

## Verification on one candidate

Use the [two-worktree procedure](../../../../qualification/E912/VERIFICATION.md#reproduce-in-two-clean-worktrees) on the engineering commit. Both builds started with empty output directories. Only the two completed clean builds count. Trial generation and interrupted host jobs were excluded. Each completed all 27 jobs, rebuilt the native records, ran the historical control and December review programs, checked the inherited and added fields, and regenerated **330 matching outputs**. Four edited guides and 523 inputs complete the 857 entries in the manifest. The manifest itself makes 858 product files.

[Integrated run](verification/integrated.json) · [Challenge run](verification/challenge.json) · [Comparison](verification/comparison.txt) · [Inputs](verification/inputs.sha256) · [Prior evidence](verification/support.sha256) · [Products](verification/products.sha256) · [Normalized host output](verification/host-normalized.txt) · [Job logs](verification/logs.zip)

All three regulator grids in each run retain **13,632 required passes and 32 rejected hard connections per grid**. Keep the measured time-step sensitivity and numerical off-time residual distinct from a silicon guarantee. The second build changes scheduler order, hash seed and challenges. The integrated pass rejected 105 deliberate corruptions. The challenge pass rejected 3,037, including 731 placement angles, 743 manufacturer suffix edits, 733 lot quantity edits and 731 schedule identity edits. Both factory splits are covered. The traveler checks created four blank drafts and rejected eight invalid owner groups. All 16 physical inspection and acceptance rows remain blocked. The zip replaces local absolute paths with role names. Inventories and receipts retain their original bytes.

The [comparison tests](challenge_comparison.py) changed only disposable copies. All [15 controls](verification/comparison-controls.txt) were rejected, including a changed PCB, substituted dependency, edited BOM, altered films, added report and missing placement file. The original directories passed the comparison again.

The [additional clock and load search](clock_sweep.py) varied the two earlier timing and ripple boundaries and the loaded low-voltage case. It used the same switching kernel with a separate set of 768 combinations. The eight limiting samples were repeated at 1.25, 0.625 and 0.3125 ns after the initial 2.5 ns grid. All [792 records](extra.csv.gz) passed. Across this set the four regulated points span 4.920697–5.091535 V and minimum feedback ripple is 13.195889 mV. Those extrema apply to this search. Keep the broader study limits above. The [paired values](extra.json) show time-step sensitivity. A separate replay used the native geometry regenerated in clean verification, a different Python hash seed and three workers instead of two. The compressed CSV and summary matched byte for byte.

### Independent review and workflow

The [review checker](readback.py) decodes native text, actual Gerber flashes and contours, Excellon drills, both BOMs, both factory placements, unconfirmed allocation fields and recorded price dates without linking the product's code. The [readback report](READBACK.md) includes its assumptions. The offline locator was exercised at all 420 references, both owner options and the mirrored rear C407 view. Review the [21 schematic sheets](../../../../qualification/E912/E912-schematics.pdf), [22 assembly pages](../../../../qualification/E912/E912-visual-review.pdf), [sheet overlays](../../../../qualification/E912/checks/review/schematic-overlays.pdf) and [fit prints](../../../../qualification/E912/checks/review/fit.pdf) before signoff.

The [assurance workflow](https://github.com/tranquilWorks/pcb-design-assurance/tree/f4521622005db5e236938035d44877eaf09a3184) selected a first snapshot because E9.11 has no board map. The [planner index](verification/plan.json) and [ten selection tests](selection.json) agree for ordinary and forced review. Changing board text, a shared calculation or sealed control reopens the logger. A review-only edit leaves the input snapshot unchanged. The pinned container runtime was unavailable. The official command ran in planning mode and rendered zero packets. The product's native KiCad checks and [37 comparison and fit views](../../../../qualification/E912/checks/review/index.json) have separate provenance.

From the repository root at the review commit, run the first four commands for a quick archive and readback check. To repeat the remaining tests, set `ASSURANCE` to the pinned workflow checkout, `CAM` to the same interpreter used in the builds, and `FIRST_PASS` and `SECOND_PASS` to the two completed absolute verification directories. Allow one extra copy of the staged inputs and results for the comparison controls.

~~~bash
set -euo pipefail
cd rev2/reviews/B3-E9/3e4f6ba/E912
python3 -B verify_record.py
python3 -B readback.py | cmp readback.json -
python3 -B challenge_comparison.py "$FIRST_PASS" "$SECOND_PASS" | cmp verification/comparison-controls.txt -
scratch=$(mktemp -d)
python3 -B check_selection.py "$ASSURANCE" b6e9ac530c073067a3dee8e9c0df5f4e54c2a35c 09695a99caf568877d6b26acf7d9ded55ee1a14d > "$scratch/map.json"
cmp selection.json "$scratch/map.json"
review=$PWD
(cd ../../../../qualification/E912 && JOBS=2 "$CAM" -B "$review/clock_sweep.py" "$scratch/sweep" "$FIRST_PASS/board")
cmp extra.csv.gz "$scratch/sweep/extra.csv.gz"
cmp extra.json "$scratch/sweep/extra.json"
~~~

## Remaining decisions

1. **Components and commercial approval.** Use the [two-lot worksheets](../../../../qualification/E912/sourcing/README.md) for 25 now, 25 six months later and a pooled parts option. Preserve an exact JLCPCB-only factory route and enforce manufacturer and suffix matching. Resolve the seven blank JLC IDs and confirm D101 SMT, both 885 fuses, C3833292 preorder and FMR supply. Obtain written lifecycle, loss, receipt dates, lot control and allocation. The mixed-date $97.41 per start already exceeds the illustrative $96 all-in allowance before missing lines. Reprice the controllers and U151 early. The owner must approve a viable complete build cost.
2. **Assembly and layout approval.** Prefer 366 factory positions and owner PA1616D. A documented supply, assembly or shipping failure plus signed approval can transfer C407 alone. No other owner work, consignment or recurring repair. Require actual machine previews, reel, stack, reflow, slots, access, strain, via fill, stencil, DFM and coupon signoff. Close USB 81–99 Ω on the real compensated build or redesign the affected geometry and rerun. Keep [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) open for the assembler and purchasing return.
3. **Physical acceptance.** Obtain independent I01 disposition before any prototype order. Only after separate authorization use the [inspection plan](../../../../qualification/E912/bench/first-article/ITP.md), [acceptance plan](../../../../qualification/E912/bench/first-article/ATP.md), [capture procedure](../../../../qualification/E912/bench/first-article/CAPTURES.md) and [new traveler](../../../../qualification/E912/bench/first-article/record.csv). Preserve failed tests and repeat affected tests after changes. Require I06, I07 and independent A09 before release. The present record has no hardware signoff.
