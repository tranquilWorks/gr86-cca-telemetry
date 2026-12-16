# GR86 Rev 2 · E9.8 independent review

16 December 2026 · [f450351](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/f450351f9fab14d51c7ec9999a22f79312f80184) · design/asc-r2d-e9 · engineering tree e1be1ca · compared with 07bce86

**Keep the board and both embedded images as the quotation baseline.** Proceed with supplier review in parallel. Resolve the seven items below before relying on the affected tests or promising a verified global timeline. None of these reproductions requires a copper change. Fabrication, A09 and volume release remain open decisions. No source changes were pushed. The review scripts exercise synthetic data only.

## Evidence checked

- Ran both host suites in disposable copies, verified the 1,106 and 1,133 manifest entries before and after, and matched the sorted results of all 18 paired probes to the published before and after records. The two purchasing commands exercise two common input faults. These are 18 outcomes, not 18 separate hardware defects.
- Repeated the independent late-mount, boot-overlap, withdrawal, validation and power probes. The output matched the 51 applicable lines in checks/07b/independent.txt. For F98, used the current coordinates and limit model instead of the old centered-contact script.
- Ran KiCad CLI 10.0.8 ERC and refill DRC with schematic parity under the project rules. No ERC errors. The sole excluded message concerns grounded U153.7 PG. No DRC violation, unconnected pad or parity error. The native design, assembly data, controlled quotation plots, schematic PDF and embedded sources are unchanged. Verified both supplied applications and both partition hashes. The clean embedded rebuilds and full KiCad 9 CAM regeneration are the submitter’s evidence.
- Confirmed revised fixture coordinates and page 20. The 12 µm R1403 inward shift improves the limiting excess above the specified minimum from 7.54 to 19.54 µm at 20 µm total radial registration. Paste clearance drops to 20.54 µm. Total registration of 39.54 µm fails the model. Keep 20 µm as the trial requirement. Require supplier confirmation plus repeat contact, force, support and fillet checks after reflow.

## Fix in this order

Paths are relative to rev2/qualification/E9. A result of MANUAL REVIEW REQUIRED means the automated checks allowed the record to reach the reviewer. The inspector does not release a unit automatically.

### 1. A07 · Separate station and installed-test boots

**Blocks the intended physical sequence.** The station has the DAC on J701 and the sensor disconnected. It records after_boot during the post-cycle sweep, then powers off in station/calibrate.py lines 369–395. The installed 15 ft loom test starts on another boot. The firmware creates a random ID at startup in firmware-source/firmware/rev1/cca_telemetry/src/protocol/ports.cpp line 163. Yet bench/first-article/pressure.py lines 51–55 and CAPTURES.md require the old ID. In installed_boot.txt, the station turned off after boot 2, the unchanged CAL SHOW was read on boot 3, and the eight-point recording was rejected for its correct new ID. The numbers 2 and 3 are simulator values.

Keep the station’s two IDs and shutdown intact. After connecting the installed sensor with power off, start an independently identified test phase. Record a fresh nonce-bound CAL BOOT challenge, CAL SHOW, unit, firmware, calibration counter, fitted maps and CRC. Verify the new identity against GB1 in the uninterrupted GR1 recording and recheck the boot at completion. Compare the calibration to the station result. Never copy a boot token to bypass the check. Review routine.py lines 124–127 for the same assumption. Capture functional tests during the stated boot or bind a separately verified functional boot. Align the templates, custody checks, procedures and positive fixture.

**Close when** a normal station shutdown, reconnection and new boot accept matching evidence. Reject stale challenges, replay of the station recording as a new run, other MACs, changed calibration, wrong firmware, interrupted captures and mid-test reboot. Keep the existing wrong-boot negative control relative to the installed boot.

### 2. P3 · Match a powered contact opening to the worker

In bench/first-article/inspect_run.py lines 150–182 and 218–250 a contact opening with SD still enabled is rejected before the worker can react. The real worker checks the contact in a loop before first access. See firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp lines 337–385. worker98.py compiles that worker using the existing host harness with a 200 ms origin, power logging and a longer observation period.

The switch turned on at 839 ms. The contact opened at 847 ms and the worker turned power off at 849 ms. It detected the card again at 1,001 ms, enabled it at 1,036 ms and synced at 2,069 ms. The honest trace failed. Removing only the opening allowed the unsupported pre-access abort through.

**Close when** the observed opening can precede shutdown by a bounded worker response time with acquisition uncertainty. Require corroborating contact loss for an interrupted pre-access attempt, no later I/O on that attempt, an aligned off edge and at least 150 ms discharge before retry. Preserve the different rules for a failed mount after access with a seated card. Require the original 5 s recovery window. Pass the captured sequence and reject the erased opening, missing off edge, I/O after loss and early retry.

### 3. P3 · Bound BLE by the actual powered cycle

inspect_run.py lines 204–212 compare the radio response against reset and the 5 s limit, without a cycle end. A cycle A response at 2,030 ms passed despite cycle B already showing power off at 1,997 ms.

**Close when** the trace records power validity and reset through both sync and the BLE response, or supplies equivalent independently aligned power-off evidence. Distinguish the first durable sync time from the end of capture. Require each response within its own uninterrupted powered interval including uncertainty. Reject the cross-cycle case and boundary ambiguity. Accept a response after sync within a continuing valid cycle. Keep the 5 s and 5 s plus 1 µs controls.

### 4. T1 · Propagate timing feasibility inside each recording

desktop/reconstruct.py lines 95–121 compare successive usable PPS observations. desktop/trip.py lines 135–136 propagate only the first and last observations per session. Two rejected PPS periods can leave neighboring checks feasible while the retained points as a whole contradict the error budget.

pps_chain.py runs the actual desktop CLI on chained synthetic records with a verified edge bound of 100 µs. In the +1,125 µs case, two intervals add 2,250 µs across a 5,000,000 µs UTC span. The allowed discrepancy is 700 + 5,002,250 / 4,000 = 1,950.5625 µs. The CLI emitted coverage with no review flag. The 77 s example is a constructed inter-session gap. The defect concerns confidence in its timing, not evidence of 77 s of lost real data.

**Close when** one feasible UTC interval propagates through all retained anchors, even across rejected edges within the same clock run, and into subsequent join decisions. Use exact arithmetic for bounds, carry tightened constraints across sessions, preserve valid remounts, and quarantine incompatible clocks. No verified coverage export may survive a rejected join. The nine supplied tests should pass. Preserve the existing three-boot 7,300 / 7,299 µs boundary and unknown-duration behavior.

### 5. S3 · Prove that a failed step was measured again

inspect_run.py lines 705–711 compare only the files cited in each failed row. In retest98.txt all 40 non-traveler artifacts remained byte-identical. Adding the already-present reset_and_bulk to the prior scope_power citation advanced A01 to manual review.

**Close when** a fresh, step-relevant measurement is required against the union of the entire ancestor artifact history, including uncited files. Enforce the required evidence types and acquisition identity for each failed step. A new filename, unrelated document or re-encoded old trace cannot establish a new acquisition. Preserve independent custody review. Test uncited prior evidence, a grandparent replay and a genuine replacement A01 measurement. Keep partial-run and yield controls.

### 6. D1 · Check full RS-485 transmission and decoder age

inspect_run.py lines 424–467 check the batch end relative to the logger resume time. A resume at 59,900 µs passed with the batch already finished at 60,000 µs. The 20-byte header alone takes 800 µs at 250 kbaud, 8N1. The receiver also accepted a reported age of zero despite the transport term in display/dash/dash.h. The wire constants are in firmware-source/firmware/rev1/cca_telemetry/src/protocol/rev1_wire.h.

**Close when** measured transmission start, end, direction and encoded byte count agree with the analyzer and the grant window within uncertainty. Bind each receiver record to its actual frame and reconcile age with the transmitted age plus the dashboard transport and service calculation. Reject both impossible cases. Keep 200 µs corrected guards passing and 199 µs failing. Exercise realistic complete frames, grant wrap, delayed service and the loaded display schedule.

### 7. Q2 · Apply the same isolation criterion during bulk charging

inspect_run.py lines 299–300 require exactly zero measured SD current during an isolated high-current boot ramp. Lines 319–333 and CAPTURES.md instead use uncertainty bounds. At 80 mA bulk charge, a 0.1 ± 5 mA isolated reading failed as write overlap despite an off-state upper bound of 5.1 mA, well below the loaded lower bound of 165 mA.

**Close when** the isolated boot path permits measurements consistent with zero given verified switch-off, no traffic, probe zero and adequate uncertainty separation from every loaded event. Keep missing switch evidence, unresolved overlap and genuine traffic during charging blocked. Preserve the 0.5 mA traffic charging ceiling and the loaded bracket controls.

## Reproduction

Use a trusted checkout at the pinned revision with the usual E9 Linux host dependencies and assertions enabled. Unpack this directory outside the repository. Set REVIEW to its absolute location. From the repository root run the following commands.

~~~sh
export PYTHONDONTWRITEBYTECODE=1
cd rev2/qualification/E9
PYTHONPATH=station:bench/first-article python3 "$REVIEW/installed_boot.py"
python3 "$REVIEW/worker98.py" "$PWD"
python3 "$REVIEW/bench98.py" "$PWD"
python3 "$REVIEW/retest98.py" "$PWD"
PYTHONPATH=desktop python3 "$REVIEW/pps_chain.py"
~~~

The last command intentionally exits 1 on E9.8 with four false accepts. The first program prints the contradictory boot decisions. The worker logs use µs. The bench and retest scripts verify the observed E9.8 failures in disposable copies of the project’s test driver. Each script has a matching .txt transcript. Use the default bench command to reproduce the findings. Its --fixed option expects every disposition to be corrected. When the capture schema changes, port these cases to the updated fixtures and retain equivalent conditions. The scripts are review probes, not physical test data.

## Release boundary

Repeat the full E9 host tests and controls, check regenerated manifests, and keep the controlled PCB and application hashes stable unless a separate design change is justified. Review the inspection procedures in physical order from a cold start. Keep the manufacturer’s stack, artwork, fine clearances, assembly, tooling and allocation decisions under [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52). Historical partial material costs of $109.15 per start for 25 and $97.30 pooled for 50 exceed the $96 allowance before 41 material prices and 13 services. They are not live quotations. The baseline calls for 356 SMT and 10 manual factory placements, with only U401 installed by the owner.

Physical tests remain outstanding. Prioritize the 12 V cold return with the modeled 49.49 mV reserve at −20 °C, D101 and SENSE timing, rail and SD current under load, automatic recording and BLE recovery, installed calibration and actual screen operation. A crank reset is permitted. The recovery timeline must show a measured gap or an explicit unknown. No physical compliance or production readiness is claimed.
