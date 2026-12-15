# Calibration and first-article evidence

Paths start in `rev2/qualification/E9`. Keep physical use blocked until the fixture, contact clearance, cutoff and instruments have been commissioned. Simulated exercises must remain separate from per-unit records.

## C1 · Measure excitation with both trim relays open

[Commissioning evidence](evidence/commissioning.txt) shows that 38 of 170 modeled operating voltages, 4.920–4.957 V, fell below the measured EXC interval. At 4.920 V the station selected a 42 kΩ bottom shunt for `normal`. The lowest measured excitation was 4.955251 V. Actual unit yield remains unknown.

1. In `station/calibrate.py`, `station/trim.py` and the fixture interface, distinguish the adaptive midpoint from an explicit unshunted state. Preserve the five-level sweep. Add an operation that opens K1 and K2, verifies contact feedback and allows a bounded SIG stimulus independently. Abort on stuck contacts. Retain unloaded sensor ports, break-before-make switching, continuous independent metering, hardware trip, watchdog and final shutdown.
2. Record the initial open baseline at TP505 relative to TP504. Preserve the EXC-first sequence, guarded single-use `CAL REF` and runtime excitation protection. After fitting, use a fresh metered reference to check the open baseline against the stored conversion without bypassing runtime guards. Include that residual in the proposed bound before verification. After the proven reboot, repeat with both contacts open, 2.5 V nominal SIG, the independent signal meter and fresh `CAL RAW` pairs. Compare against the measured baseline and simultaneous meter readings. Require three settled readings within 1 mV, fresh timestamps, rail limits including uncertainty and no interlock trips.
3. Log shunt state, raw inputs, measured values, signed errors, spread and uncertainty. Preserve raw span, save/readback, 1–25 mV error bounds and the nominal combined ratio limit of 0.006. Fail if post-reboot results exceed saved bounds. Do not widen a saved bound to pass a retest. Require measured coverage over the claimed operating range. If necessary, reselect fit endpoints within the existing guardrails or restrict the claim to independently validated points. Qualify loaded operation separately with the intended loom and loads.

Port [the injected offset test](probes/commissioning.py) into `station/corners.py`. The 5 mV perturbation below 4.94 V produced a 6.37 mV miss against a 2.825 mV bound. Require rejection or a validated corrected fit. Retain all 170 baseline cases and 10,880 endpoint pairs, including stale, supply-fault and unauthorized runtime controls. Report any newly rejected operating range explicitly.

## C2 · Prove the reboot and retained data independently

A no-op `fixture.reboot()` retained RAM and passed revision 6 and CRC 7CF7F595. In `station/calibrate.py`, defer resetting timestamp history until the reset is proven.

- Expose the existing `wired::bootIdentity()` from `firmware-source/firmware/rev1/cca_telemetry/src/protocol/ports.cpp` through a read-only J201 command. Update `cca_telemetry.ino`, `station/uart.py`, host stubs and tests together. Keep the six-line `CAL SHOW` frame intact. Require a bounded, complete reply with a fresh request token, unit identity and full boot ID. Reject stale, ambiguous, zero or missing identities.
- Require a stable boot ID through the six writes. Isolate outputs, save the pre-cycle readback, cycle DUT power and capture rail collapse and recovery on the commissioned fixture. Reconnect, verify a changed boot ID and the same serial-to-MAC binding, firmware, profile, model, revision, CRC, endpoints, fits and bounds. Repeat the sweep without writing again. Preserve both IDs and the power trace reference.
- Test normal NVS reload, no-op reset, replayed reply, wrong DUT, unexpected intermediate reboot, corrupt retention and lost acknowledgment. Quarantine failures, preserve partial-write evidence and verify outputs off on every exit. An in-memory reset test cannot qualify physical persistence.

## Q1 · Enforce retention coverage across interval boundaries

In `bench/first-article/inspect_run.py`, `retention()` chooses the width limit from the interval start. [The checker](evidence/probe_first.txt) accepted a one-second window spanning −1.10 to −0.10 s and a separate 100 ns discontinuity.

- Parse time tokens exactly using decimal arithmetic or integer ticks at the capture resolution. Require contiguous increasing windows, split at zero, correct endpoints and complete acquisition. Record instrument time uncertainty separately. Reject gaps, overlaps, duplicates and out-of-order rows.
- Apply the 10 ms maximum to the entire first-crank trace, initial discharge and rise windows, and any retained interval overlapping the open span from −1 to +1 s. Elsewhere allow at most 1 s. Check overlap with both endpoints. Test exact boundaries, coarse crossing bins and one tick beyond each limit.
- Preserve min/max extrema, valid charge and removal transitions and finite positive voltage uncertainty. Use the lowest outage voltage minus uncertainty over 1,800 s after 300 s powered. Exactly 2 V passes, any lower bound below 2 V fails. The two-second charge and ten-second first outage remain characterization only.

## Q2 · Check synchronized observations and measurement precision

Update `limits()`, `inspect()`, `run-template.json`, `record.csv`, ITP, ATP and tests together. Keep raw values, units, timestamps, uncertainties and conservative bounds separate.

- Compute F1 current from aligned branch samples. Use exact decimal or integer µA comparisons. Accept 0.71 + 0.90 = 1.61 A at the arithmetic boundary. Include asynchronous peaks whose simultaneous maximum is smaller than the sum of separate maxima. Reject physically inconsistent bounds. Apply P3 independently to charging and steady leakage.
- Reconcile simultaneous board and remote differential excitation with measured supply drop plus return rise. Preserve the 95 mV maximum including uncertainty, 4.90–5.10 V board range, 4.75–5.25 V remote range and 75 mA continuous total limit. Reject a constant 5.10 V board and 4.75 V remote claiming 95 mV. Pair samples before taking extrema.
- Link changing pressure samples to decoded batches and camera observations over the same time window. Count unique delivered changes, exclude redraws and handle boundary frames explicitly. Require both rates ≥20 Hz. Flag 30 distinct updates/s from 20 source batches/s unless reconciled. Preserve acquisition-to-visible latency and drops.
- Bind calculations to identified capture channels, timing, unit, instruments, image hashes, calibration record and reviewer. Keep missing evidence blocked. Preserve raw files and hashes. Success must remain `MANUAL REVIEW REQUIRED`.

Add [CLI cases](probes/probe_first.py) to `bench/first-article/test.py`. Exercise valid structured fixtures as well as one-fault variants so a missing artifact cannot mask an arithmetic failure. Run `python3 station/test.py`, `python3 station/corners.py`, `python3 bench/first-article/test.py` and `bash tools/test.sh` on the revised candidate. Publish the test dispositions separately from pending physical evidence.
