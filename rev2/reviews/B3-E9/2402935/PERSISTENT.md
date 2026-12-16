# E9.11 persistent assignment · Dashboard expiry and verification

**Deliver one tested successor to [E9.10](README.md) on `design/asc-r2d-e9`.** When invoked by the owner, implement all four repairs below, challenge them independently, update the operator materials and push the verified result. Continue until the local closure conditions hold or an identified dependency truly blocks progress. This assignment ends at verified publication.

## Start or resume

Read the repository instructions, [CURRENT](../../CURRENT.md), this assignment and the [independent findings](README.md). Fetch the named branch, inspect its history, working tree and outgoing changes, and start from the latest compatible tip containing this handoff. Use an isolated worktree if needed. Preserve unrelated work and never publish unrelated local commits. If a successor or partial implementation exists, reconcile it against these criteria first.

The reviewed tip is `2402935af858844291e6a80098c7eb924db0ef34`. Its E9 tree is `df57ad0b23aa43ac29aba136e0addc989c912bec`. The prior [E9.10 assignment](../0192b7f/CLOSURE.md) is complete. Its blanket display freeze applied to that pass. The narrow display change below is intentional for this successor.

* Keep the PCB, schematic, stack, F98 coordinates, fabrication and assembly files, sourcing, logger firmware and image, partition layouts and desktop decoder frozen. The implementation scope is the dashboard presentation policy, corresponding BOX and observer builds, inspection tools, tests, procedures, build evidence and verification drivers needed here. Preserve the wire protocol, original acquisition clock, accepted crank reset and independent five-second SD and BLE deadlines from restored F1 good.
* No supplier contact, ordering, flashing, hardware operation, merge, release or signoff. Leave [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52), I01, A09 and physical qualification open. A successful synthetic record may reach manual review only.
* Keep this diagnostic packet intact. Maintain `CLOSURE.md` beside it with starting revision, active task, observed failure, decision, changed paths, commands and results, remaining dependencies and next step. Update it at meaningful checkpoints and before context rollover. On resume check the work against Git and the record. Reopen any affected claim after a change.

Run the [pinned diagnostic](baseline.py) from the repository root in a Linux clone with the [host prerequisites](../../../qualification/E9/VERIFICATION.md#e910-reproduction) and the historical Git objects.

~~~bash
python3 rev2/reviews/B3-E9/2402935/baseline.py
~~~

It exports E9.10 to a temporary directory, checks the packet and engineering hashes and compares real probe outputs. See [recorded results](baseline.txt). A successful replay reproduces the defects. Port the stimuli to the successor's permanent tests with the corrected expectations. Never run the historical probes against modified source and count that as closure.

## 1 · Make stale pressure disappear in time

[Phase replay](expiry.py) · [Results](expiry.txt) · [Dashboard](../../../qualification/E9/display/dash/dash.ino) · [Age logic](../../../qualification/E9/display/dash/dash.h)

The issued view can request a number at 249 ms and STALE at 279 ms. Even assuming instantaneous drawing, 29 of 30 phases exceeded 250 ms and all 30 missed with the combined 8 µs fixture uncertainty. These are deterministic host counterexamples, not a panel measurement.

* Preserve the protocol age rule and the exact equality tests in `display/age.cpp`. Apply a separate conservative display deadline to both the visible number and the pressure advisory. Preserve disabled-by-default advisory behavior. Ensure invalid data, unknown age, sensor faults, reset or disconnection cannot keep an old number or LOW state alive.
* Budget from **source acquisition to first confirmed invalid optical result**, at most 250,000 µs including error. Account for encoded age, transit and service already charged, tick quantization, longest wait until redraw, scheduling jitter, render, panel scanout and capture uncertainty. Avoid double counting. Bound or explicitly label each term as provisional. A simple replacement of 250 with 220 ms spends the entire remaining allowance on the nominal 30 ms period. No silent threshold relaxation or zero-latency assumption.
* Exercise the actual compiled view and advisory with the current queue semantics. Sweep the 30 original phases, sub-millisecond boundaries, delay and load extremes, wrap, saturated and unknown ages, silence after refresh, repeated values, invalid packets and rapid rejoin. Include a one-unit overrun that fails and an in-budget positive control. Verify healthy loaded traffic still meets the existing 20 distinct visible changes in every full second and bus and oil-service limits. Update `display/rate.py` and the 322-case checks used by `tools/revision.py` to reflect the live presentation predicate. Retain the prior evidence and write successor results separately.
* **Local closure** requires the old failure on the baseline, passing phase and load regressions under the documented timing assumptions, a quantified residual margin and matching build identities. Measure actual rendered expiry, scheduling, panel timing and perturbation later. If an assumed bound is exceeded on hardware, reopen this item.

## 2 · Separate loss of traffic and loss of display power

[Procedure](../../../qualification/E9/bench/first-article/trace/README.md) · [Recovery checker](../../../qualification/E9/bench/first-article/box_runs.py) · [Fixture](../../../qualification/E9/bench/first-article/box_test.py)

Revise the acquisition producer, schema, CLI, operator instructions, receipt binding, sealing, inspection, retest handling and fixtures together. Maintain the issued and instrumented runs as distinct evidence. Cover both `at_hello` and `after_hello` interruption phases and record the actual power and reset history.

| Scenario | Required evidence and decision |
|---|---|
| Powered BOX, loss of traffic | With valid display power and no new traffic, require visible invalidation within the unchanged age budget. A black, hung or unobserved screen fails. On same-boot restoration require genuinely fresh post-gap data and automatic recovery. Never require a fabricated boot change. |
| F1 interruption, BOX actually loses power | Correlate synchronized F1 and J705 voltage, video, analyzer and reset records with uncertainty. Allow optically confirmed disappearance due to power loss only when supported by the measured rail and timing. Require timely disappearance, no stale redisplay on startup and correct fresh pressure. A bare DARK field cannot qualify. |
| F1 interruption with retained display power | Apply powered expiry rules. On a real logger reboot retain changed boot identity, three clean ordered conversions before pressure, correct source age and value, automatic rejoin and existing recovery bounds. Apply the same restart checks when both devices reset. |

Bind the evidence to the correct unit, image, acquisition and cycle. Preserve the outage on the global timeline. Reject missing, crossed, stale, substituted or ambiguous traces, camera gaps at expiry, powered darkness, replayed pre-cut samples, late invalidation and manual restarts. Include upper-bound equality and +1 µs cases. Prove at least one complete positive and one rejected case per mode through the public inspector and show a valid independent retest. Preserve historical sealed records with their original schema and procedure.

## 3 · Reconcile SD backoff entry and slower mounts

[Compiled worker and CLI reproduction](sd_bounce.py) · [Observed decisions](sd_bounce.txt) · [Inspector](../../../qualification/E9/bench/first-article/inspect_run.py) · [UART checks](../../../qualification/E9/bench/first-article/sd_start.py)

The recorder increments `seatedRetries` when it enters a recoverable mounted-error backoff. A contact opening 25–75 ms into that 500 ms wait can cancel the slower retry. Model backoff entry independently from an actual slower mount. Derive both from measured contact edges, shutdown, failure type and attempt history with timing uncertainty. Validate retained device errno and counters. Use target errno values when decoding the UART. Preserve socket discharge, seating, retry, bus, first durable telemetry sync and original five-second timing checks.

* For the supplied mounted timeout with opening during the wait, reconcile `seated_retries=1`, `slower_attempts=0`, `last_ceiling_kHz=20000`. Reject the same trace with only the count changed to zero. Distinguish correct evidence from a separate quality hold on an actual contact failure.
* Challenge ETIMEDOUT and EAGAIN, nonrecoverable errors, contact opening before entry, during the wait and around the boundary, stable seating, completed slower retry, repeated failure and reinsertion. Reject unsupported errno, impossible counts or clocks, and insufficient timing evidence. Prove expected behavior against the compiled unchanged worker and signed synthetic CLI records. Do not modify logger behavior to match an inspector assumption.

## 4 · Reproduce the complete report in a clean shell

[Default failure](integrated-default.txt) · [Unbuffered result](integrated-unbuffered.txt) · [Challenge result](challenge-unbuffered.txt)

Set `PYTHONUNBUFFERED=1` inside the current verification entry point before any relevant child runs, or use an equally deterministic producer fix within scope. Ensure the documented host report generation and reproduction paths agree. Preserve the exact order and content comparison with only the existing unittest-duration normalization. Never sort the transcript, discard lines, or require the operator to preconfigure buffering. Run from an ordinary redirected shell with the variable initially unset and repeat with it set. Require identical normalized reports. Confirm a deliberate order or content change still fails.

## Build and verification gates

1. **Rebuild both BOX targets.** Use the [pinned toolchain](../../../qualification/E9/SOFTWARE.md#build-and-regression), `display/build.sh` and the [trace build procedure](../../../qualification/E9/bench/first-article/trace/README.md#rebuild-without-device-access). Re-review hook locations and the sketch pin in `trace/stage.py`. Regenerate and verify the observer profile with `trace/identify.py`, its embedded ELF identity, staged sources and binary. Perform two independent clean builds of each target and compare corresponding artifacts. Preserve separate image roles and unchanged partitions. Update the issued dashboard binary, bench binary, checksums, build records, run template and live examples together. Reject mismatched image/role combinations. If a toolchain is missing, seek the existing pinned setup and finish other work. Do not claim local closure or publish a mismatched source and binary pair.
2. **Use a successor gate.** The historical `tools/verify910.sh` and nested `tools/verify99.sh` deliberately freeze earlier dashboard trees. Preserve them for historical replay. Provide a successor verifier with integrated and challenge modes pinned to the E9.10 commit and tree above. Audit the exact changed paths and narrowly allow the reviewed display delta and required dependent evidence. Check frozen paths against the actual baseline. Never bypass the old freeze with a blanket exclusion or substitute baseline passes for checks on the new candidate.
3. **Retain coverage.** Run the normal host suite on the successor, including all 18 inherited decisions and reasons, nine original and 64 additional PPS controls, 34 prior challenges, 67 E9.10 observations and 35 E9.10 challenges. Preserve archived expectations. Document any intentional supersession, link old and new assertions and keep all unaffected results exact. Keep the 1,205-hash inventory as the baseline. Regenerate and fully verify the candidate inventory before and after. Follow the [report recipe](../../../qualification/E9/VERIFICATION.md#updating-host-reports), including the sibling E8 inputs. Add identifiable new observations, independent negative controls and a dedicated challenge suite. Update the evidence register, documentation and operator-facing templates.
4. **Converge on one commit.** Commit a candidate locally. Use two fresh detached worktrees at that exact SHA and fresh output directories outside the checkout. Run integrated and challenge passes, compare normalized reports, check Git cleanliness and inspect diffs. Exercise a full synthetic acquisition, rejection, corrected retest, fresh I06 then I07 and manual review. Challenge at least one independent boundary per repair. For any related failure, save the reproducer, fix the cause and repeat both passes on the new candidate. Avoid unrelated changes and open-ended cosmetic iterations.
5. **Publish once locally complete.** Record tested SHA, exact commands, tool versions, hashes, failures, final results, unresolved external evidence and next action in `CLOSURE.md`. Update [CURRENT](../../CURRENT.md). A final documentation-only commit may point at the verified candidate. Confirm it changes only handoff records and preserves the tested engineering tree. Fetch, review the outgoing commits, integrate compatible upstream changes and rerun both passes if the implementation changed. Use a normal fast-forward push only.

~~~bash
set -euo pipefail
branch=design/asc-r2d-e9
git fetch origin "refs/heads/$branch"
git merge-base --is-ancestor FETCH_HEAD HEAD
git diff --check FETCH_HEAD HEAD
git log --oneline FETCH_HEAD..HEAD
git diff --stat FETCH_HEAD HEAD
git push origin "HEAD:refs/heads/$branch"
git fetch origin "refs/heads/$branch"
git merge-base --is-ancestor HEAD FETCH_HEAD
git rev-parse HEAD FETCH_HEAD
~~~

Report the tested and published SHAs, remote verification, closure for all four findings and remaining physical work. Stop after verification of publication. If a real blocker remains, preserve the checkpoint, state the specific missing dependency and completed work, and withhold a completion claim. Physical measurements stay pending and do not prevent publication of a locally verified software candidate.
