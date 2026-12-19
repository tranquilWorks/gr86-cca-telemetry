# Acquiring a blank unit • HOLD

[Start at the traveler](TRAVELER.md) · [Representative captures](../bench/first-article/CAPTURES.md) · [Routine serials](../bench/first-article/ROUTINE.md) · [Receipt checks](sequence.py)

Use E9.15 forms on the held E9.13 configuration only after independent authorization. Do not run equipment now. A station log, a readback and a successful first recording prove different things. Keep all three. No synthetic fixture or offline result can authorize work.

## Prepare one external record per serial

Use the [inspection adapter](../tools/bench.py) for all traveler, inspection, disposition and phase commands. Commands here start in E915. The commands in the [capture manual](../bench/first-article/CAPTURES.md) start in `bench/first-article`. Keep instrument originals, journals and dumps outside Git under quality custody. Use fresh directories, authenticated UTC and the recorded timestamp precision. Finish each interval before the next begins. The entire acquisition belongs to the same UTC day. On rollover or failed inspection preserve the stop and actual time, quarantine and link a new run. Never substitute a prior serial or backdate.

~~~sh
python3 -B operator/evidence.py draft "$RAW" cold restored
# For a routine serial use its own directory and the single key functional instead
python3 -B operator/evidence.py draft "$OTHER_RAW" functional
~~~

Replace `cold restored` with every actual `cycle_ids` key in the representative plan. The [offline helper](evidence.py) creates unfilled `blank_currents`, `journal.json` and `postflash`. No observations or approvals are supplied. Feed the forms from the commissioned fixture where possible. Bind each to the exact lot, serial and original row acquisition ID. Use the correct logger MAC for `unit`. Preserve the independent row receipts, recorder identities and file digests. A true flag requires evidence in the original instrument or custody record. Null, missing, stale or unperformed checks cannot earn PASS.

## I04 ends with power off

After I02 and I03, keep the application inhibited. Confirm no probe or USB backfeed and no BOX or SD medium. Use the current-limited electrical checks in [I04](../bench/first-article/ITP.md) from first connection. Stop if a safety interlock, approval, polarity, current, charge, thermal, voltage, PG or reset check fails. No SD enable timing, write, synchronization, advertising or application output is expected from a blank unit.

Keep the typed `rails` record. Enter the raw sweep identifier in `blank_currents.trace_id`. Include measurement errors in positive upper bounds for F1, F101, F1101, U121 and D101. Use zero for the absent display branch only when justified. Preserve RMS, current vs time, thermal limits, the full diode envelope, component and return-path checks independently. Record `off_utc` after the unpowered inspection and before the I04 receipt. Keep all original traces. The scalar check cannot evaluate clipping or instrument bandwidth.

## I05 programs and calibrates

1. Follow the [fixture and power precautions](TRAVELER.md). Record the I04 receipt ID in `after_i04` and use a distinct reserved I05 acquisition ID. Work in order, logger then display, with isolated interfaces. Confirm the actual SKU, silicon, capacity, flash and PSRAM type, MAC, security state and write authorization at the fixture. Never infer identity from a filename. Keep both base MACs distinct, uppercase and colon separated.
2. Hold the selected target in ROM download with automatic reset disabled. Read the entire untouched flash first. Verify every byte is FF. On a nonblank device **stop before writing or erasing**. Keep the dump protected. Do not erase factory credentials, write eFuses or override security.
3. Use only that target's issued ZIP and `flash_args`. Keep boot inhibited until every region verifies and an independent complete raw readback matches the pinned pre-boot image. Record the observed profile, integer capacity in MiB, exact application SHA-256, probe ID and all checks. Record `first_read_utc`, `write_utc`, `readback_utc`, `verified_utc` and `released_utc` in order. Do not use a dump taken after first normal boot. Archive fixture logs of the initial check, programming and reset controls.
4. Compare full dumps with the two offline commands below **before releasing each target**. Remove power between targets. Observe shutdown after both verifications and before station startup. Enter `power_removed_utc`. Assemble the archive once. Its exact five members are `journal.json` and `logger-initial.bin`, `logger-readback.bin` (8 MiB each), `display-initial.bin`, `display-readback.bin` (16 MiB each).
5. With the approved fixture, boot and perform [station v5](../../E9/station/README.md). Check image, profile, unit and serial. Use fresh challenges. Retain both boot IDs, raw UART, all six writes, CRC, live and rebooted sweep, both signed residuals for every pair, both channel limits and ratio error ≤0.006. Confirm stimulus and DUT off and K1/K2 physically open. Receipt I05 only after this shutdown. Use its true ID in `postflash.after_i05`. Attach `station`, `power_cycle`, `provision` and the required calibration originals.

~~~sh
python3 -B ../E914/operator/flash_check.py logger --assembly ESP32-S3-N8R2/profile7/H2 --mib 8 --readback "$RAW/logger-readback.bin"
python3 -B ../E914/operator/flash_check.py display --assembly 28141/ESP32-S3/OPI --mib 16 --readback "$RAW/display-readback.bin"
python3 -B operator/evidence.py pack "$RAW" "$UNIT/provision"
~~~

The packer verifies both images and initial blanks and refuses overwrites. It issues no receipt. The inspector checks the archive against actual record dates, the sweep, identity and review chain. Retain the exact `blank_currents` and `postflash` alongside the unit's other files, with their recorded hashes.

**Nonblank BOX or logger.** Identify whether this is a programmed service unit, a factory demo or a mismatched delivery. Segregate the pair. A separately reviewed conversion would need supplier identity and writable-state evidence, custody of a complete restorable original and required factory data, approved partition mapping, security, recovery and rollback procedure, and a trial with independent readback, boot and full requalification. That path is outside the blank inspector. Request confirmed blank supply first. For updates preserve calibration and NVS under the [separate recovery procedure](TRAVELER.md). Never label a converted or refurbished unit factory blank.

## Fresh recording before acceptance

With power off remove the stimulus, verify open contacts and connect the approved medium, harness, BOX, sensors and loads. Take probe zeros and arm all clocks before applying power. Log `trigger_utc`, `power_on_utc` and `finished_utc` for the acquisition. Verify the same display MAC, media and harness. Report actual observations of IMU orientation, storage, passive CAN, navigation, phone, display and pressure. Confirm simultaneous loads, independent SD decoding and zero checks, with no renewed charging. Preserve the zeros before and after. Include the elapsed synchronized trace inside the real powered interval. Never type PASS as the observation.

* **Representative** — after I05, A01 uses its own receipt. Cite `reset_and_bulk scope_power startup_uart postflash branch_currents`. Also attach `ble_events attempts probe_zero power_peaks sd_activity` using the synchronized capture rules. Bind each cold and restored cycle to its own UART opening and closing challenges and 16-digit boot token in `boots`. For every qualifying F1 crossing with ignition, independently establish automatic BLE and first durable telemetry synchronization within 5 s including retries, worker delay, card access and both timing errors. Initial media enable, file creation or a buffered write cannot stop either clock. Preserve C206, D101, voltage, interlock, SD bus and four-node evidence. Continue A02 through A06. Only then begin a separate fresh [installed phase](../bench/first-article/CAPTURES.md#station-shutdown-and-fresh-phase), record its closing exchange and A07, then A08 and the independent I06/I07 reviews. A09 stays separate.
* **Routine** — only under the matching lot's signed grant. Follow the [functional boot](../bench/first-article/ROUTINE.md#functional-sd-capture). Use the startup receipt for `postflash`. Begin phase v2 after I05 on a new functional boot and finish it before powering down. Use `boots.functional` for the common startup, storage and display boot. Retain distinct receipts. Include numeric `ble_us` on the startup clock, matching `ble_clock` and `ble_boot`, plus true `ble_automatic` and `synced`. Require `max(ble_us,sync_us) − good_us + 2 × edge_error_us ≤ 5,000,000`. The same raw SD proof and successful enabled sequence remain required. Any retry, unexpected failure or configuration change requires review and the affected full tests. Close all captures before I07.

The inspector can reject inconsistencies and replay. Quality must still authenticate instrument originals and footage, trace serials and review scope. Keep reviewer and qualification identities independent and sign the actual digests. No automatic release.
