# Serialized acceptance after first article

Use [the complete inspection](CAPTURES.md) for representative hardware. Only an independently signed A09 decision can establish the scope for subsequent units. All physical evidence and signatures remain outstanding.

| Frequency | Required work | Record |
|---|---|---|
| Every lot including B | I01 purchasing, design, process, assembly split, funding and allocation review | Signed originals, exact lot and split |
| Representative hardware in each lot and after changes | Full I01–I07 and A01–A08, including thermal, RF, time, power, harness, USB and independent video | Sealed full run with A09 pending, detached A09 approval after review |
| Every serial | I02 receipt and fitted parts, I03 unpowered feedback and isolation, I04 current-limited power, I05 calibration and functional tests, I07 independent review | Bound unit record, original observations, labor and disposition |
| Failure, excursion, drift, rework or changed input | Quarantine, preserve originals, trace impact and renew affected qualification before reuse | New run ID, history hashes and separate disposition |

## Qualification

In the full run, configuration is a JSON object with exactly the keys listed in [routine.py](routine.py) under fields. Use nonempty immutable identifiers. Identify the controlled design and owner split, stack drawing, stencil, accepted BOM and parts/date-code ledger, both image hashes, decoder, case, loom, media, fixture, instrument set, procedure and approved load. Record the earliest calibration expiry as calibration_due in ISO format. For U401-only use SHA-256 of the controlled review ZIP as the stencil identifier. For an approved split use the hash of the issued replacement stencil packet. Preserve the underlying drawings, calibration certificates and approval records for inspection.

After full review, independent quality issues a separate JSON document containing decision equal to A09 PASS, reviewer matching the designated reviewer, signed_on, run_sha256 over the exact run.json bytes, and configuration matching the sealed artifact. Use a detached Ed25519 signature on the exact JSON bytes with .sig appended to its filename. Obtain the approved public key and role from quality independently of the returned files. Verify authority, custody, any revocation and coverage before use. The inspection tool checks the signature, entire full run and its ancestors each time.

## Routine station

1. Open a new directory named for the serial under the lot. Use [routine.py](routine.py) with the full representative directory, grant, unit directory and trusted public key in that order. Keep source records and original captures under independent custody.
2. Preserve evidence files named I02, I03, I04, I05 and I07 as JSON with step, lot, serial, unit MAC, measured evidence and result. Use PASS only after checking the corresponding [ITP](ITP.md) row. Check R122 and R123 before power. Keep the station report, UART pre and post bytes and power_cycle under those literal names. Follow [station version 4](../../station/README.md). Use the actual serial, power_cycle trace name and matching unit MAC.
3. Record startup, storage and display as separate JSON files. Bind serial, unit, media and the post-cycle boot to all three. Record automatic recovery, good_us at F1 with ignition, successful telemetry sync_us and edge_error_us. Require ≤5 s including both errors. Compare bytes_written and bytes_read with write_sha and read_sha and confirm synced. Record sku 28141, live pressure, correct expiry and max_age_upper_ms ≤250. Inspect actual transfer, logger files and video separately.
4. Write unit.json with kind physical, lot, serial, unit, owner_refs, utc_date, operator, reviewer, the complete configuration, qualification_sha256 over the signed grant, steps keyed by those five IDs and files mapping each required file to its SHA-256. Include operator_minutes including owner_minutes, rework_minutes, first_pass, substitution, rework, drift, excursion and unexpected_failure. Record true outcomes even when review will be blocked.
5. Run the read-only check, for example from this directory.

       python3 routine.py QUALIFIED_RUN A09.json LOT_A/SERIAL7 QUALITY_PUBLIC.pem

   Independently review originals and sign the disposition referencing unit_sha256. Software never releases a unit. Keep every failure and blocked record. A correction leaves the original untouched. Use a new linked full run for requalification.

For each lot count unique starts, first-pass units, reworked units, scrap and accepted units. First-pass yield is units passing without rework divided by all starts. Final yield is accepted units divided by starts. Total paid minutes include failed attempts, diagnostic work and retests. For [cost](../procurement/README.md) separate operator-only minutes from owner and rework to prevent double counting. No measured labor time or yield is available. Temporary signing keys and timings in the regression suite are synthetic.
