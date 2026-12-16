# E9.8 persistent repair and publication task

**Goal** — Implement, test, independently challenge and push a locally verified successor to [E9.8](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/f450351f9fab14d51c7ec9999a22f79312f80184) on `design/asc-r2d-e9`. Work through every [finding and closure criterion](README.md) and any related defect you reproduce. Continue through implementation and publication without waiting for another review prompt. The seven findings are the starting set. Passing only those examples does not finish the task.

This is a one-time assignment for the local agent when invoked by the owner. On resumption, read [CURRENT.md](../../CURRENT.md), the checkpoint below and Git history first. If a verified successor already completed this assignment, report its SHA and stop. Never keep creating revisions after convergence.

## Boundaries

- Work in `rev2/qualification/E9` and the associated Rev 2 review and test records. Keep the electronic design, manufacturing data, F98 trial coordinates, logger and display source and issued images unchanged. Use the actual firmware as the reference for host behavior. If a demonstrated defect truly requires a hardware or firmware change, isolate the evidence and identify that specific decision while finishing all independent work.
- Preserve power-off between calibration and sensor connection, the accepted crank-reset policy, automatic recovery within the existing limits, honest measured or unknown gaps, independent signoff and the factory-first assembly plan. Preserve the 25-start, twice-yearly production assumptions. Never relax thresholds, hide a failing measurement, change historical evidence or synthesize a physical pass.
- Publication is authorized to the named design branch only. Keep the supplier, fabrication, ordering, hardware operation and product release holds. Supplier replies, real signatures and physical measurements are external work. They do not prevent completion of the host-side repair.

## Start or resume

1. Read the root `AGENTS.md` and its engineering instructions. Check `git status -sb`, fetch the named branch, inspect incoming changes and start on its latest compatible tip. Preserve unrelated work. Record the starting SHA. Keep the review material here available even if working in a separate worktree.
2. Inspect [the decision record](../../../qualification/E9/REVISION.md), [verification procedure](../../../qualification/E9/VERIFICATION.md) and the [capture procedure](../../../qualification/E9/bench/first-article/CAPTURES.md). Reproduce the old behavior once with the following command from the repository root. The local clone must contain the pinned commit and the normal E9 host dependencies.

~~~sh
python3 rev2/reviews/B3-E9/f450351/replay.py
~~~

The [runner](replay.py) exports a disposable copy of the exact E9.8 tree, verifies all 1,133 engineering entries before and after, and checks the five probe outputs against the archived observations. Exit 0 means all seven *old defects* were observed. The inner PPS probe deliberately exits 1 with four false accepts. The retest and bench scripts use E9.8-specific test-driver markers. Keep the original packet and transcripts intact. Port the conditions to the current schema and public entry points as permanent regressions, including the positive cases. Never use a broken import, a schema rejection or a failing harness as evidence of a correction.

3. Create or resume `rev2/reviews/B3-E9/f450351/CLOSURE.md`. Keep one row per item with its ID, status, failing input, expected and observed behavior, fix location, positive and negative tests, evidence path and remaining external dependency. At a meaningful checkpoint record the tested revision or tree, commands, results, open hypotheses and next action. After interruption, reconcile this record with Git and resume at the first unresolved item. Reopen any item whose evidence is invalidated by a later change.

## Iterate to convergence

For each item, trace the real producer, on-disk record, validator, downstream report and operator action. First reproduce a failing control and a legitimate neighboring case. Fix the cause. Update all affected templates, schema identifiers, examples, decoder pins, traveler, ITP/ATP, routine instructions and checks as one change. Preserve older sealed records under their original procedure. Re-run the targeted tests and add them to the normal host suite. Check the [full remediation details](README.md) for each row.

| ID | Required result | Extra challenge beyond the saved example |
|---|---|---|
| 1 · A07 | Bind installed GR1 to a fresh challenged boot on the same unit and retained calibration after safe station shutdown. Check the routine path too. | Swap MAC, phase, challenge or calibration on an otherwise valid run. Interrupt the installed recording. |
| 2 · P3 SD | Match genuine pre-access opening, bounded worker response, power-off, discharge, retry and durable sync. Preserve the separate failed-mount path. | Move the opening across enable and access, delete an edge, and check either side of the 150 ms discharge limit. |
| 3 · P3 BLE | Require a response within the correct uninterrupted powered cycle and the original 5 s bound including uncertainty. | Try responses before and after sync, around the next reset and across a power loss. |
| 4 · T1 | Carry clock feasibility through every retained anchor and session. Reject contradictions and remove stale accepted output. | Check both drift signs, re-acquisition, remount and multi-boot sequences against an independently calculated interval bound. |
| 5 · S3 | A failed step needs fresh, relevant measurement evidence across its full ancestry. | Replay a grandparent file, cite an old uncited attachment, add unrelated data, then capture a genuine retest. |
| 6 · D1 | Correlate complete RS-485 wire intervals, encoded length, receiver age and visible output. | Vary payload length and service delay around grants and poll wrap. Preserve the 200 µs pass and 199 µs rejection. |
| 7 · Q2 | Apply the same uncertainty rule for isolated boot current during charging and enforce separation from active traffic. | Test equality, marginal overlap, missing switch-off evidence, a valid nonzero reading and true charging during traffic. |

After a repair pass, review the result from the operator’s perspective. Walk through a cold start, station shutdown, sensor installation, new boot, loaded display and recording, interruption, recovery, desktop reconstruction, failed step and retest. Derive expected results directly from the producer and physical sequence. Use both valid and corrupt records. Check for false rejection as carefully as false acceptance.

If this work finds a new credible failure, record the smallest reproducer, expected result, consequence and scope. Fix it and repeat the affected checks and both final passes. Do the same for any new regression in existing prehardware controls. Do not end the task after filing another set of instructions. Discard unsupported hypotheses with a brief reason. If a failure repeats unchanged, examine a different boundary, instrument the producer or reduce the case instead of rerunning the same command. A genuine blocker needs the failing evidence, attempted alternatives and exact missing input after other work is complete.

## Two clean passes on the same candidate

**Pass 1 — integrated behavior.** All seven items and any follow-on findings have positive and negative controls that test the intended behavior and reason. Exercise the actual CLI paths with synthetic fixtures and no automatic release. Verify the eight inherited E9.7 areas, all 18 E9.8 outcomes, the nine PPS cases, stage-specific startup and retry timing, routine acceptance, allocation and costing. Regenerate controlled reports and manifests using the repository procedure. Review any changed artifact, including generated files. Commit the candidate locally. Run on a fresh disposable checkout of that commit with the adjacent Rev 2 dependencies present.

~~~bash
set -euo pipefail
base=f450351f9fab14d51c7ec9999a22f79312f80184
e=rev2/qualification/E9
git diff --exit-code "$base" HEAD -- "$e/cad" "$e/assembly" "$e/firmware-source" "$e/display/dash" "$e/checks/images" "$e/checks/plots-HOLD.zip" "$e/checks/test.d356" "$e/E9-schematics.pdf" "$e/checks/07b/targets.csv"
work=$(mktemp -d)
git show "$base:$e/checks/07b/after.txt" > "$work/expected"
export PYTHONDONTWRITEBYTECODE=1
cd "$e"
sha256sum --quiet -c SHA256SUMS
bash tools/test.sh > "$work/host.log" 2>&1 || { tail -80 "$work/host.log"; exit 1; }
sha256sum --quiet -c SHA256SUMS
grep '^PROBE | ' "$work/host.log" | LC_ALL=C sort > "$work/observed"
diff -u "$work/expected" "$work/observed"
git status --short
~~~

Keep the original 18 labels and decisions independently visible in the runtime log. Give additional cases a separate prefix. If a legitimate diagnostic changes, review the diff, prove the same causal rejection, document the mapping and compare the original 18 by label, disposition and equivalent reason. Never replace the baseline to make a comparison pass. Investigate any unexpected checkout drift.

**Pass 2 — fresh challenge.** On the same candidate use a clean checkout and a different set of boundary and sequence tests. Derive at least one new challenge per affected behavior from the real contracts, independently of the fix logic. Include a complete successful path and a rejected run followed by genuine recovery. Compare a second host run with the first, accounting for legitimate temporary keys and run times. Review the entire diff, status, documentation and evidence as an independent reviewer would. If any material defect appears, add a regression and return to implementation. Repeat both passes on the revised candidate. Two identical test invocations alone are insufficient.

**Converged** means the same candidate clears both passes, each item has evidence, no reproducible in-scope failure or unexplained discrepancy remains, and the procedures are executable in physical order. Conclude the local task here even if supplier confirmation and first articles remain outstanding. Keep real-world claims conditional. If evidence is missing for a local criterion, leave it open and continue working.

## Publish and verify

Update [CURRENT.md](../../CURRENT.md) with the tested engineering SHA, closure record, exact replay commands, results, residual risks and next physical actions. This may be a final documentation-only commit referencing the tested engineering commit. Verify its links and ensure the tested implementation is identical. Stage only reviewed paths. Check `git diff --check`, the complete outbound commit list and working tree. If the remote moved, integrate compatible changes without losing anyone’s work and revalidate the resulting candidate before pushing. Never overwrite remote history.

Run from the reviewed publication checkout. Only push once the preceding conditions hold.

~~~bash
set -euo pipefail
branch=design/asc-r2d-e9
git fetch origin "refs/heads/$branch"
git merge-base --is-ancestor FETCH_HEAD HEAD
git push origin "HEAD:refs/heads/$branch"
git fetch origin "refs/heads/$branch"
git merge-base --is-ancestor HEAD FETCH_HEAD
git rev-parse HEAD FETCH_HEAD
~~~

Verify the remote copy of the handoff and closure record. If a newer descendant exists, report both SHAs and check whether it invalidates the result. If publication fails, preserve the local commit and report the precise blocker. Finish with the branch, tested SHA, pushed SHA, evidence, any unresolved external gates and a direct link. No merge, tag, order or release is part of this task.
