# Serialized acceptance after first article

**HOLD** • [E9.17 traveler](../../operator/TRAVELER.md) for the frozen E9.13 synthetic regression only. All hardware remains blocked including redesigned E9.17.

Follow the [blank and postflash evidence contract](../../operator/SEQUENCE.md). I04 is electrical only. Require both preflight and claim records, untouched dumps and logger shutdown between the two targets. Program and read back before first boot at I05. Receipt after station shutdown. Use a fresh powered cycle for A01 or the routine functional run. Keep A06, installed phase and A07 in that order.

**E9.17 · Physical evidence pending.** Keep the F101 and F1101 hot RMS limits at 0.600 A and 0.750 A or lower per the actual curves. Keep peak limits separate. Use the inspection tools through [bench.py](../../tools/bench.py) from this directory. Supply an external records path. Examples use illustrative directory names. Preserve the original measurement files outside this repository. An accepted data format cannot approve a unit or waive any [hardware limit](../../../E912/REVISION.md).

Use [the complete inspection](CAPTURES.md) for representative hardware. Only an independently signed A09 decision can establish the scope for subsequent units. All physical evidence and signatures remain outstanding.

| Frequency | Required work | Record |
|---|---|---|
| Every lot including B | I01 purchasing, design, process, assembly split, funding and allocation review | Signed originals, exact lot and split |
| Representative hardware in each lot and after changes | Full I01–I07 and A01–A08, including thermal, RF, time, power, harness, USB and independent video | Sealed full run with A09 pending, detached A09 approval after review |
| Every serial | I02 receipt and fitted parts, I03 unpowered feedback and isolation, I04 current-limited power, I05 programming and calibration, fresh functional tests, I07 independent review | Bound unit record, original observations, labor and disposition |
| Failure, excursion, drift, rework or changed input | Quarantine, preserve originals, trace impact and renew affected qualification before reuse | New run ID, history hashes and separate disposition |

## Qualification

In the full run, configuration is a JSON object with exactly the keys listed in [routine.py](../../../E9/bench/first-article/routine.py) under fields. Use nonempty immutable identifiers. Identify the controlled design and owner split, stack drawing, stencil, accepted BOM and parts/date-code ledger, both image hashes, decoder, case, loom, media, fixture, instrument set, procedure and approved load. Record the earliest calibration expiry as calibration_due in ISO format. Use SHA-256 of E913/checks/plots-HOLD.zip for stencil for either split. C407 is manual and has no paste. Use the SHA-256 of E913/assembly/BOM.csv for parts. Preserve both the actual stencil approval and supplier lot records separately. Preserve the underlying drawings, calibration certificates and approval records for inspection.

Record each controlled bench instrument in the full run's `instruments` JSON. Keep the [power measurement fields](CAPTURES.md) under `power`. Use one additional named object per other controlled bench instrument with `serial`, `certificate`, `cal` and `due`. The station report supplies actual DMM, DAC, relay and supply identities and dates through `equipment.instruments`. Each instrument must be in calibration on the test date, starting on `cal` and ending **before** `due`. The full inspector checks that `calibration_due` equals the earliest of these dates of expiry across both records. Renew affected qualification after a substitution, renewal or scope change.

Use UTC throughout. A09 must follow the full recorded precision of the representative's I07 approval. After full review, independent quality issues a separate JSON document containing decision equal to A09 PASS, reviewer matching the designated reviewer, signed_on, signed_utc, run_sha256 over the exact run.json bytes, and configuration matching the sealed artifact. Use a detached Ed25519 signature on the exact JSON bytes with .sig appended to its filename. Obtain the approved public key and role from quality independently of the returned files. Verify authority, custody, any revocation and coverage before use. The inspection tool checks the signature, entire full run and its ancestors each time.

## Routine station

1. Use one dedicated directory for all routine serials under the signed lot qualification. Keep the representative outside it. Prepare each record in staging and add the completed directory named for its serial to this lot directory. All subdirectories are treated as serials. Preserve incomplete and failed starts with their own histories under quality custody. Stop and disposition an unexpected failure before resuming. Use [the E9.17 adapter](../../tools/bench.py) as python3 -B ../../tools/bench.py routine with the full representative directory, grant, unit directory and trusted public key in that order. Keep source records and original captures under independent custody.
2. Preserve evidence files named I02, I03, I04, I05 and I07 as JSON with step, lot, serial, unit MAC, measured evidence and result. Use PASS only after checking the corresponding [ITP](ITP.md) row. Check R122 and R123 before power. Save the actual station report as `station`, unedited UART bytes as `pre` and `post`, and that unit's independent power trace as `power_cycle`. Record the controlled bench instrument set in `instruments` using the full run format. Both this set and the station's reported instrument set must match the qualification. Verify the actual serial numbers and calibration certificates before use. Follow [station version 5](../../../E9/station/README.md). Use the actual serial, power_cycle trace name and matching unit MAC.
3. Finish the station shutdown and confirm open contacts. Remove the stimulus and connect the approved functional setup while off. Begin the common trigger before powering up the unit. Follow the [fresh phase procedure](CAPTURES.md#station-shutdown-and-fresh-phase) using `python3 ../../tools/bench.py phase begin SERIAL --purpose functional --lot LOT --media MEDIA --harness HARNESS --image-sha256 LOGGER_SHA256 --off-connection-verified`. Use the actual serial directory, signed configuration and measured image digest. Keep the same new boot for startup, storage and display. Run `python3 ../../tools/bench.py phase finish SERIAL` before powering down. Archive `phase` with both challenges and CAL SHOW replies. Preserve phase-start.json with the original records. Never use the station sweep boots for these captures.
4. Record startup, storage and display as separate JSON files. Follow [functional SD capture](#functional-sd-capture) before claiming a first sync. Bind lot, serial, unit, media and the verified functional `boot` to all three. Record automatic recovery, good_us at F1 with ignition, successful telemetry sync_us and edge_error_us. Include ble_us, ble_clock, ble_boot, ble_automatic and synced using the [powered evidence contract](../../operator/SEQUENCE.md). Require ≤5 s including both errors. Require sync to follow good by more than twice edge_error_us. Compare positive integer bytes_written and bytes_read with write_sha and read_sha and confirm synced. Record sku 28141, live pressure, correct expiry and max_age_upper_ms ≤250. Inspect actual transfer, logger files and video separately.
5. Prepare `unit-draft.json` with `inspection` E9.17, kind physical, lot, serial, unit, owner_refs, utc_date, operator, reviewer, the complete configuration, qualification_sha256 over the signed grant, steps keyed by those five IDs and files mapping each required file to its SHA-256. The exact set is I02, I03, I04, I05, I07, blank_currents, provision, postflash, instruments, station, pre, post, power_cycle, phase, startup, storage and display. Include operator_minutes including owner_minutes, rework_minutes, first_pass, substitution, rework, drift, excursion and unexpected_failure. Record true outcomes even when review will be blocked.
   Keep each step and each functional observation under a different nonzero, 32-digit lowercase hexadecimal `acquisition_id`. Include `recorder` and `captured_utc` in each of the five step and three functional JSON files. Use [UTC precision and ordering](CAPTURES.md#qualification-and-review) for all receipts. The grant's `signed_utc` must match `signed_on`. Start I02 after A09. Complete I03, I04 and I05 in order. Acquire the station sweep between I04 and the I05 receipt. Use phase v2 after I05. Record the three functional receipts after its finish. They may coincide with each other. A new UTC day requires a new acquisition run.

6. Once the header and all originals are final, have the independent reviewer obtain the digest from the staging directory named for the serial.

       python3 ../../tools/bench.py dispositions STAGING/SERIAL7 routine

   Save it as `evidence_sha256` in I07. It covers the header including the grant SHA-256 and every actual file digest except I07 itself. Record `recorder` as the independent reviewer and use a later receipt than every measurement. Keep a separate signed original. Fill the `files` object with the actual SHA-256 values, now including I07. Save the complete document as `unit.json` and add the serial directory to the lot. Replacing any measurement invalidates this review.

7. Run the read-only check from this directory.

       python3 ../../tools/bench.py routine QUALIFIED_RUN A09.json LOT_A/SERIAL7 QUALITY_PUBLIC.pem

   The tool validates every serial directory against the signed grant and counts the representative once. Serial names are unique without regard to letter case. Each unit must have its own MAC, before, after and functional boot IDs, fresh station and phase challenges, raw UART replies and power capture. Identical firmware and matching calibration coefficients are allowed. Rechecking a record is idempotent. A representative retest uses the linked full-run route.

   Keep the lot directory stable during checks. Reconcile `registered_count` against the lot inventory including any retained failures, incomplete starts and scrapped units that need separate accounting. Record `register_sha256` with the review. It identifies the representative and sorted set of serials, MACs and record digests at inspection time. Recheck the complete set before lot disposition. The tool cannot discover a missing or separately stored unit without this external inventory check.

   Independently review originals and sign the disposition referencing unit_sha256. Software never releases a unit. Keep every failure and blocked record. A correction leaves the original untouched. Use a new linked full run for requalification.

For each lot count unique starts, first-pass units, reworked units, scrap and accepted units. First-pass yield is units passing without rework divided by all starts. Final yield is accepted units divided by starts. Total paid minutes include failed attempts, diagnostic work and retests. For [cost](../../../E916/manufacturing/README.md#purchase-gates) separate operator-only minutes from owner and rework to prevent double counting. No measured labor time or yield is available. Temporary signing keys and timings in the regression suite are synthetic.

## Functional SD capture

Before the functional test prepare the serial's `unit-draft.json` header with the lot, serial, unit, UTC day and signed configuration, including `inspection` E9.17 and `decoder` E9.9. Obtain the independent startup receipt and trigger identifier. Use the [same raw capture sequence](../../../E9/bench/first-article/SD-CAPTURE.md) on the functional boot. For example, from the first-article directory use an assigned receipt and clock in the environment variables below.

~~~bash
unit=STAGING/SERIAL7
capture=(python3 ../../tools/bench.py sd_start "$unit/unit-draft.json" functional --routine "$RECEIPT" "$CLOCK")
"${capture[@]}" > "$unit/plan.json"
# Retain the raw opening and SHOW STATS replies.
"${capture[@]}" --close "$unit/plan.json" "$unit/open.uart" "$unit/stats.uart" > "$unit/close-command.uart"
# Preserve the closing BOOT reply.
"${capture[@]}" --close "$unit/plan.json" "$unit/open.uart" "$unit/stats.uart" \
  --reply "$unit/close.uart" > "$unit/packet.json"
~~~

Fill the measured packet and embed it as `startup.uart`. Add `clock`, `reset_n_us`, `worker_us` and `io_seen_us`. Supply the complete synchronized attempt as `attempt`, using the A01 field names, attempt 1 and zero lost records. Compare the first data sync to `sync_us` and the functional boot. A retry requires the full contact and switch capture on the representative route. The [abbreviated example](../../../E9/checks/240/routine-example.json) is a software fixture only.
