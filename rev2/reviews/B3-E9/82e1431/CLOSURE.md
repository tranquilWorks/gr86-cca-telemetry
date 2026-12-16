# E9.5 corrective work and closure criteria

16 December 2026 · [Baseline 82e1431](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/82e14313a58ed985d8653a61fa596f08acf60168/rev2/qualification/E9) · [Review and engineering calculations](README.md) · [Action register](ACTIONS.csv) · [Recorded replay](results.txt)

**Keep the existing board as the comparison baseline.** Resolve the demonstrated software and inspection defects first. Evaluate the fixture, current profile and supplier limits in parallel. Change copper or components only when a verified constraint calls for it. A crank reset is acceptable. Failed recovery or a falsely continuous time history is a failure.

## How to execute

1. Start from the branch tip containing this handoff. Before changing the design, run the baseline replay below. If work has already advanced, pass an unmodified 82e1431 checkout to the same replay. Preserve this directory as evidence. The trial implementations run in disposable copies.
2. Copy [ACTIONS.csv](ACTIONS.csv) into the successor’s evidence directory, for example `rev2/qualification/E9/checks/82e/ACTIONS.csv`. Keep the IDs. Reproduce each defect with the original code, add the assertion to the relevant maintained test and correct the production path. When a case is already fixed, link the test proving it.
3. Track **local result**, **supplier result**, **bench result** and **independent disposition** separately. Replace OPEN or PENDING with PASS or FAIL only with a tested revision and durable evidence. Use BLOCKED for unavailable evidence or N/A with a written rationale when a column is inapplicable. A failing synthetic control is expected only if the correct diagnostic is observed. A successful baseline replay is not a successor pass.
4. Complete all possible local work even when external evidence remains pending. For each open item record the exact missing data, next owner and decision it blocks. Archive raw captures and signed originals. Regenerate derived summaries rather than editing them. Prioritize T1/T2, C1/C2 and Q1 before trusting trip data or qualification reports.

Run from the repository root on a trusted checkout with Python 3.12, C++17, assertions enabled and the project host prerequisites. Use a disposable copy for the maintained suite because it regenerates evidence.

```sh
review=rev2/reviews/B3-E9/82e1431
python3 "$review/replay.py" . > /tmp/gr86-e95-baseline.log
diff -u "$review/results.txt" /tmp/gr86-e95-baseline.log
```

After porting the regressions, run the successor suite in the copy.

```sh
cd rev2/qualification/E9
sha256sum --quiet -c SHA256SUMS
bash tools/test.sh
sha256sum --quiet -c SHA256SUMS
```

The local tests compare a candidate against a pinned starting point. Never point a baseline-only failure assertion at corrected software and treat its failure as a regression. Use the `--fixed` GPS assertions or port the expected results. For other probes use the criteria below. Keep a failing control for each cause. No order, supplier submission, hardware operation or sign-off is authorized by this document.

## Decision sequence

| Decision | Evidence needed |
|---|---|
| Local engineering handoff | V1 with tested changes, reproducible failures or passes and explicit outstanding evidence. External work can remain pending. |
| Prototype order | Independent I01 review of selected board and assembly, PG, power limits and planned measurements, design-for-manufacture response, stack and coupon plan, fit and fixture feasibility, actual small-lot allocation, quote and funding. Obtain a separate order decision. |
| First-article acceptance | Measured ITP and ATP results on the selected build, including real recovery, retention, calibration, current, display, thermal, USB and waveform evidence. Independent disposition of the sealed run. |
| 25-unit lot | Accepted engineering evidence, supplier allocation, cost and test capacity for that lot, then the per-serial route in V2. Recheck before the second lot. |

Use the [inspection plan](../../../qualification/E9/bench/first-article/ITP.md), [acceptance procedure](../../../qualification/E9/bench/first-article/ATP.md), [capture instructions](../../../qualification/E9/bench/first-article/CAPTURES.md) and [supplier issue #52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) with the specific corrections below. Retain tests outside the changed scope, including C407 cold versus precharged retention, passive CAN, USB and backfeed. All source paths below refer to the E9 qualification tree. Probe names refer to this review directory.

## 1. Telemetry integrity

<a id="t1"></a>

### T1 · Reject impossible cross-boot gaps

**Desktop** · desktop/trip.py · boot_overlap.py

**Remediation**

For distinct boots of the same unit, add the observed tail after the prior last verified anchor and the observed head before the following first verified anchor. Include intervening unanchored intervals without double counting. Compare the minimum possible elapsed time with the UTC separation plus both endpoint uncertainties. For the current 250 ppm tolerance, reject when (UTC gap + combined uncertainty) × 4001 < total observed span × 4000, using consistent units. Test the equality boundary and both sides. Preserve the existing same-boot continuity tests. Mark incompatible or ambiguous chronology for review and withhold any numeric gap or joined trajectory.

**Local closure**

The 4 s boot control retains the 9.000000 s gap ±700 µs. The 12 s and 35 s cases reject or produce an unknown reviewed gap. A→B→A boot reuse, overlapping sessions, unanchored middle sessions and genuine remounts are handled explicitly. The 0, 1,200 and 4,500 µs CAN queue cases still agree. No unsupported UTC extrapolation.

**Return**

Run boot_overlap.py --fixed against the successor. Save input chronology, manifests, coverage output and tests for omitted intervals.

**External closure**

Correlate real power cycles and remounts to an independent time source before claiming measured gap accuracy.

<a id="t2"></a>

### T2 · Apply delayed withdrawals across lost records

**Desktop and GNSS** · desktop/reconstruct.py · withdrawal_gap.py

**Remediation**

Resolve negative evidence within the same device, boot and mount before building PPS intervals or writing exports. Match date, time of day, epoch and bounded receive time as available. Handle undated GGA conservatively. If the match is ambiguous, mark the affected fixes disputed. Never use positive evidence across a discontinuity to validate a timestamp. Update the emitted decoder identifier to the actual build.

**Local closure**

All eight GZ1/GG1 combinations of loss and rollover suppress the withdrawn position, velocity and UTC. The disputed PPS pair 4–5 disappears and independent 7–8 remains. Unrelated epochs, midnight, wrong date and remount controls stay isolated. CSV, JSONL, plots and trip metadata agree. The 19 file cuts retain 11 supported joins and eight unknown-gap views.

**Return**

Run withdrawal_gap.py --fixed and the seven desktop tests. Archive the exported rows, anchors, manifest build ID and cut summary.

**External closure**

Check dated and undated receiver traces and actual cuts at mount, write, sync and rollover. Preserve older sessions and mark lost time.

## 2. Powered display and data freshness

<a id="d1"></a>

### D1 · Separate a transport batch from a pressure acquisition

**Display and inspection** · display/rate.py · protocol/endpoint.cpp · inspect_run.py · rpm.py

**Remediation**

Preserve urgent RPM, status and alarm updates. Keep each batch ID unique. Permit an identical pressure timestamp only for a fresh repeat with unchanged raw Pa, quality and validity. Retain its original age and count it once. Report total batches, distinct acquisitions, visible changes and missed presentations separately. Update the capture format, ATP A06 and firmware or checker together.

**Local closure**

Feed the real scheduler and GR86 decoder through the production checker with 50 Hz oil and changing 100 Hz RPM. At 4,970 µs service the 98 repeats no longer cause false rejection or inflate throughput. Keep the unchanged-RPM control. Reused time with a 1 Pa change, backward time, stale data, duplicate ID and contradictory flags fail. Genuine invalidation propagates promptly.

**Return**

Save synchronized source, wire and rendered streams with independent counts. Use rpm.py and its --trial mode for comparison. Assert the production path without the trial.

**External closure**

On the Waveshare 28141 BOX correlate source, wire and independent video during CAN, BLE and SD activity. Confirm alarms and expiry.

<a id="d2"></a>

### D2 · Prove display timing with scheduling variation

**Display and bench** · display/rate.py · test_jitter.py · bench/first-article/ATP.md A06

**Remediation**

Exercise nonzero ADC age, changing channels, reconnect, storage stalls, lap updates and real render jitter. If the 1 ms alternate-wake case still drops a frame, adjust scheduling or rendering and recheck age, CPU and bus load. Preserve negative overload controls. Keep the pre-roll and common half-open measurement window.

**Local closure**

All original 145 fixed and six added timings pass. Include the 5,040 µs service, 39,000 µs phase, alternate 1 ms delay that gave 19 changes. For supported loads both streams achieve ≥20 distinct changes in each full second and ≥20 Hz overall for ≥60 s on the changing stimulus. Maximum visible gap and acquisition-to-frame latency ≤250 ms including uncertainty. Guard ≥200 µs. The 21/19 wire and overload controls still fail.

**Return**

Save per-second minima, worst phase, latency and gap, jitter assumptions and failing controls. Keep any unqualified load range visible.

**External closure**

Confirm the claimed envelope on the installed screen with camera pre-roll and bus capture under simultaneous load.

## 3. Pressure calibration and indication

<a id="c1"></a>

### C1 · Bind the actual post-reboot calibration bytes

**Station and inspection** · station/uart.py · station/calibrate.py · CAPTURES.md · review_station.py

**Remediation**

Retain both raw UART replies including delimiters. Hash the raw post-reboot capture used by the unit, plan and every loom row. Define a separate strict canonical parse for pre/post semantic equality. Version the report and update producer, fixtures, traveler and inspector together. Bind identity, nonce, boot change, profile, logger hash, CRC, endpoints, both maps, error bounds and outputs-off status.

**Local closure**

The real host reply with final LF (441 bytes in the baseline example) passes without editing. Its 440-byte canonical form cannot replace the raw capture. Test supported LF/CRLF framing. Reject any raw digest mismatch, truncation, missing, extra or reordered fields, changed calibration, unchanged boot, wrong unit and missing command, reading, residual or retest evidence. The inspector recomputes bounds from paired data.

**Return**

Run an end-to-end command → UART adapter → persisted station file → inspector test and preserve both raw hashes, parsed values and mutation results.

**External closure**

Demonstrate a real power cycle, calibrated instruments and independent readback on the serialized unit. Require I05 open K1/K2 feedback, six writes, paired signed residuals and unchanged readback after reboot.

<a id="c2"></a>

### C2 · Check actual pressure validity independently of accuracy

**Station and firmware** · oil_model.h · station/corners.py · inspect_run.py A07 · review_station.py

**Remediation**

Record actual logger validity, quality, indicated psi and acquisition time with each simultaneously metered step. Use the exact fitted ADC maps and nominal sensor endpoints 0.10/0.90 with sensor_points=0. Compare firmware indication after clamping with independent pressure. Preserve raw ratio and unclamped residual separately. Bind step IDs to preapproved targets, bands and measurement errors.

**Local closure**

The 0.0799 ratio at zero pressure fails even with a 4 psi allowance because firmware flags it invalid. Reject NaN, stale or mismatched observations, missing and ambiguous steps. Valid clamped and interior cases match the compiled model. Preserve 3 and 40 mV rejection, 90 signed controls, 170 sweeps, 10,880 endpoint pairs and the valid 72.99 mA reading. Require electronics ratio error ≤0.006 and installed error including uncertainty within the predeclared limit.

**Return**

Archive paired vectors through the compiled model and the same inspection CLI used by the bench. Record all negative outcomes and the signed target.

**External closure**

Run the full preapproved load × temperature × pressure grid with at least two levels per axis including 0 and 150 psi on the 15 ft loom. Board 4.90–5.10 V, remote 4.75–5.25 V, drop ≤95 mV, load ≤75 mA. Verify contact release and open/short recovery.

## 4. Startup, power evidence and traceability

<a id="q1"></a>

### Q1 · Give the storage worker measurable timing margin

**Firmware and inspection** · recording/recorder.cpp · test_storage_worker.py · qa_replay.py

**Remediation**

Schedule from monotonic timestamps using actual worker entry, last uninterrupted detect and physical enable. Budget clock granularity, drift and two edge errors above each minimum. Preserve 150 ms discharge plus 450 ms guard, 30 ms continuously seated after the later of guard or last closure, then 20 ms from enable before access. Capture new attempt and sync milestones. Reset incomplete attempts without erasing the history.

**Local closure**

Feed the compiled worker timestamps into the actual inspector. The baseline at exactly 630 ms and 20 ms is correctly rejected with 10 µs per edge. Revised traces pass after uncertainty. Early enable, bounce, access before ready, stale retry stamps and the 7.085 s write with a 4 s summary fail. Both cold and restored cycles reach first successful telemetry sync within 5 s of F1 good including uncertainty.

**Return**

Save before/after edge tables, uncertainty calculation and production inspector verdict. Test retry, remount and timer boundaries.

**External closure**

Capture common-clock F1, ignition, SENSE, reset, worker, detect, enable, mount, write and successful sync on the actual card.

<a id="q2"></a>

### Q2 · Prove the claimed load was present

**Power and inspection** · bench/first-article/inspect_run.py · CAPTURES.md · qa_replay.py

**Remediation**

Bind each peak to raw common-clock evidence, a calibrated probe, time window, media identity and corroborating activity such as SD traffic or completed bytes. Distinguish intentional boot isolation from writes. Validate nonempty coverage, alignment, uncertainty, bandwidth and saturation before accepting peak summaries. Keep measured zero distinct from an absent or unresolved signal.

**Local closure**

The all-zero SD trace with 5 mA uncertainty during write, sync and retry fails or is marked insufficient. A genuinely isolated boot can pass. Reject missing phases, inconsistent timestamps, wrong media, clipped or off-window traces and unobserved activity. The derived maxima match evidence for boot, mount, write, sync, retry, reconnect, droop and steady state.

**Return**

Save valid and faulty trace fixtures, activity correlation and a reproducible peak calculation. Do not invent a minimum load to pass this test.

**External closure**

Collect loaded captures for the exact production module, card and display. Apply P1 and P2 limits to measured bounds.

<a id="s3"></a>

### S3 · Verify the entire retest history

**Inspection tooling** · bench/first-article/traveler.py · inspect_run.py · qa_replay.py

**Remediation**

Walk the complete parent chain for partial and full runs. Resolve every declared file within its run, verify bytes and digests, bind identity and scope, and reject cycles or missing links. Preserve a failed parent unchanged. Permit legitimately unperformed steps only under the sealed partial-failure rules.

**Local closure**

An intact failed parent and linked retest reach independent review. Separately delete scope_power, alter reset_and_bulk, alter a grandparent artifact, change record.csv and create a cycle. Every case is blocked. Unpowered I03 FAIL and BLOCKED remain sealable without fabricated downstream records. No automated path releases a unit.

**Return**

Save the parent and child digests, integrity results and separate fault cases for both partial and full parents.

**External closure**

Retain all raw files through rework. A09 stays PENDING inside the sealed record. Sign a separate disposition referencing the exact run digest.

## 5. Board, power and fixture decisions

<a id="h1"></a>

### H1 · Correct the fitted probe envelope before freezing the fixture

**Mechanical and test** · tools/fit46.py · tools/toes.py · fixture95.py

**Remediation**

Use the exact REF and supplier drawing for each part. Model R1403 PTFR0603 as 1.60 ±0.20 by 0.80 ±0.20 mm and R1401 RNCF0603 length 1.55 ±0.10 mm. Recompute both toe and shank margins at the actual targets including tilt, registration, fillet, mask, etch and neighbors. Trial moving the R1403 probes outward 25 µm to X 44.100 and 41.300 at Y 71.520 mm. Compare a smaller shank or tighter registration first. Preserve paste and placement unless an actual change is needed.

**Local closure**

The old R1403 targets expose the 50.6 µm shank shortfall versus the >75 µm screen. Each of four candidate points must have positive tip reserve, >25 µm mask/etch reserve, >75 µm shank reserve and >1.8 mm pair spacing under the documented stack of tolerances. Verify plotted apertures, both resistor ends and keepouts. The 75.6 µm trial is marginal. Update target CSV, operator drawing and fixture revision together.

**Return**

Save actual lot drawing references, worst-corner calculations and before/after overlays. An unchanged board with an acceptable fixture is a valid outcome.

**External closure**

Before locking the fixture, agree on contact force, resistance, repeat count and allowable spread. Measure reflowed fillets and repeat contact on all four nets across the registration range. Record every failure. If no fixture solution works, evaluate dedicated paste-free lands and repeat H2.

<a id="h2"></a>

### H2 · Resolve process, artwork and fit exceptions

**PCB and manufacturing** · tools/native.sh · tools/cam_replay.sh · bench/procurement/RFQ.md

**Remediation**

Request a named, orderable six-layer stack with finished copper and dielectric tolerances, etch compensation, via process, annuli, mask web and registration. Obtain specific rulings for the 708 narrow segments, C532.2 at 0.149800 mm, IMU shared mask and separate paste. Establish the impedance solution for both USB routes. If declined, compare an alternate approved stack with targeted routing or land changes. Freeze rules before rerouting. Do not substitute the wide trial or KiCad 10 export automatically.

**Local closure**

Reconcile native design, electrical netlist, Gerbers, drill, mask, paste, D-356, placements and all hashes. No unreviewed opens, shorts, unmatched or unprobed groups. Zero DRC, unconnected and parity errors, zero ERC errors with only reviewed exclusions. For unchanged artwork verify the controlled KiCad 9 set, 1,145 pin assignments, 278 nets and 860 barrels. Explain any intended delta. Keep the U153 PG correction and U152 enable. Report the unclassified alternate-export groups separately.

**Return**

Archive rule set, proposed stack, drawing, compensation, solver extremes, independent film comparison, both review PDFs, exclusion report and orientation review.

**External closure**

Before fabrication obtain written process and stack acceptance and an agreed coupon plan. On first articles require 81–99 Ω for both 90 Ω differential coupons, both USB orientations and approved fit of C407, U401, J705, harness and test tools. Reject unapproved CAM substitutions.

<a id="p1"></a>

### P1 · Demonstrate the proposed power profile

**Power and embedded** · tools/power95.py · power.py · A01/A06/A08

**Remediation**

Retain the 0 dBm readback checks and verify the active link. Model simultaneous worst loads, efficiency, input, thermal path and uncertainty with J401 empty. Preserve the 360 mA control and separate the 544–816 µF tolerance range from the 1,432.08 µF sensitivity. If limits fail, first identify the measured contributor. Evaluate narrower supported media or load scheduling, then supply redesign if still necessary. Requalify any changed operating envelope.

**Local closure**

At 240 mA ESP plus BLE, 180 mA SD and 80% efficiency reproduce 811.10 mA settled, 855.85 mA at 816 µF renewed ramp and 890.35 mA at the wider stress. Include the 10 mA modeling allowance once. Retain an explicit failure for unsupported load or efficiency. A modeled current pass never permits renewed charging during writes.

**Return**

Save all input assumptions, per-rail results and sensitivity controls, including loaded RF range and exact media test plan.

**External closure**

Measured upper bounds including error must meet ESP plus BLE ≤240 mA, SD ≤180 mA, U121 ≤930 mA, main ≤0.80 A, screen ≤0.90 A and combined ≤1.80 A. Both converter efficiencies ≥80%, U121 local ≥8 V in regulated operation. Verify ≤60 °C ambient, ≤43.4 °C/W modeled thermal path, ≤125 °C junction and C206 ≤105 °C under enclosed simultaneous load.

<a id="p2"></a>

### P2 · Bound supervisor release and reservoir settling

**Power and validation** · tools/sense.py · tools/bulk.py · bench/first-article/CAPTURES.md

**Remediation**

Retain both stack calculations and the old 3.20 V sensitivity. Capture 3V3 source, local SENSE to its own return, VDD, MR, reset, C206 branch components and SD timing on one clock. Separate bleed, leakage, residual charging and measurement uncertainty. Verify the 68 nF timing extrapolation on hardware. Check renewed charging after a droop separately from initial startup.

**Local closure**

All supported rising and falling margins stay positive after tolerance, path, ripple and return losses. Under the existing 3.28 V floor reproduce approximately 31.43 mV rising and 76.91 mV falling minimum reserves. Reject missing dwell, early release and any renewal during writes. Preserve negative controls at the old floor.

**Return**

Save both stack sweeps, timing cases and inspector tests around both edges of each limit.

**External closure**

Regulated DC source ≥3.28 V, upper peak ≤3.46 V and downward ripple ≤30 mV and U202 return difference ≤5 mV. Reset release 180–420 ms after SENSE. Include ≥20 ms stable dwell and timing uncertainty strictly before both 180 ms and release. Require ≤5 mA total at write including error and no renewed charging. Record positive local margins and raw traces.

<a id="p3"></a>

### P3 · Prove recovery after crank or slow power restoration

**Power and logging** · tools/front.py · power.py · qa_replay.py · A01/A08

**Remediation**

Sweep independent resistance signs, temperature coefficients, comparator limits and gate state. With discharged gate, lower feedback resistance can raise the threshold. Distinguish F1-good with ignition, gate conduction, SENSE and reset. If SENSE is already stable at 12 V, validate its preceding history and all guards or reject the trace as incomplete. Do not shift the five-second start time later. Keep cold and loaded D101 drops separate.

**Local closure**

Replicate 74.45 mV reference reserve and the independent adverse-sign screen of about 49.49 mV at −20 °C for a 12 V return. Keep the 18/108 missed restarts under the 1.15 V fixed-drop 12 V stress visible. Require all claimed profiles to restart. Test early stable SENSE, unstable SENSE, dips and repeated ramps. Distinguish a failed start from a fresh attempt.

**Return**

Record margins, actual state transitions and failure cases at 12, 12.5 and 14 V with slow and fast return. Document unsupported conditions.

**External closure**

At 12 V the current claim requires ≤0.75 V low-current D101 drop before release. Check the 1.15 V loaded and ≥12.5 V cases. Allow ≤1 reset per dip, none at steady input. Require automatic mount, recording and BLE within 5 s including uncertainty, display rejoin, and correct global-time gap or explicit unknown. Retention and cold recovery remain separate A02/A03 tests.

## 6. Supplier and production controls

<a id="s1"></a>

### S1 · Prevent duplicate supplier reservations

**Procurement tooling** · bench/procurement/lots.py · lot_edges.py

**Remediation**

Normalize controlled issuer identities before comparing reservations. Check pooled and separate schedules for overlapping supplier/reservation keys and signed source digests before grouping by MPN. Allow one document to cover several lines within its authorized schedule. Preserve legitimate documented A/B splits and independently validate signatures.

**Local closure**

The pool cannot reuse lot A or B proof for a different MPN. Reject duplicate, renamed, relabeled, expired, out-of-scope and oversubscribed allocations. Keep legitimate multi-line documents valid. An A/B split must share reservation, quote, original digest and approved split ID. Each lot has allocated = buy including loss and excess. The sum matches confirmed quantity.

**Return**

Replay all three 169-row schedules, valid splits, alias cases and the cross-material counterexample. Preserve the returned signed bytes unchanged.

**External closure**

Purchasing verifies issuer authority, allocation, lead time, exact suffix, date code, packaging and terms for the selected option. A listing or a file hash alone does not reserve parts.

<a id="s2"></a>

### S2 · Enforce the selected assembly split

**Manufacturing and purchasing** · bench/procurement/quote.py · split.py · assembly/ · lot_edges.py

**Remediation**

Compare approved_route with the controlled population for each reference. Resolve supplier sourcing separately from physical assembly. Default to factory sourcing or approved factory consignment for every position except U401 PA1616D. Only after documented factory sourcing failure and explicit approval may up to two of C407, R122 and R123 move to owner installation. Regenerate every affected file as one split.

**Local closure**

Default 356 SMT + 10 factory manual + 1 owner = 367 unique placements. Reject owner routing for all factory positions, unauthorized references and >3 owner placements. Test all seven permitted populations against BOM, CPL, SMT, manual, owner, quote, traveler and both paste layers. No powered test while either feedback resistor is absent.

**Return**

Archive population diff, stencil proof, route-validation tests and selected split identity.

**External closure**

Require assembler agreement to the exact placement and manual operations. Verify R122/R123 values, joints and feedback continuity before power. Record actual owner time and exceptions.

<a id="s4"></a>

### S4 · Establish repeatable cost and sourcing for 25 twice yearly

**Purchasing and product** · bench/procurement/README.md · RFQ.md · validate.py · issue #52

**Remediation**

Resolve the 17 uncoded factory lines covering 20 placements and all 41 lines omitted from the historical subtotal. Prioritize C907, U101/U1103 and R1205, plus F101, R513/R523 and U152/U153 for 50. Obtain lifecycle and sourcing evidence. Qualify any alternate electrically and mechanically before changing the BOM. Compare two independent starts six months apart to a pooled 50 with carrying and excess cost.

**Local closure**

Reconcile 169 rows for each schedule to the selected split. Quantify every shortfall and unknown. Keep historical $109.15 per start at 25 and $97.30 pooled as partial figures. Include PCB, materials, setup, assembly, manual work, programming, calibration, testing, expected yield, scrap, rework, tax, freight and packaging. Missing inputs cannot count as zero or produce a pass.

**Return**

Save dated quote comparison, affected references, lifecycle and alternate decisions, test labor and yield assumptions. Distinguish known costs from unresolved ones.

**External closure**

Require fully supported costs ≤$96 per start under the current model or a separately approved economic revision. Funding and accepted supply for the selected schedule are necessary before lot authorization.

## 7. Return package and production decision

<a id="v1"></a>

### V1 · Reproduce the complete successor

**Integration lead** · tools/test.sh · VERIFICATION.md · checks/234/ACTIONS.csv

**Remediation**

Move the new assertions into the maintained tests. Wire them into tools/test.sh. Preserve the original baseline probes. Rebuild both images from the documented toolchains, reconcile identity, partitions, decoder and calibration schema, then refresh hashes, reports, drawings and the review index. Separate intended deltas from regressions.

**Local closure**

A clean disposable checkout reproduces the failing baseline and the corrected successor using its production code. All maintained tests and negative controls pass. Image identities, manifest, station, screen and traveler match. If CAD changed, repeat H2. Explicitly mark skipped or unavailable tests. No assertion weakened solely to obtain a pass.

**Return**

Return the branch, exact tested commit, clean commands, tool versions, raw logs, before/after cases, changed files and completed ACTIONS.csv. Include failures, limits and proposed operating restrictions.

**External closure**

Independent review reconciles evidence and remaining holds before a prototype, qualification or lot decision.

<a id="v2"></a>

### V2 · Separate lot qualification from per-unit acceptance

**Manufacturing and quality** · bench/first-article/ITP.md · ATP.md · CAPTURES.md

**Remediation**

Keep the full inspector strict. If adding a routine station route, implement a separate serialized check linked to an immutable signed qualification digest. Key it to lot, design, stack, stencil, parts and date codes, firmware, decoder, enclosure, loom, media, fixture, instruments, method and supported load.

**Local closure**

Test a valid serial, wrong lot, expired calibration, changed build, broken hash, substitution, rework and a new lot B. Reject invalid or missing links. Repeat affected qualification after changed inputs, drift, excursions or unexpected failures. A per-unit record cannot grant type approval or inherit the previous lot automatically.

**Return**

Return the first-article versus unit matrix, invalidation tests, station sequence, operator minutes, yield and rework accounting.

**External closure**

Apply I01 to each lot, I06 and A01–A08 to representative hardware and I02–I05 plus I07 to every serial including calibration, startup, storage and live display. Require independent A09 disposition. Preserve failed records. No 25-unit authorization on software evidence alone.
