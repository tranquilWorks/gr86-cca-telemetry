# GR86 telemetry · E9.13 focused engineering pass

**Persistent agent assignment · 18 December 2026 · target 60 minutes · stop by 90 minutes**

The repository entry point is `rev2/reviews/B3-E9/918be7e/PERSISTENT.md`. Work on `design/asc-r2d-e913-finalize` in `tranquilWorks/gr86-cca-telemetry`. Implement the changes below, verify each affected area, commit and push to this branch. Preserve `main`, the issued E9.12 design and its receipts. **Keep ordering, fabrication and vehicle use on HOLD.** No purchases, inventory reservations, supplier messages, order uploads or hardware activity.

## Run once and finish

Start a wall-clock timer. Read `AGENTS.md`, the current branch state and this assignment. This is the complete follow-up to the E9.12 review. Do not restart earlier persistent assignments, reopen all substitutions or optimize unrelated subsystems.

| Elapsed | Work |
|---|---|
| 0–5 min | Confirm baseline, tools and prior progress. Start the small power replay if matching board outputs are available. |
| 5–45 min | Implement the sourcing and placement corrections. Resolve the regulator finding in parallel where resources permit. Use separate scratch directories. |
| 45–75 min | Generate once and run only affected checks. Allow one focused repair and retest per failing area. Finish early when complete. |
| 75–90 min | Stop new experiments. Record unresolved items, verify diffs, commit, push and verify the remote SHA. |

Use a single continuing budget across restarts. Checkpoint progress and remaining time in the review folder. Cap each optional job at 10 minutes or the remaining work budget, whichever is shorter. Never wait for a login, quote, container, measurement or human decision. Continue other work. If a gate is unavailable, record the missing input and its exact follow-up command. Never mark an omitted gate passed.

### Baseline check

The reviewed commit is [918be7e](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/918be7e1f5ac8ee170505450d1de78477e2ad38a). The two completed runs recorded 27 jobs each and 330 matching products. Verify the receipts once from a full checkout. If the baseline differs, preserve newer work and isolate affected findings before editing.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
root=$(git rev-parse --show-toplevel)
cd "$root"
review="$root/rev2/reviews/B3-E9/918be7e"
prior="$root/rev2/reviews/B3-E9/3e4f6ba/E912"
scratch=$(mktemp -d)
git merge-base --is-ancestor 918be7e1f5ac8ee170505450d1de78477e2ad38a HEAD
test "$(git rev-parse HEAD:rev2/qualification/E912)" = 9a0c5783ab2cbd8fff2ad932e291db378d6af21d
python3 -B "$prior/verify_record.py"
python3 -B "$prior/readback.py" > "$scratch/readback.json"
cmp "$prior/readback.json" "$scratch/readback.json"
~~~

Work in an editable `rev2/qualification/E913` candidate. Reuse the E912 source layout, generator, CAD libraries and applicable checks. Keep prior evidence in place. Carry over only identified unchanged inputs with provenance. Avoid renaming the whole historical project, copying old pass reports or rebuilding the whole review book. If staging a separate product would consume the budget, save an applicable Git patch against the pinned baseline plus a tested regeneration command in the review folder. Identify that outcome as a patch pending integration.

## 1. Fix the BOM at its source

The public JLCPCB lookup on 18 December resolved five of seven missing catalog IDs, covering six placements. Quantities are dated observations. Verify each exact MPN, suffix, package and process against the linked listing. Preserve a separate field for purchase route and any supplier-assigned intake ID.

| Sites | Exact MPN | JLCPCB | Observed stock | Net for 25 / 50 |
|---|---|---|---:|---:|
| R128 | WSL1206R0200FEA | [C844895](https://jlcpcb.com/partdetail/VishayIntertech-WSL1206R0200FEA/C844895) | 12,329 | 25 / 50 |
| R153 | WSLP0603R0500FEA | [C2097541](https://jlcpcb.com/partdetail/VishayIntertech-WSLP0603R0500FEA/C2097541) | 5,137 | 25 / 50 |
| R151 | WSL1206R1500FEA | [C2076038](https://jlcpcb.com/partdetail/VishayIntertech-WSL1206R1500FEA/C2076038) | 56 | 25 / 50 |
| L121 | 7443551600 | [C6089378](https://jlcpcb.com/partdetail/WurthElektronik-7443551600/C6089378) | 0, preorder min 2 | 25 / 50 |
| R511, R521 | RNCF0805TKY12K7 | [C4231814](https://jlcpcb.com/partdetail/SEI_Stackpole_Elec-RNCF0805TKY12K7/C4231814) | 0, preorder min 10 | 50 / 100 |

- Correct `tools/selection.py` including `GLOBAL_INTAKE`, `buck_parts.py`, `sourcing.py`, affected market data, validators and tests. The current logic forces blank IDs on Global rows. Permit a validated library code with Global fallback. Reject wrong suffixes, one code shared across different MPNs and mismatched site groups. Regenerate native fields, both BOM/CPL variants and supply schedules together. Preserve historical snapshots.
- Keep **R155 RNCF0603TKY4K70** and **C407 FMR0H104ZF** pending authenticated JLC availability. Check DigiKey cut tape 738-RNCF0603TKY4K70CT-ND and the prior Element14 UK lead through JLC if accessible. Otherwise leave the two IDs unresolved. No guessed codes. Vishay PLT0603Z4701LBTS / C4050076 is a zero-stock contingency only. R155 is the 4.70 kΩ feedback leg paired with R156 at 2.00 kΩ. Never substitute 4.99 kΩ.
- Retain TDK CGA6M1X7S1A336M200AC / C3833292 at C127 and C128 with the revised lands. Confirm the 0.245 mm opposite-net via gap remains. Treat R151's six spare units over annual net and all preorders as supply risks.
- Preserve 366 factory placements plus U401 PA1616D by owner. The only fallback is 365 plus U401 and C407 under the existing exception. No consignment. Compare two 25-board lots six months apart with one pooled 50. Separate net, attrition, minimums, orderable quantity, receipt date and price. The historical $97.41 per start excludes 60 factory MPNs, GPS and 13 services. Never call it a complete quote.

**Close locally** when the five mappings propagate consistently, both populations reconcile, negative tests still reject wrong inputs and all residual gaps are listed. Supplier confirmation remains separate.

## 2. Resolve two placement findings

Trial coordinates are KiCad PCB millimetres. A temporary KiCad 10.0.8 refill cleared both changes together. Recheck them in the generator and on new plots.

| Concern | Candidate edit | Acceptance |
|---|---|---|
| J701 pins 1 and 3 enter D501’s rear courtyard | Move D501 from (71.05, 77.75) to (71.85, 77.75), retain 180°, adjust three final tracks. | Enable `pth_inside_courtyard` as warning or error. No J701 intrusion. Compare ESD return length, ground via, loop area, solder fillets and tool access. Reject a worse protection path. |
| C532.2 to OIL_5V has 0.2098 mm clearance | Move C532 from (18.80, 25.44) to (18.80, 25.35), retain 180°, recenter both track ends. | Measure the actual Gerber gap. Target 0.2998 mm or similar reserve over 0.200 mm. Verify adjacent pads, vias, mask and paste. |

Preserve topology, connector positions, return planes and controlled routes. Keep the changes local. Confirm no new ERC findings, DRC errors, unexplained warnings, opens, shorts, parity errors, changed pin connectivity or unrelated copper changes. Inspect both sides at the affected locations and retain cropped evidence. Do not suppress a warning to achieve closure.

## 3. Resolve U121 operating mode

Use the adjacent `replay_u121.py` from the product directory with the CAM interpreter. It calls the existing solver four times and writes `u121.json` under new scratch. It recompiles in scratch and never launches the full grid. Use geometry from the matching native and CAM run. Reuse TDK sheet and loop inputs only if their components, copper, returns and model inputs are unchanged. Record hashes and any limitations.

~~~bash
# Run from the working product directory after native.sh and cam.sh.
"$CAM" -B "$review/replay_u121.py" "$scratch/power-focus" "$scratch/board"
~~~

Use issued main row 2, hot regulator, 4.8 µH, typical routing, precharged bank, internal source 14 V, modeled load 0.800 A, U151 PWM 400 kHz at 4.8 V, 50 ns edges and quarter-cycle phase. Compare nominal and +15% on-time at 2.5 and 1.25 ns steps. The +15% value is a sensitivity assumption. The original replay gave 0 events over 594 periods nominal and 558 events over 556 periods under stress at 2.5 ns. Event windows and complete periods differ at the endpoints. All four rail points remained within 4.941–4.981 V under stress.

- Inspect `cut_load` separately from the existing voltage and timing judge. Reconcile the local 8 mA allowance in `tools/distribution.py` with `tools/split_pair.py`. Compare the issued model with 27 mA fixed, 55 mA GNSS, 115 mA excitation input and 603 mA digital input plus the local branch counted once. A previous sensitivity still showed limiting on nearly every cycle. Preserve the control.
- Check attainable on-time and current threshold against the [LM5164 data sheet](https://www.ti.com/lit/ds/symlink/lm5164.pdf). Record peak and RMS winding current, frequency, cutoff counts, ripple, four voltage extrema and thermal margin. Require the existing guarded limits, including 4.90–5.10 V and at least 13 mV feedback ripple. A zero exit code alone cannot dispose of limiting.
- If credible normal operation reaches sustained limiting, flag an engineering blocker, bound allowable load or propose a higher-inductance trial. Do not silently derate the product or start a power redesign. If only the sensitivity trips, retain it as a regression and require bench capture of switch timing, current, feedback, temperatures and recovery. If timing bounds are unknown, keep the risk open.

## 4. Verify the changes and publish

Use the tool variables in `rev2/qualification/E912/VERIFICATION.md`. Follow the generator’s actual dependencies. Run `"$PY" tools/build.py "$scratch/gen/cad"` after creating the parent directory. Reconcile generated CAD, parts and delta. Run `bash tools/native.sh "$scratch/board"`, `bash tools/cam.sh "$scratch/board"` and `bash tools/crossplot.sh "$scratch/board"` once in order. Run affected land, connector, placement and sourcing checks, including `tools/test_sourcing.py`. Preserve pin maps and negative controls. If tooling is unavailable, complete the other checks and name the exact omissions.

**Defer the full integrated/challenge pair, grid sweeps and full container build to the next qualification decision.** Preserve all release gates. The existing container result was planning only. No inherited pass applies to changed hardware. Reopen only affected evidence. A broader issue becomes a documented follow-up.

In `rev2/reviews/B3-E9/918be7e/RESULTS.md`, record the candidate tree or patch digest, changed paths, commands, durations, findings and a decision per item. Use locally verified, supplier pending, bench pending, deferred or blocked. Include one concise request list for the following external decisions.

- JLCPCB supply, assembly loss and full cost. D101 C7310058 needs explicit PowerDI5 SMT confirmation despite its wave listing. Include factory soldering of the four J1201 shell stakes and headers.
- Compensated six-layer 2 oz outer / 1 oz inner stack, 81–99 Ω USB including tolerance, coupon and TDR, finished TDK lands, capped vias, Micro-Fit 1.02 ±0.05 mm pin and 3.00 ±0.05 mm latch holes. No speculative stack reroute.
- C407 manual process, shipment, permissible charging duty and actual retention. No 30-minute guarantee. Keep the accepted crank interruption with autonomous recovery and a timestamp gap. Preserve the 0–60 °C prototype operating and storage restriction until parked-cabin evidence exists.

Check the diff and both sealed baselines, run `git diff --check`, commit only this work, push normally to the working branch and confirm the remote commit. Do not merge, force-push, publish a fabrication release or order. Finish with the SHA, elapsed time, local closures, blockers, deferred tests and a link to the results. Stop there.
