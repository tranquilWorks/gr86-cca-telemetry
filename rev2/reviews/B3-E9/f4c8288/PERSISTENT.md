# GR86 Rev 2 · E9.16 regulator decision and production handoff

**Work on `design/asc-r2d-e916-power-decision` and push to this same branch.** Parent [f4c8288](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/f4c828838075b42906d8e52d44cc10bdcd8d67c4) contains the [E9.15 results](../3747ddd/RESULTS.md). This assignment supersedes earlier prompts. Start from the commit containing this file or a verified descendant. Read `AGENTS.md`, [the independent review](INDEPENDENT.md), [power findings](../../../qualification/E915/power/README.md), [operator sequence](../../../qualification/E915/operator/SEQUENCE.md) and any local checkpoint.

**Decide whether to keep U121.** Resolve the model defects, verify one viable configuration or identify the best supported replacement and what must change. Preserve two JLCPCB lots of 25 about six months apart. The only planned owner soldering is U401 PA1616D. Keep factory assembly of C407 and all connectors including all four USB shell stakes. The owner should inspect, fit U401, flash, calibrate and run acceptance. Crank interruption is acceptable with automatic recovery and an explicit time gap. Both lots remain on HOLD. No purchasing, reservation, supplier upload or contact, vehicle use, fabrication, merge or release.

## One bounded run

Target 45 minutes. End by 60 minutes including verification and push. Save the initial UTC start, deadline, head and next steps in `PROGRESS.md` beside this file. Resume on the same clock. Use a clean worktree, preserve local changes and keep the issued E9.13 product, E9.14 order archive, E9.15 evidence and all incoming review files unchanged. Place new work in `rev2/qualification/E916/`. Work in external scratch for transient solver files. Parallelize the inspection and factory tasks when practical. Reserve the final ten minutes for publication.

Run these checks from the repository root once. Reuse identical evidence on resume. If an input differs, investigate before using dependent results. Continue independent work.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
test "$(git branch --show-current)" = design/asc-r2d-e916-power-decision
git merge-base --is-ancestor f4c828838075b42906d8e52d44cc10bdcd8d67c4 HEAD
test "$(git rev-parse HEAD:rev2/qualification/E913)" = c86669ae021b219a9b6e173f3a81fd9aea3e728e
test "$(git rev-parse HEAD:rev2/qualification/E914)" = c4788eb2da0e4a4246e338f1e8b83dd280cc7049
test "$(git rev-parse HEAD:rev2/qualification/E915)" = 53ceb24135a8e9f851c0b8aaa4abf2d21c18c213
test "$(git rev-parse HEAD:rev2/reviews/B3-E9/3747ddd)" = 735805cb54c80998cc84df1c9797808b9f792665
python3 -B rev2/reviews/B3-E9/f4c8288/verify_traces.py
(cd rev2/qualification/E915 && sha256sum --quiet -c SHA256SUMS && timeout -k 5 600 python3 -B tools/verify.py)
~~~

## 1. Reproduce first, then correct the load and startup model

Use the [trace archive](switching-HOLD.zip), its README, [four-run summary](switching-summary-HOLD.csv) and [E9.15 reproduction instructions](../../../qualification/E915/VERIFICATION.md). The included [checker](verify_traces.py) validates the archive and recounts stored periods against recorded PG and guard times. It does not execute the solver. Bind new simulations to the selected geometry and record input hashes, compiler, options, timestep and load state. Explain any difference between issued CAM and independent native geometry. Never bypass source pins to make an export match.

- Reproduce the 6 µH / 23.7 kΩ control, 14 V, 821.142 mA command, 1.25 ns. Expect 138 early ends and 566 complete write periods. A crank waiver cannot close normal current limiting.
- For 18 µH / 21.5 kΩ / two 10 µF C131 and C136, preserve C507. Repeat `low-reserve` at 0.3125 ns (+5.707 mA step reserve) and `low-slow-soft` at 0.625 ns (27.36 mV fall on successive 25 µs window analysis, between the first two pulses). Separate the low-voltage ramp from PG, reset and actual consumer startup.
- Reproduce `high-short-crank` using the same lumped topology at 1.25 and 0.625 ns. Compare original and same-total nonnegative idle allocation [27, 0, 68, 55] × tapered load / 150. In 24–29 ms count adjacent start pairs below 1 µs wholly inside the window. Expect 719–720, with 39–40 starting after estimated U121 PG and 17–18 after all four monitored nodes regain range. The counts overlap. Shortest interval 775 ns, longest consecutive run one. These values apply to the two reference models only. Never tune corrected physics to these counts.
- Correct the unsupported −6.13 mA sensor demand and replace fixed 5.81 ms precharge as startup evidence. Model each physical branch's UVLO, enable, load, leakage, reset, discharge and reconnect state at every start and restart. Permit reverse current only through identified paths. Bound unknowns explicitly. Preserve capacitor charge across switching events. Verify current balance, state transitions and the distinction between the local U121 PG estimate and shared CORE_RAILS_GOOD.
- Record paired switch starts, scheduled vs modeled end, early cut, off interval, current-limit state, inhibited time, per-branch signed currents, P/A/S/T, feedback, VIN, reset and load enables. Report before and after PG and voltage guard. Bound the fitted L and C including bias, tolerance and aging, command timing, delays, temperature and uncertainty. Compare the 8 V control, 5 V interruption, restored load, ordinary startup, step, write and release. Test both idle and credible loaded recovery. Keep stress rows separate. Distinguish simulated events from bench evidence.

## 2. Make a decision and stop sweeping

Use [the full inherited gates](../../../qualification/E915/power/README.md) including 930 mA inclusive, positive peak headroom after uncertainty, monotonic startup, correct reset behavior, 4.9005–5.0995 V in regulation, ≥13 mV feedback ripple, minimum off-time, ≥1001 ns plus two solver steps, ≤1 MHz and no recurrent normal limiting. Resolve input duty, fuse RMS and thermal margin for the actual installation. Document any missing bounds. Keep the project timing rule until specifically reviewed. A single short period neither establishes sustained frequency nor excuses recurrent short periods. Check [TI LM5164 sections 6.3.4–6](https://www.ti.com/lit/ds/symlink/lm5164.pdf) and identify any interpretation needing vendor confirmation.

If the corrected design clears all gates, issue a synchronized engineering candidate for independent review. If it still fails, stop passive sweeps and compare a controlled-start, prebias-capable replacement with specified restart and adequate guaranteed current margin. Give an exact orderable MPN, evidence for supply, input transients, compensation, current, heat, startup, PG, layout and part count, and the minimum schematic and routing changes. If proof is incomplete, give one discriminating experiment and a clear decision threshold. Do not invent stock, relax limits or promote a trial to the order BOM.

Preserve [A01](../../../qualification/E915/bench/first-article/ATP.md) recovery. After a permitted outage the application must resume automatically, handle SD remount and retries, deliver durable telemetry sync and BLE within the specified 5 s window, and expose a real timestamped gap. Test what can be verified offline and identify remaining scope, SD, UART, time and BLE captures on the actual unit.

## 3. Close inexpensive operator gaps and bound manufacturing risk

- Enforce a per-target, full-capacity erased-state check **before write**. Preserve the untouched dump and bind target identity and check to the write. Require logger release < logger power off < display first read, plus final power-off before station startup. Cover missing, swapped, stale, short, nonblank and out-of-order records. Keep a nonblank Waveshare 28141 quarantined for a separate conversion decision. Update forms, CLI, instructions and both representative and routine tests together. Dry-run with synthetic records only.
- Keep the [supplier request](../../../qualification/E915/manufacturing/RFQ.md) unsent. Show an actionable alternate if C407 charge duty is unsupported. Check 300 s from empty and 1,800 s retention including leakage. A 150 µA hard limit alone gives only 0.45 V rise at nominal 0.1 F in 300 s. For Micro-Fit, distinguish the 31 zone cases and six trace conflicts before any pad change. Obtain a supportable six-layer 2/1 oz process, registration, holes, mask and USB 81–99 Ω tolerance assumptions before rerouting. Mark supplier-dependent approvals open.
- Recheck affected MPNs and [the two-lot ledger](../../../qualification/E914/sourcing/preferred-lots-HOLD.csv), especially R155 and C407, D101 process and drop, J1201, U122 and R1205. Distinguish catalog listings from accepted intake and allocation. Leave gaps and cost unknown if live evidence is unavailable. No new owner solder work or consignment.

## Finish

If product inputs change, synchronize editable CAD, model, firmware compatibility, BOM/CPL, placement, factory and owner split, drawings, supply records, plots and hashes in the new candidate. Rerun affected ERC, DRC, parity, artwork and operator checks. Keep incomplete changes clearly experimental and separate from production. Reopen generated archives and verify their actual contents.

Write `RESULTS.md` here and update `rev2/reviews/CURRENT.md` to distinguish the assessment from the physical build. State the selected path, worst signed margins and conditions, unverified assumptions, changed files, exact commands and results, solder work per unit and lot, and blockers grouped by design, supplier, human and bench. Give a next action and closure test for each. If time runs short, publish verified partial results and the smallest remaining task. Check links, diff and scope. Commit intended files, push normally to `design/asc-r2d-e916-power-decision`, verify the remote SHA and read back the result files. Reconcile concurrent work without force. Report the branch and full SHA. Stop.
