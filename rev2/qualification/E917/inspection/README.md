# E9.17 offline inspection and recovery • HOLD

**Synthetic verification only.** The [inspection forms](../bench/first-article/README.md) intentionally retain the rejected E9.13 reference board hash, its population, profile 7, sealed blank images and inherited limits. They exercise evidence handling. Neither that board nor the editable E9.17 redesign has physical approval. Rebind the forms, images, probes, population, limits and station to the eventual reviewed hardware before any physical test. All 16 [dispositions](../bench/first-article/record.csv) remain BLOCKED. The owner split allows U401 only.

[Operator evidence contract](../operator/SEQUENCE.md) · [Synthetic timing witness](witness-HOLD.json) · [Complete dry log](replay-HOLD.txt) · [Checksums](inspection-HOLD.sha256)

## Reproduce from E917

Use Python 3.11 or later, OpenSSL with Ed25519 support and the existing host C++ test environment. Use ordinary external scratch with room for concurrent private copies and 8/16 MiB captures. No network, production ledger, connected probe or hardware access is required.

~~~sh
unset PYTHONOPTIMIZE GR86_I05_CUSTODY
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c inspection/inspection-HOLD.sha256
python3 -B inspection/verify.py
~~~

[The verifier](verify.py) checks the decoder and frozen witness hashes, regenerates all seven forms in scratch, checks links and replays the eight commands in the log. It compares the complete transcript while permitting the two fresh parent/child history digest values to vary. The host tests regenerate nonces, temporary credentials and archive timestamps. Only `--record` intentionally rewrites the local synthetic log and checksum list, after all tests succeed. `--quick` checks the stored transcript and runs only the form and real gap CLI smoke tests. Never treat the fast check alone as a new full campaign.

The E9.17 branch keeps E916 at tree `934c942140c2ececceabed84948ad58d01eee080`. The [updated E9.16 sibling](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916) supplied the raw A01 archive, station sequencing and boot fixtures. The E9.17 overlay includes that logic locally. It requires no sibling checkout. Compare the [independent cases](../../../reviews/B3-E9/e6a6e9c/INDEPENDENT.md) and [original UTC finding](../../../reviews/B3-E9/8d9e71d/INDEPENDENT.md). Do not change either historical checker.

## Timing and attribution

[The gap CLI](../operator/gap.py) reopens the actual [decoder](../../E9/desktop/reconstruct.py) output for every recording family. It validates local first/last times against the manifest, collects nested times and includes the common GH2 mount time across verified segments. A GB1 boot ID carries identity. It never serves as a clock. Every retained PPS bounds a local stamp by its own UTC uncertainty plus the outward-rounded absolute elapsed time divided by 4,000, using the [in-boot drift contract](../../E9/desktop/clock_path.py). Intersect the bounds. Compare the upper limit of all prior observations to the earliest loss and the lower limit of the restored counter origin to the latest return. Reject ambiguous boundaries. The resulting feasibility envelope assigns no new absolute fix.

The [historical card replay](../tools/gap_test.py) retained a verified coverage gap of 9,000,000 ±700 µs. The last prior local record can be as late as UTC 1797206421210403 µs. The restored origin is in 1797206421997650–1797206422002350 µs. The supplied 1797206421500000–1797206421700000 µs interval fits those bounds. Both public CLIs independently reject 1797206428700000–1797206429200000 µs as too late for this restored boot. The standalone result keeps causal attribution unresolved. Neither a verified endpoint nor the missing-coverage duration establishes electrical interruption duration. Unanchored remounts still fail the decoder join.

[Archive replay](../operator/gap_archive.py) adds an independent scope window per boot. It checks every PPS and one shared UTC-zero calibration. On the common clock, a native stamp `t` maps to `epoch + t × (1 + ppm/1e6)` with uncertainty `1.501 + residual + t × rate_error_ppm/1e6` µs. Both bounds increase strictly since `abs(ppm) + rate_error_ppm ≤ 250`. Comparing each entire family's extrema therefore includes every queued record, even outside the verified-fix interval. Apply separate measured edge error at reset release and continuous-power end. Check each guarded F1 crossing, UART boot token, SD prefix, postflash interval and acquisition receipt again in the [representative inspector](../operator/sequence.py).

| Synthetic challenge | Expected result |
|---|---|
| Prior CAN at 3,155,000 µs on A and restored CAN at 60,000,000 µs on B | Reject separately and together. They map to 3.346 s during reset and 64.096 s in a 40 s powered acquisition. CRC chains, file hashes and review receipts are recomputed. |
| Last guarded B stamp and one µs later | First reaches manual review. Next fails the terminal power bound. |
| Valid eight-second GNSS delay with timely logging and BLE | Manual review only. A false interruption beginning 6.7 s after boot is rejected even inside this extended UTC gap. |
| Opposite offsets, excessive drift, missing windows, stale receipt, wrong boot or bus prefix | Refuse on the corresponding timing or evidence check. |
| Representative retries, powered withdrawal and late BLE or sync | Keep the original F1 deadline across attempts. Include ROM, startup, retry and two edge errors. A delayed GNSS fix cannot reset either clock. |
| Routine functional boot under temporary signed lot authority | Require its own startup UART, SD bus, application identity, automatic BLE and durable sync within 5 s. Exercise the last allowed BLE microsecond and the first disallowed one. A single-boot routine record cannot replace A01. |

## Blank programming and replay

[The two-target CLI](../operator/evidence.py) and [station custody](../operator/custody.py) use an external SQLite ledger. The CLI reserves both MACs and the serial, commits a pending hold before each attempted operation, and snapshots the first observation before length or contents validation. A failure preserves the available dump and metadata. The station record remains binding if the folder is replaced or local quarantine copies disappear. The only allowed reacquisition in the blank procedure is an incomplete erased or absent logger acquisition before any claim, following independent signed disposition, fresh I04/I05 IDs and a new reader request. Any nonblank byte or previously programmed peer requires separate segregation.

The [real CLI test](../tools/gate_test.py) exercises both targets using temporary station stores and Ed25519 keys. A one-byte-short capture with a nonblank first byte and matching digest is challenged separately on logger and display, including all-FF substitution, a fresh folder, changed serial and a changed logger with the held display. Missing, oversized, empty, linked, swapped and altered evidence stays blocked. If the display read fails the previously programmed logger is quarantined together with its claim and readback. The clean path reopens all nine archived originals, verifies both readbacks and checks the station registration. It exercises 107 specific refusals including stale or changed requests, wrong operator order and invalid reacquisition evidence. Additional tests race four claims per target, interrupt preflight in a disposable process and change the unit journal. Exactly one concurrent claim succeeds. Both interrupted runs remain locked including fresh requests.

[Representative and routine cases](../tools/sequence_test.py) use disposable station records, the sealed host recorder fixtures and the actual staged inspectors. The representative tests feed successful operator-sealed archives to the inspector, then separately rewrap negative fixtures to challenge its own replay. They exercise 35 prewrite, readback, custody and shutdown refusals in both paths, including a structurally valid repack with no registered digest. The representative total is 100 refusals. Routine has 11 additional startup, BLE, receipt and charge refusals plus inherited controls. These counts overlap. No successful test grants release.

## Remaining proof

Commission the physical programmer and inhibit writes until one claim is consumed by the attached target. Verify the actual identity source, first capture, trusted service environment, shared ledger, independent authority and anti-rollback controls. Qualify probe timing and all shutdown edges. On separately authorized articles capture continuous reset and rail operation, independent UTC, PPS, full raw GR1 files, UART, SD bus, durable media verification and BLE for every F1 crossing, with every retry, removal and outage retained. Require automatic recovery, no stale or invented positions, a truthful gap, and both guarded five-second deadlines. Keep supplier intake, hardware authorization, physical qualification and both production lots on HOLD.

### UTC day boundary in the claim fixture

During clean replay just after midnight, subtracting 65 s from a live check crossed a UTC day. The station correctly refused the sequence, but that case did not isolate expiry. The test now replays each target's records relative to the previous UTC day with fresh digests. Valid noon and 00:00:30 claims pass. A claim at exactly midnight with a prior-day check must fail specifically for sequence order or UTC day. A separate 65 s delay at noon must fail specifically for a stale prewrite gate. The real CLI run, same-day rule and 60 s lifetime are unchanged. The two extra rollover checks are test assertions outside the 107 counted refusals.
