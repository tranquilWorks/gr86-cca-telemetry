# GR86 E9.9 independent review · 16 December 2026

[Published handoff 0192b7f](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/0192b7ff40c137b9eee9db5f14eca1620d07cc29) · [Engineering 8b52eba](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/8b52ebaef3b15c189dbb528908d01982dbb28f7e) · design/asc-r2d-e9

**Decision.** Retain this board and both issued binaries as the quotation baseline. All seven E9.8 cases closed on the published implementation. Four more practical issues remain in how a physical run will be measured and judged. Resolve these before depending on the affected first-article results. No board failure or automatic release occurred. Supplier review can proceed in parallel. Ordering remains on hold.

## Independent results

- Verified that the handoff changes only the review material after the tested engineering commit. Both have E9 tree `1152c42a7e91e36e7ef73e9c1c5e97dcd31a3747`. The supplied PCB, assembly, F98 targets, drawings, films, embedded source and binary images remain unchanged.
- Replayed all seven original failures against the pinned E9.8 history. Ran `tools/verify99.sh` on two separate clean checkouts of the actual E9.9 commit. The integrated and challenge passes both succeeded. Each verified 1,171 file hashes before and after. Both 582-line host logs match the published transcript after normalizing only unittest elapsed times. SHA-256 of each normalized log is `07c9d03ba18197d39d3810a9dc4867c3376e5c862b397b72bda3743b6b84ea3b`.
- All 18 inherited decisions matched the original reasons. All nine PPS cases and 34 extra challenge outcomes matched. The 51 earlier independent checks also matched. A further 64 seeded timing trials on split families, remounts, wrap and two boots agreed with the all-pairs oracle in the repository. It accepted 18 and rejected 46. The timing interval describes a gap between verified observations. Its length need not equal the crank duration.
- KiCad CLI 10.0.8 with zone refill and parity found zero DRC violations, unconnected pads or parity issues. ERC showed zero errors and the one existing excluded PG warning on U153.7. Four firmware and partition file hashes matched the build record. The target rebuilds and full KiCad 9 manufacturing exports are the submitter’s evidence.
- Recompiled the passives model and regenerated all 60 timing refinement rows byte-for-byte. Checked both archived 13,664-row regulator sweeps. Each has 13,632 expected passes and 32 intended failures. These are model results. The full sweeps were checked from the published data.

## Findings and closure

Paths start in `rev2/qualification/E9`. REVIEW below means the inspector allowed a run through its automated checks to a human reviewer. A09 remains separate. All stimuli are synthetic.

### 1. High · First durable sync can be credited too early

The worker records card mount, creates the file, writes and syncs the header, then starts a 1,000 ms timer. It stamps the first durable telemetry sync only after dirty data and that timer. See `firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp` lines 239–249, 304–315 and 412–430. The inspector checks event order and the upper limit, but accepts a first telemetry sync just 25 ms after mount. See `bench/first-article/inspect_run.py` lines 217–227 and 314–320.

| Synthetic cycle B | Timestamp from F1 good including the two edge errors | Inspector |
|---|---:|---|
| Card mounted 4.170 s after F1 good and submitted sync 25 ms later | 4.195020 s | REVIEW |
| Same mount with compiled worker sync 1,008 ms later | 5.178020 s | Rejected as late |

`sd_worker.py` delays the mock card by 3.1 s to expose the boundary. `sd_sync.py` exercises the real inspector with the corresponding aligned records. This delay is a deliberate stress input. It does not predict normal SD performance.

**Repair.** Reconcile the preserved UART attempt and first synced-data stamps with the aligned capture. Reject impossible elapsed times using the worker’s actual timer origin, tick quantization, drift, clock mapping and measurement uncertainty. Measure from the same attempt’s mount, never from a late first data write. Do not count header sync or write completion as durable data. Keep the 5 s upper limit.

**Close when** the honest worker trace agrees with the decision, the 25 ms and 40 ms examples fail for the correct reason, and mismatched UART and capture data fail. Cover a legitimate slow first write, a mount near the deadline, corrected 5 s equality and 1 µs over. Preserve both the powered contact bounce and the failed-mount retry tests.

### 2. High for first-article execution · Dashboard timing inputs lack a demonstrated acquisition path

`bench/first-article/CAPTURES.md` lines 83–87 and `rs485.py` lines 76–83 require the time of the receiver call plus internal loop lateness and service time for each logger packet. The issued `display/dash/dash.ino` lines 87–103 use those values internally. They do not export them. The inspector pins the issued display image.

`display.py` uses the supplied C++ receiver harness twice, with 300 µs and 400 µs loop lateness. Both satisfy the inspector when supplied their internal observations. All 3,564 wire packets, turn records and simulated presentations were identical across runs. All 1,914 decoded ages differed by 100 µs. Inferring the missing fields from wire and camera data alone is underdetermined. No actual panel malfunction was demonstrated.

**Repair.** Document a measured receiver trace path with a common timebase and quantified perturbation. If the issued image cannot be observed directly, use a separately hashed, instrumented characterization build with explicit evidence scope. Keep a distinct issued-image acceptance test for externally measurable bus, display and recovery behavior. Do not substitute the characterization hash or invent internal timings for the production image.

**Close when** the capture procedure, metadata and checker distinguish both evidence types, reject missing, inferred or mismatched traces, and retain the original grant, age, clock-wrap and visible-rate checks. A synthetic round trip can close the software work. Real trace timing and lack of interference still need demonstration on hardware.

### 3. Medium · Retest review can predate the new measurement

A fresh A01 acquisition at noon reached REVIEW with the failed run’s exact 08:00 I07 reviewer artifact and receipt. A separate 11:00 I07 record also passed, as did the valid 13:00 control. `bench/first-article/acquisitions.py` lines 133–139 and 259–270 validate dates and failed-step freshness. The sequence in `CAPTURES.md` also requires the final reviewer to see the completed work.

**Repair.** Invalidate downstream dispositions whenever applicable measurements change. Bind I06 when applicable and I07 to the current evidence set and fresh acquisition identity. Require a defensible sequence after the latest applicable retest. Reject stale or ambiguous ordering without relying on row order alone. Keep A09 independent and allow genuine partial stops.

**Close when** the reused 08:00 and replacement 11:00 receipts fail, the 13:00 review of the current evidence passes to manual review, a changed attachment invalidates the dependent review, and an unchanged historical sealed run still verifies under its original procedure.

### 4. Medium · Station date and traveler disagree after UTC midnight

`station/calibrate.py` line 157 uses the local host date in physical mode. `bench/first-article/phase.py` lines 22–24 and the traveler require UTC. At 18:30 in Phoenix on December 16 the simulated adapter stamped December 16 while the correct UTC record was December 17. Both station replay and phase identity rejected the correct record. This matters for evening work on a Phoenix-configured workstation.

**Repair.** Use an explicit UTC instant for the physical station and certificate checks. Preserve the deterministic simulation date. Define how to handle runs that cross UTC midnight, including the rule for splitting a run if single-day records are intentional. A UTC-configured station avoids the local-time mismatch while this is open.

**Close when** the same instant yields the same decision under Phoenix and UTC host settings, legitimate UTC rollover is handled explicitly, and future or expired instrument evidence stays blocked. Never rewrite the original capture dates.

## Reproduce the observations

Unpack outside a trusted E9.9 checkout with the normal Linux E9 host tools and the adjacent qualification and ASC-R2C dependencies present. Run with assertions enabled from `rev2/qualification/E9`. Substitute the actual archive directory.

~~~sh
python3 /absolute/path/to/GR86_E99_0192b7f_Review/replay.py
~~~

The runner pins the E9.9 manifest, checks all file hashes before and after, and compares each probe’s diagnostic output with the saved text. It uses temporary fixtures and no equipment. Exit zero reproduces this review, including incorrect admissions. Port the scenarios to permanent positive and negative tests when repairing them. The E9.9 harness uses source markers that may change in a later revision.

## Release boundary

Prioritize the two high-impact items before first-article acceptance. Keep the earlier seven repairs and five additional groups covered. Repeat both host passes on the same final commit. Keep the target binaries and PCB unchanged unless separate engineering evidence justifies a change. The 49.49 mV modeled cold reserve, F98 contact fit and 29.65 mA severe-case modeled current reserve still need hardware evidence. A reset during crank remains permitted.

[Issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) covers supplier DFM, the actual stack, coupons, tooling, allocation and funding. Historical partial material costs were $109.15 per start for 25 or $97.30 pooled at 50 compared with $96 allowed, before 41 missing prices and 13 service charges. No live pricing or physical qualification is claimed. No repository changes were made in this review.
