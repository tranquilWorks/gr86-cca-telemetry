# GR86 Rev 2 · E9.10 independent review

16 December 2026 · [Handoff 2402935](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/2402935af858844291e6a80098c7eb924db0ef34) · [Engineering b6453ea](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/b6453ea8239eed36d42f84e810bb4f9b973106d3)

**Keep the PCB frozen. Proceed with supplier review and quotation. Hold the order and release.** All four E9.9 failure cases are addressed in the host checks. The most consequential new finding is the dashboard's visible pressure expiry. Resolve it before relying on A06. No new PCB fault emerged from this review.

Both revisions have the same E9 Git tree, `df57ad0b23aa43ac29aba136e0addc989c912bec`. The four handoff files contain review material only. Production hardware design files, assembly data, firmware and images stayed unchanged from E9.9. The GR86RX10 image is for characterization only.

## What closed on the host

| Previous finding | Independent result | What still needs real evidence |
|---|---|---|
| First durable SD record | Reproduced the original early admissions. E9.10 rejected sync claims 25 or 40 ms after mount. A 2.078020 s recovery reached manual review and a 5.178020 s recovery failed. | Capture the original F1 crossing, power, bus, UART and post-interruption card contents. Time automatic recording and BLE independently. |
| Unobservable receiver timing | The two public traces conceal 1,914 different internal ages. E9.10 checks the separate observation run. All eight staged sources, the bench image digest, its embedded ELF identifier and the partition digest match the profile. | Compare issued and bench applications on the same BOX. Measure clock fit, instrumentation overhead and optical behavior. The Arduino target was not independently rebuilt here. |
| Reused approval after retest | Reused 08:00 and new 11:00 decisions failed for a noon retest. Qualification at 12:30 followed by review at 13:00 reached manual review. | Confirm actual independent identities, custody and signatures. |
| UTC and certificate dates | Replayed the previous Phoenix date error. The new host cases and 48 additional simulated checks across Phoenix, UTC and Tokyo gave the expected results. | Establish trusted UTC, certificate dates and real shutdown behavior. |

## Remaining work in priority order

### 1. Budget for visible expiry on the powered BOX

[Age check](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/display/dash/dash.h#L21-L26) · [View](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/display/dash/dash.ino#L21-L40) · [Refresh task](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/display/dash/dash.ino#L79-L85) · [A06 optical rule](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/bench/first-article/box_runs.py#L7-L21)

The last oil sample can be judged valid near age 250 ms. The display checks it once per 30 ms refresh. In the phase 9 example, the dashboard requests a numeric value at 249 ms and STALE at 279 ms. The user can see the old number after the specified deadline.

The host probe compiles the issued view function, Dash logic and encoder. It supplies a valid final six-channel batch with 5 ms source age, 250 kbaud framing, 300 µs of loop time and 80 µs of service. Traffic then stops. It models an ideal 30 ms schedule at 30 integer-millisecond phases with no rendering or panel delay. The display requests STALE at 250–279 ms. Of these 30 cases, 29 are already later than 250 ms and all 30 fail the actual recovery gate with the fixture's 8 µs combined uncertainty. The script substitutes the observed relative ages into the existing recovery fixture. This demonstrates a timing counterexample. It cannot estimate a field failure rate or determine panel latency.

**Closure.** Keep the 250 ms visible requirement unless the owner approves a revised requirement. A dashboard-only firmware revision should suppress the number early enough to cover the longest wait for a refresh, scheduler delay, drawing, scanout, time quantization and measurement error. The ideal refresh alone consumes up to 30 ms of that budget. Do not treat 220 ms as a verified threshold. Avoid false dropouts under the healthy loaded stream. Cover repeated equal values, frame loss just after refresh, heavy load, clock wrap and rapid reconnect. Require the first confirmed invalid optical result, measured from the source with uncertainty, to be at most 250 ms. Check issued and instrumented build identities and regenerate the dependent evidence if the sketch changes.

### 2. Separate loss of traffic from loss of power

[Display supply](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/HARDWARE.md#L34-L36) · [Recovery procedure](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/bench/first-article/trace/README.md#L48-L52) · [Synthetic fixture](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/bench/first-article/box_test.py#L98-L111)

The screen takes power through J705 on a separate protected branch sharing the F1 input. A complete F1 interruption can extinguish the screen before it can draw a warning. The checker currently accepts only three named invalid messages before supply return. Changing just the message to DARK fails the same timing case.

**Closure.** Retain both HELLO-relative cases. When the display stays powered during a link interruption, require measured optical invalidation as above. For an actual F1 outage, correlate J705 voltage, camera, link and logger restart on one clock. Require proof that the stale number disappears within the allowed interval. Only accept darkness as an outage observation with corroborating power and optical evidence. A black or hung screen with healthy power must fail. Verify no old value reappears, three clean conversions precede fresh pressure, the logger boot changes, and automatic rejoin shows the correct new value. Retain a distinct outcome for missing or ambiguous evidence.

### 3. Reconcile SD retry counters after a contact interruption

[Worker](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp#L449-L465) · [Attempt reconstruction](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/bench/first-article/inspect_run.py#L302-L327) · [UART comparison](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/bench/first-article/sd_start.py#L169-L174)

The compiled worker increments seated retries as it enters the 500 ms wait after a mounted timeout. An opening 25–75 ms after switch-off cancels the slower remount. The worker therefore reports one seated retry, zero slower attempts and a 20 MHz remount. On a matching synthetic trace the inspector rejects those counters. Changing only the reported seated count to zero and renewing fixture integrity lets it reach manual review.

**Closure.** Reconstruct entry into backoff separately from attempts at the recovery clock. Check the original error and measured contact history around the decision. Test stable seating, opening before entry, opening during the wait, completion, remount failure and an ambiguous edge. With unambiguous inputs the compiled counter tuple must reconcile and a changed count or error must fail. A real contact fault may still warrant a quality hold. Preserve the original five-second recovery origin. This finding concerns evidence interpretation and does not demonstrate loss of stored data.

### 4. Make the verification command reproducible

[Runner](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/tools/verify910.sh) · [Progress output](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/desktop/test_late.py#L28-L35)

Both published commands returned failure in a standard redirected shell here. All decisions matched. Python buffered five parent-process progress lines while child-process output went straight to the log. The two normalized logs agreed with each other but differed from the archive in that one block. Running the individual test with and without buffering reproduced the exact two orderings.

**Closure.** Set `PYTHONUNBUFFERED=1` in the verification entry point before starting the host suite, or explicitly flush the parent lines. Keep the strict comparison. Recheck from ordinary clean shells with the variable initially unset. Record both runner exit codes and transcript digests.

## Order and test decisions

Obtain the supplier's actual build stack and tolerances, coupon and fixture disposition, exact allocation, full quote and independent I01 decision for the intended prototype lot. The recorded historical partial material costs already exceed the stated allowance. No supplier availability, pricing, purchase or physical qualification was established here. Retain the intended allocation of 356 SMT and 10 factory manual placements, with only U401 installed by the owner.

Prioritize the existing cold-return and combined-load measurements on authorized first articles, then recording and BLE recovery from the original F1 crossing, screen behavior, and the remaining ITP and ATP. The accepted crank reset remains compatible with the design goal if recovery is autonomous and the missing interval is visible. Keep independent A09 review open.

## Reproduce the added probes

Use Python with assertions enabled on Linux, a C++17 compiler and the repository's [host prerequisites](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/qualification/E9/VERIFICATION.md#e910-reproduction). Extract the package outside the checkout. Set REVIEW to its absolute path. Start in the repository root at the handoff revision.

~~~bash
export PYTHONDONTWRITEBYTECODE=1
cd rev2/qualification/E9
python3 "$REVIEW/identity.py"
python3 "$REVIEW/expiry.py"
python3 "$REVIEW/sd_bounce.py"
PYTHONPATH=station:bench/first-article python3 "$REVIEW/utc.py"
~~~

Each probe has a companion text result. The SD probe adapts only synthetic fixtures in a disposable copy. The dashboard probe stubs the receive queue, glyph renderer and LCD. The station probe uses a simulated adapter and clock. The KiCad 10.0.8 ERC and DRC reports include the existing excluded U153 PG warning and the project's ignored checks. These checks do not establish assembly yield or manufacturing approval.

## Full verification record

I reproduced the E9.9 baseline with the pinned runner. At the engineering SHA, I ran the [published two-worktree procedure](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/2402935af858844291e6a80098c7eb924db0ef34/rev2/reviews/CURRENT.md#reproduce-from-the-repository-root) first with the default redirected output and again with the following additional setting in two fresh worktrees.

~~~bash
export PYTHONUNBUFFERED=1
~~~

Both runs with the setting exited successfully. The 659-line transcripts matched the repository after the runner's standard test-duration normalization. Both normalized SHA-256 digests were `27a72be3f7c241b70cb23d5720c67fd9f63d414c890eb9bd1269076064a3b614`. The four driver logs preserve the default failure and successful repeat. The default diff headers omit temporary directories.

These runs retained 1,205 manifest entries, 18 inherited dispositions with reasons, nine original PPS outcomes, 64 additional PPS controls, 67 E9.10 observations and both challenge sets of 34 and 35 cases. The independent probes above cover behaviors outside those checks.
