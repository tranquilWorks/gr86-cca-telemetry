# E9.9 persistent task · Finish first-article verification

**Deliver one tested successor on `design/asc-r2d-e9`.** Resolve the four [independent findings](README.md), challenge each repair, update the operator procedures, and push the verified result. This is a one-time local assignment when invoked by the owner. Continue through implementation and remote verification. The previous [E9.8 assignment](../f450351/CLOSURE.md) is complete.

| Order | Finding | Evidence needed to close locally |
|---|---|---|
| 1 | SD recovery | The inspector distinguishes the first durable telemetry sync from an early write or header sync. |
| 2 | Display measurement | The bench operator has a working way to collect the required evidence, with separate treatment of issued and instrumented images. |
| 3 | Retest review | I06 and I07 cover the current measurements in the correct order. |
| 4 | UTC | The station and traveler agree on the date and certificate validity across time zones. |

**Scope.** Keep the PCB, F98 tooling coordinates, manufacturing files, embedded product sources and issued binaries frozen. Work on the host tools, bench-only instrumentation, fixtures, tests, schemas and instructions needed for these four outcomes. Preserve the accepted crank reset, 5 s recovery target and independent signoff. Keep supplier contact, quoting, ordering, physical operation, flashing, merge and release outside this run. Leave I01, A09 and physical evidence open. No live hardware is needed for the local work.

## Start and resume

1. Read the repository instructions, [current handoff](../../CURRENT.md) and [review](README.md). Fetch the design branch, inspect Git status and incoming changes, and use the latest compatible tip. Preserve unrelated work. Only resume unfinished items if a successor already exists. Stop if a verified successor has completed this assignment.
2. From the repository root, run the following once against the original [0192b7f](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/0192b7ff40c137b9eee9db5f14eca1620d07cc29) Git objects. Use Python 3.11+ with assertions and the [E9 host dependencies](../../../qualification/E9/VERIFICATION.md#e99-reproduction).

~~~sh
python3 rev2/reviews/B3-E9/0192b7f/baseline.py
~~~

The [runner](baseline.py) exports a temporary copy of E9.9 and checks the original packet and engineering manifest. Success means the original behavior reproduced, including the false admissions. See the [expected output](replay.txt). Keep the packet immutable. Its scripts use historical source markers. Port their inputs to the successor’s real interfaces and assert the corrected decisions there.

3. Create or resume `CLOSURE.md` beside this file. Record starting SHA, finding, failing case, expected decision, implementation, positive and negative controls, actual evidence, external work and next action. Update it at each meaningful checkpoint and before context rollover. On resumption check Git and reconcile the record against current code. Reopen invalidated results.

## Required repairs

All paths below start at [rev2/qualification/E9](../../../qualification/E9/). Trace each observation from its producer through its original capture, validation and operator disposition. A synthetic success may advance only to manual review.

### 1. SD recovery and first durable data

Use the [compiled worker probe](sd_worker.py) and [inspector probe](sd_sync.py). In `firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp`, the 1,000 ms timer starts inside writeSession after successful mount and header processing. The first data write can occur later. The 1,008 ms observation is one mock result. Derive the allowed envelope from the actual timer, tick quantization, clock drift and capture alignment.

- Bind unedited UART attempt and synced-data records to the matching cycle, attempt, capture and measured timebase. Compare attempt history, switch activity, bus evidence and recording_ready in `bench/first-article/inspect_run.py`. Require a successful data sync on that attempt. Reject a copied summary, header sync or first write in its place.
- Preserve the original F1-good origin through retries. A 4.170 s mount followed by a claimed 25 ms sync must fail on impossible timing. The compiled delayed worker reaches 5.178020 s including uncertainty and must fail the deadline. Retain a healthy worker control. Also reject the 40 ms case and mismatched raw UART.
- Cover a late first write close to a legitimate sync, timer boundaries, corrected 5,000,000 µs pass and 5,000,001 µs rejection. Retain contact bounce, discharge, failed mount, BLE and loss controls. Document the minimum raw signals needed for physical verification.

### 2. Dashboard observability

The [two-schedule probe](display.py) produces identical bus and camera observations with 1,914 differing receiver ages. The issued `display/dash/dash.ino` does not export the loop inputs required by `bench/first-article/rs485.py`. Preserve the existing measurement requirements. Never reconstruct unobserved internal times from wire data alone.

- First establish whether a practical nonintrusive trace can collect frame entry, late_us and service_us. If it cannot be demonstrated locally, provide a separately built, hash-identified characterization target under a bench-only path outside the frozen source directories. Reuse the actual receiver implementation. Keep the product image pins intact.
- Deliver the capture producer or trace configuration, export format, parser and exact operator commands. Record image identity, sequence, clock mapping, units, loss and overflow. Bound the observer effect and document how to measure it. Keep the timed path free of blocking diagnostic output.
- Keep issued-image checks for externally observable bus timing, correct data, visible rate, expiry and recovery. Keep internal timing as a distinct characterization claim. Bind both records to the unit, run, configuration and applicable image. A characterization record cannot stand in for an issued-image run. An unobserved required channel remains pending.
- Prove a complete synthetic producer-to-inspector round trip. Preserve both distinct ages for the two schedules. Reject missing or substituted signals, wrong hashes, dropped records, clock errors and guessed service times. Keep 200/199 µs guard, grant, transport age, wrap and loaded display controls. Leave on-device trace fidelity, perturbation and panel timing for physical confirmation.

### 3. Retest and independent review

Use the [review sequence probe](reviewer.py). Update `bench/first-article/acquisitions.py`, sealing, inspection and applicable routine checks together. Follow [the actual step order](../../../qualification/E9/bench/first-article/CAPTURES.md) even though the form groups ITP rows.

- Invalidate dependent dispositions when a measurement changes. Require fresh, independently identified I06 qualification when applicable, followed by I07 review of the current evidence. Bind the review to the underlying evidence set without circular signatures. Require a defensible order across the entire ancestry, including same-day changes. Preserve legitimate partial stops.
- After a noon A01 retest reject both the reused 08:00 review and a newly identified 11:00 review. Accept a fresh 13:00 review of the correct evidence with the applicable qualification completed first. Reject a stale digest after replacement and ambiguous ordering. Keep A09 separate.
- Repair the synthetic positive fixtures, including the default 08:00 receipts in `retest_test.py`. Preserve the original failures and their intended causes. Never rewrite historical signed evidence.

### 4. UTC throughout calibration and inspection

Use the [station date probe](stationday.py). In `station/calibrate.py`, take a timezone-aware UTC instant for physical acquisition. Use it consistently for the station record, certificate checks, installed phase and traveler. Preserve deterministic simulation dates and explicit historical audit dates.

- At 2026-12-16 18:30 in Phoenix, the correct UTC date is December 17. Run the same instant under UTC and America/Phoenix and require identical results. Test just before and after UTC midnight, including a certificate due at rollover.
- Define and test how a run spanning UTC dates is preserved or safely split. Keep original acquisition timestamps. Reject future records and expired certificates. Never rely on changing the operator’s computer time zone.

## Iterate, verify, publish

1. Work until every row has evidence. Add permanent tests to the normal host suite. Update affected templates, CLI help, schema versions, examples, ITP/ATP instructions and manifests. Keep legacy sealed runs verifiable under their own procedure. Use [the host report recipe](../../../qualification/E9/VERIFICATION.md#updating-host-reports) with the sibling E8 baseline populated before regenerating inventory.
2. Commit a candidate locally. Follow [the two-worktree procedure](../../CURRENT.md#reproduce-from-the-repository-root) with the **new candidate SHA** in both worktrees. Run the existing `tools/verify99.sh` integrated and challenge modes. Preserve the E9.8 reference, 18 exact inherited outcomes, nine PPS decisions and 34 E9.9 challenges. Use a separate output prefix for new tests and a separate new challenge command so the existing golden comparisons stay meaningful. Verify clean status and all manifest entries before and after. Compare protected paths against 0192b7f as well.
3. On that same candidate independently challenge at least one additional boundary per fix, using the producers as the reference. Walk a complete synthetic run through sealing, rejection, genuine retest and independent review. Check that each negative fails for the right reason. If any related defect appears, retain a minimal reproducer, repair it, then repeat both clean passes on the new candidate. Do not open unrelated redesign work or iterate on cosmetic issues.
4. **Converged locally** means both passes are clean on the same implementation, the four corrective paths have end-to-end evidence, all earlier controls still hold and no known local defect in scope remains. List external measurements separately. If blocked, finish independent work, preserve the checkpoint and state exactly what is missing. Never mark a missing measurement as passed.
5. Update `rev2/reviews/CURRENT.md` and the closure record with tested SHA, commands, outputs, remaining bench work and a link to the evidence. A final documentation-only commit may identify the tested commit. Inspect all outbound paths and commits. Fetch again, integrate any compatible remote changes and repeat verification if the tested implementation changed. Push the completed work to the design branch and confirm GitHub contains the verified commit and handoff. No force push.

~~~bash
set -euo pipefail
branch=design/asc-r2d-e9
git fetch origin "refs/heads/$branch"
git merge-base --is-ancestor FETCH_HEAD HEAD
git diff --check FETCH_HEAD HEAD
git push origin "HEAD:refs/heads/$branch"
git fetch origin "refs/heads/$branch"
git merge-base --is-ancestor HEAD FETCH_HEAD
git rev-parse HEAD FETCH_HEAD
~~~

Report the tested and published SHAs, closure for each item and any unresolved measurement dependencies. Stop after verified publication. The owner will decide the next procurement and physical-test steps.
