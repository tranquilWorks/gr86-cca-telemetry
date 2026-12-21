# Acquiring a blank unit • HOLD

[Start at the traveler](TRAVELER.md) · [Representative captures](../bench/first-article/CAPTURES.md) · [Routine serials](../bench/first-article/ROUTINE.md) · [Receipt checks](sequence.py)

**Synthetic verification only.** These forms bind the E9.19 [native inspection identity](../inspection/binding-HOLD.json) including its board, netlist, population, reference set, stencil inputs, logger source ID, application, bootloader, partitions, blank package and full expected readback for each target. Match the logger GR1 header to the first 16 hex digits of the [candidate source digest](../firmware-source/firmware/rev1/SOURCE_MANIFEST.json). Keep that design digest intact on every draft and signed request. Verify the physical marking and accepted manufacturing package independently before any equipment use. The candidate is on HOLD. A station log, a readback and a successful first recording prove different things. Keep all three. No synthetic fixture or offline result can authorize work.

## Prepare one external record per serial

Use the [inspection adapter](../tools/bench.py) for all traveler, inspection, disposition and phase commands. Commands here start in E919. The commands in the [capture manual](../bench/first-article/CAPTURES.md) start in `bench/first-article`. Keep instrument originals, journals and dumps outside Git under quality custody. Use fresh directories, authenticated UTC and the recorded timestamp precision. Finish each interval before the next begins. The entire acquisition belongs to the same UTC day. On rollover or failed inspection preserve the stop and actual time, quarantine and link a new run. Never substitute a prior serial or backdate.

~~~sh
python3 -B operator/evidence.py draft "$RAW" cold restored
# For a routine serial use its own directory and the single key functional instead
python3 -B operator/evidence.py draft "$OTHER_RAW" functional
~~~

Replace `cold restored` with every actual `cycle_ids` key in the representative plan. The [offline helper](evidence.py) creates unfilled `blank_currents`, `journal.json` and `postflash`. Representative runs also receive the empty `scope.json` outage worksheet. No observations or approvals are supplied. Feed the forms from the commissioned fixture where possible. Bind each to the exact lot, serial and original row acquisition ID. Use the correct logger MAC for `unit`. Preserve the independent row receipts, recorder identities and file digests. A true flag requires evidence in the original instrument or custody record. Null, missing, stale or unperformed checks cannot earn PASS.

## I04 ends with power off

After I02 and I03, keep the application inhibited. Confirm no probe or USB backfeed and no BOX or SD medium. Use the current-limited electrical checks in [I04](../bench/first-article/ITP.md) from first connection. Stop if a safety interlock, approval, polarity, current, charge, thermal, voltage, PG or reset check fails. No SD enable timing, write, synchronization, advertising or application output is expected from a blank unit.

Keep the typed `rails` record. Enter the raw sweep identifier in `blank_currents.trace_id`. Include measurement errors in positive upper bounds for F1, F101, F1101, U121 and D101. Use zero for the absent display branch only when justified. Preserve RMS, current vs time, thermal limits, the full diode envelope, component and return-path checks independently. Record `off_utc` after the unpowered inspection and before the I04 receipt. Keep all original traces. The scalar check cannot evaluate clipping or instrument bandwidth.

## I05 programs and calibrates

**Only after separate authorization.** Read [first observation and station custody](#first-observation-and-station-custody) before any request. These controls issue records. They have no hardware access. Commission the fixture so that programming stays physically inhibited until a fresh claim for the attached target is consumed. Refuse hand-typed substitutes, disconnected or changed probes, reset release, stale time, replays and any unlogged write. Keep immutable originals. An all-FF file of a given length is identical across units. Hashes alone cannot establish its origin. Authenticate the probe's own nonce, target, time and write log independently.

1. Follow [power and contact precautions](TRAVELER.md). In `journal.json` bind lot, serial, logger MAC as `unit`, the real I04 acquisition and capture time as `after_i04` and `i04_utc`, and a new I05 `acquisition_id`. Use logger first, display second, powered separately. Read SKU, chip, package, memory type, capacity and eFuse/security state independently. Use distinct uppercase colon-separated MACs. In `targets` enter `identity`, integer `capacity_MiB`, `mac`, approved `app_sha256` and `probe_id`. Match the [pinned profiles](../images/provisioning-HOLD.json). Require `rom_held`, `security_authorized`, `writable` and `no_auto_reset` in `checks`. Leave post-write fields empty.
2. With the target locked in ROM and unmodified, supply `TARGET` as `logger` or `display` and use live `MAC` and `PROBE` from the commissioned reader on **each command**. Start a fresh session before dumping bytes.

~~~sh
python3 -B operator/evidence.py begin "$RAW" "$TARGET" --mac "$MAC" --probe "$PROBE"
~~~

3. Retain `$TARGET-request.json`. Send its returned nonce to the reader. Capture the untouched whole plaintext flash once as `$TARGET-initial.bin`. Record `first_read_utc` in the target journal and the same reader time in `$TARGET-capture.json`. That file is one object with exactly `target`, `nonce`, `first_read_utc`, `initial_sha256` of the actual dump, `rom_held` true, and the five target identity fields in step 1. Keep independent reader originals and power logs. Require 8 MiB logger or 16 MiB display, each entirely FF. Never write, erase, unprotect or reset a nonblank target. Keep failures intact.
4. Finish preflight within 30 minutes of begin. Each command is separate. Check successful exit and match probe, session, assembly and approved application before proceeding. Immediately before any programming request, read the live identifiers again and claim once. Claim checks the entire initial dump again and seals the preflight digest. If identity, continuity, clock or contents change, stop. A failure after claim requires a new controlled run with the prior records retained.

~~~sh
python3 -B operator/evidence.py preflight "$RAW" "$TARGET" --mac "$MAC" --probe "$PROBE"
python3 -B operator/evidence.py claim "$RAW" "$TARGET" --mac "$MAC" --probe "$PROBE"
~~~

5. The station must bind the returned claim digest, session, probe, observed MAC and exact images to the immutable write event. Enter `claim_sha256` and `write_utc`. Start only after claim and within 60 s **of preflight**, including time uncertainty. Use the issued ZIP's `flash_args` and no automatic reset. Verify each region. Capture an independent full `$TARGET-readback.bin` while still held in ROM. Record `readback_utc`, successful `verified_regions`, and `verified_utc` after the matching offline comparison below. Only then release and record `released_utc`. Never use a post-boot dump.
6. Require logger release < observed logger shutdown `logger_power_removed_utc` < display begin < display first read. Repeat steps 1–5 for the display. Require display release < `power_removed_utc` < station startup. Verify both unpowered states at the fixture. Use each applicable comparison at step 5 and pack once after final shutdown. The nine members are `journal.json` and each target's initial and readback binaries plus preflight and claim JSON. The preflight contains the original request and capture.

7. Boot into [station v5](../../E9/station/README.md) only after this sequence. Retain both boot IDs, fresh challenges, raw UART, six writes, CRC, live and rebooted sweeps, signed residuals per pair, both channel limits and ratio error ≤0.006. Confirm serial, image and profile, outputs and DUT off, and K1/K2 physically open. Receipt I05 after shutdown. Use its ID in `postflash.after_i05`. Attach `station`, `power_cycle`, `provision` and the original calibration records.

~~~sh
python3 -B images/flash_check.py logger --assembly ESP32-S3-N8R2/profile7/H2 --mib 8 --readback "$RAW/logger-readback.bin"
python3 -B images/flash_check.py display --assembly 28141/ESP32-S3/OPI --mib 16 --readback "$RAW/display-readback.bin"
python3 -B operator/evidence.py pack "$RAW" "$UNIT/provision"
~~~

The packer reopens both full initial dumps and both full programmed images. It also checks each original request and capture against its sealed records and refuses overwrites, linked inputs and quarantined folders. It issues no receipt. The inspector checks the archive against actual record dates, the sweep, identity and review chain. Retain the exact `blank_currents` and `postflash` alongside the unit's other files, with their recorded hashes.

### First observation and station custody

The [station ledger](custody.py) must sit outside Git and outside every operator directory. The fixture service sets `GR86_I05_CUSTODY` to its absolute, canonical, access-controlled local directory. Use a single authoritative service across both builds and all probes. Commission it with the independently authenticated Ed25519 public key in `quality.pub`. The operator cannot choose the directory, replace the key, reset the ledger or issue dispositions. Back up the whole directory and protect captures as sensitive unit data. SQLite requires reliable local locking and durable storage. Keep external custody and backups independent of this tool.

Obtain both MACs and the unit serial from a verified pairing record before the first request. Enter both identities, memory profiles and application hashes. Do not assert live display checks while it is off. Independently confirm the display identity with its probe after logger shutdown. Stop if the supplier or fixture cannot establish the pair without a premature power-up or write.

Use two different nonzero 32-character lowercase hexadecimal receipt IDs. Reserve `after_i04` and `acquisition_id` once per station across both roles, all lots, MACs and serials. Every admitted attempt, including failed, interrupted or superseded acquisitions, consumes both. Never edit or purge old rows to free a token. The ledger checks all retained runs within a serialized admission, before either claim, before packing and on independent archive review. An imported duplicate or broken parent link stops the process. Preserve the ledger for a separate quality decision.

The first logger request reserves both MACs and the serial. Each step commits a hold before inspecting any data. The next step becomes available only on success. A crash, failed preservation or uncertain state leaves the pair held. Preflight preserves the first journal, request, capture metadata and all available ordinary dump bytes in the station record before checking length or contents. An inaccessible, missing or linked input records its status. Never follow a link to recover a file. Preserve the physical media and any other originals independently.

A failed acquisition creates an independent `hold.json` receipt and a local quarantine receipt. Where bytes are available the affected target gets an exclusive `$TARGET-quarantine.bin` copy. Preserve every file. A failed display read occurs after logger programming in the required sequence. Keep the completed logger claim and readback with the held pair. Stop before display write. Do not repair an acquisition or replace a failed dump. The station checks prior records, the current probe and both identities again. New directories, substituted all-FF files, changed serials and missing local receipts cannot reopen a held pair on that ledger. Both inspection paths compare the exact nine-member archive SHA-256 and acquisition identity to a completed station pack. Keep the original archive unchanged and retain access to the same trusted ledger for read-only review.

**Reacquisition is a separate decision.** Only an isolated missing logger dump or a nonempty short erased logger capture at logger preflight may qualify. Missing means no raw data, capture receipt or read time. A short dump requires matching identity, nonce, reader time and SHA-256, with every observed byte FF. Preserve both station copies and the local quarantine untouched. Any unexpected display file or check, nonblank byte, empty file, orphan receipt, advanced journal, claim, changed identity, unknown input or missing history blocks reacquisition even with valid approval. Recheck every retained parent before the logger claim, display claim, pack and registered review. Independent quality must examine the segregated pair and the original bytes, establish an untouched target and authorize only a new acquisition. Supply `disposition.json` and its detached Ed25519 `disposition.json.sig` in the new external folder. Use exactly the fields below. Keep the original failed record closed.

| Field | Requirement |
|---|---|
| `decision` | Exact text `REACQUIRE ONLY` |
| `hold_sha256` | SHA-256 of the original station `hold.json` bytes |
| `reviewer`, `signed_utc` | Independent identity and complete UTC instant after the preserved stop and before a new I04 |
| `new_request` | Object with unchanged `design_sha256`, `serial`, `lot`, `unit`, `logger` and `display` MAC bindings, fresh preassigned `after_i04` and `acquisition_id`. Exclude `i04_utc` from this signed object. |

Verify reviewer authority, independence and revocation outside the tool. A new signed disposition cannot authorize programming or skip any normal check. Reinspect and use a fresh request and fresh reader nonce. Any nonblank byte, prior claim, incomplete display read, changed identity, oversized file or unclassified state requires independent segregation outside the blank path. A preprogrammed BOX needs a separate conversion decision with a restorable original, supplier identity, verified partitions, security and recovery review, rollback trial and requalification. Seek confirmed blank supply first. For updates preserve calibration and NVS under the [separate recovery procedure](TRAVELER.md).

The offline policy depends on a single protected ledger, controlled service environment and authentic probe stream. It cannot detect substitution before the first observation, prove an operator's identity, inhibit a physical programmer or defend against administrator rollback. Commission and independently challenge those controls before applying power.

## Fresh recording before acceptance

With power off remove the stimulus, verify open contacts and connect the approved medium, harness, BOX, sensors and loads. Take probe zeros and arm all clocks before applying power. Log `trigger_utc`, `power_on_utc` and `finished_utc` for the acquisition. Verify the same display MAC, media and harness. Report actual observations of IMU orientation, storage, passive CAN, navigation, phone, display and pressure. Confirm simultaneous loads, independent SD decoding and zero checks, with continuous qualified rails and no SD backfeed. In `postflash`, verify `checks.rails_ready` and `checks.sd_no_backfeed` independently. Enter `sd_off` for each boot key with measured `max_V` and positive `error_V`. Their sum must be ≤0.30 V before each enable, including retries. Keep the raw SHOW STATS SD invalidations line, using zero PG trips during every successful boot. Compare contact counts to the complete detect trace and hold any withdrawal. The routine grant requires zero trips and zero contact interruptions. Require ≥90 ms of uninterrupted switched power before the first transaction on every attempt. Subtract both edge errors. Verify discharge to ≤0.30 V by 140 ms, then ≥150 ms off before requalification. Retain raw discharge and I/O isolation traces. Preserve the zeros before and after. Include the elapsed synchronized trace inside the real powered interval. Never type PASS as the observation.

* **Representative** — after I05, A01 uses its own receipt. Cite `reset_and_rail scope_power startup_uart postflash gap_proof branch_currents`. Also attach `ble_events attempts probe_zero power_peaks sd_activity` using the synchronized capture rules. Bind each cold and restored cycle to its own UART opening and closing challenges and 16-digit boot token in `boots`. For every qualifying F1 crossing with ignition, independently establish automatic BLE and first durable telemetry synchronization within 5 s including retries, worker delay, card access and both timing errors. Initial media enable, file creation or a buffered write cannot stop either clock. Preserve logic rail qualification, D101, voltage, interlock, SD bus and four-node evidence. Enforce the guarded 20 ms dwell and continuous validity across retries. Continue A02 through A06. Only then begin a separate fresh [installed phase](../bench/first-article/CAPTURES.md#station-shutdown-and-fresh-phase), record its closing exchange and A07, then A08 with all six `power_cuts` phases and the independent I06/I07 reviews. A09 stays separate.
* **Routine** — only under the matching lot's signed grant. Follow the [functional boot](../bench/first-article/ROUTINE.md#functional-sd-capture). Use the startup receipt for `postflash`. Begin phase v2 after I05 on a new functional boot and finish it before powering down. Use `boots.functional` for the common startup, storage and display boot. Retain distinct receipts. Include numeric `ble_us` on the startup clock, matching `ble_clock` and `ble_boot`, plus true `ble_automatic` and `synced`. Require `max(ble_us,sync_us) − good_us + 2 × edge_error_us ≤ 5,000,000`. The same raw SD proof and successful enabled sequence remain required. Any retry, unexpected failure or configuration change requires review and the affected full tests. Close all captures before I07.

The inspector can reject inconsistencies and replay. Quality must still authenticate instrument originals and footage, trace serials and review scope. Keep reviewer and qualification identities independent and sign the actual digests. No automatic release.

## Timestamped recovery

After a reset, retain the independent UTC window of the actual interruption, including measurement error. Keep logger and display power, boot, reset reason and challenge logs. Observe time reacquisition separately from the 5 s durable telemetry and BLE clocks. Copy the card read-only. Use the [E9 decoder](../../E9/desktop/reconstruct.py) to make a new trip template from all families on the copy. Identify the trip and unit, independently establish order and verify every segment hash. Retain signed plan, raw files, manifests, UTC endpoints, PPS, RMC, antenna state and edge-error calibration. Use the 16-hex-digit GB1 unit and distinct boot tokens corroborated by UART. Bind that unit to the MAC and serial in custody. Supply UTC bounds in integer microseconds since epoch. `EDGE_US` is the qualified positive edge bound in microseconds.

~~~sh
python3 -B ../E9/desktop/reconstruct.py "$CARD" "$NEW" --verified-edge-bound-us "$EDGE_US"
# Attest trip, unit, order and every session in the generated template before joining.
python3 -B operator/gap.py "$CARD" "$TRIP" --unit "$GB1_UNIT" --before "$PRE_BOOT" --after "$NEXT_BOOT" \
  --edge-us "$EDGE_US" --utc-start "$EARLIEST_LOSS" --utc-end "$LATEST_RETURN"
~~~

The [additional review check](gap.py) decodes again in fresh scratch and rejects missing sessions, damaged or disputed source, ambiguous chronology, missing verified endpoints, stale boot identities and an outage outside the guarded interval. Require a positive gap larger than its uncertainty. Report missing coverage between the last and first verified UTC observations. It can exceed the electrical interruption. Do not interpolate, silently bridge, or infer a duration from filename, reset or a time without a verified fix. Attach each result to A01 originals for independent review. A ride-through with no reset needs continuous recording evidence. Any missing or disputed evidence stays open.

The [test fixture](../tools/gap_test.py) reproduces the [synthetic timing bounds](../inspection/witness-HOLD.json). The inherited [worker test](../../E916/tools/recover.py) is independent. Neither establishes a physical restart. See the [E9.16 budget](../../E916/power/README.md#automatic-recovery). Standalone results explicitly leave attribution unresolved. A nine-second gap in verified UTC coverage can contain a much shorter power interruption. Do not relabel an estimated clock envelope as a measured position or a verified timestamp.

### Required A01 archive

Capture a dedicated, flat directory of original GR1 files and all numbered segments for the representative cycles. Keep the complete read-only card copy under independent custody. Preserve interruptions and failed attempts. Do not edit a partial recording to force a join. Resolve any disputed or missing session before acceptance.

Complete the representative `$RAW/scope.json` before sealing. Use `serial` and the A01 `acquisition_id`. Set `clock` to the reset/SD common clock identifier. Supply the independently calibrated UTC instant at common clock zero in `zero_utc_us`, its positive worst alignment error in `alignment_error_us`, and the measured positive PPS error in `edge_us`. Use integer microseconds. Include synchronization drift for the full capture. Retain the independent calibration record with the scope and UART originals.

Populate `windows` for each cycle ID. Use the exact `boot` token, the opening UART calibration `mapping` with `epoch_us`, `ppm`, `rate_error_ppm` and `residual_us`, and the positive common-clock `edge_error_us` equal to 1,000 times `time_uncertainty_ms`. Record `reset_release_us` at the measured release edge on that clock. Record `powered_through_us` at the end of continuous independently verified rail-good and reset-released coverage. Support the whole span with the original reset and power trace, including the tail after first sync. Keep power beyond UART close, every recorded sample and the last reset-table row with timing guard. Check all sessions, including remounts on the same boot. A worksheet alone cannot demonstrate continuous power.

For each consecutive pair of `cycle_ids` keep the ordered `before` and `after` labels. Fill `utc_start` with the earliest possible loss and `utc_end` with the latest possible recovery in UTC epoch microseconds. Include edge and alignment errors in these outer limits. Each interval must contain the next qualifying F1 crossing with error and lie strictly inside the missing-data interval after endpoint uncertainty. Keep enough recording time before and after the interruption to acquire verified PPS fixes. The durable write and BLE clocks still run independently of GNSS lock.

~~~sh
python3 -B operator/gap_archive.py "$CARD" "$TRIP" "$RAW/scope.json" "$UNIT/gap_proof"
~~~

Record the returned SHA-256 under `gap_proof`. Include it in the A01 evidence and signed review. This [archive command](gap_archive.py) reopens the stored files and prints the decoded intervals. The [inspector](sequence.py) repeats the decode in fresh scratch, checks segment digests, verifies the little-endian eFuse identity from the logger MAC, compares the ordered UART boots and the first 96 SD bus bytes for each boot, and checks the endpoint clocks against each boot mapping. It bounds every decoded session using all PPS anchors, local record extrema including nested times, the common mount header and signed clock drift. It checks the common UTC alignment across all boots, guarded reset release, F1 recovery, powered terminal bound, outage and postflash timing. Legacy scope-only archives can describe missing coverage but fail the complete inspection without independently measured windows. A changed file with a new trip digest must still agree with the independent bus. Review trace completeness, absolute UTC calibration and the true cause of each interruption separately. A stale plot or an operator-entered duration cannot replace these records.

The single-boot routine flow continues to require its own `functional` evidence. It does not substitute for representative A01 or permit reusing A01 captures. A ride-through that never resets must show continuity separately.
