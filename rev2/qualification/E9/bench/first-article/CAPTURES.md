# Synchronized first-article records

Run from this directory. Use a new directory for each run. Generate draft.json and record.csv with the first command. Enter all channels, instrument records and artifact paths, perform the required inspections and preserve originals. The second command binds SHA-256 digests without replacing an existing run. Use a fresh run with `--retest-of PREVIOUS_ID` after a failure.

```sh
python3 traveler.py RUN_ID --start LOT SERIAL RUN_ID --owner U401
python3 traveler.py RUN_ID
python3 inspect_run.py RUN_ID
```

The directory basename is the run ID. Use letters, digits, underscore or hyphen. A retest points to a sibling directory. Preserve the old run.json and record.csv without edits. Ancestry is checked through the first record. Retain the prior signed hashes in independent custody. A hash comparison alone cannot authenticate a signature.

The owner list contains U401 and up to two approved exceptions from C407, R122 and R123. Use the exact split from the issued assembly packet. Enter unit, operator, UTC date, instrument record, both boot IDs and prefilled identifiers on every row of record.csv. Preserve step text. Require PASS through I01–I07 and A01–A08 with measured data, uncertainty, scope and space-separated evidence keys from the manifest. Record I07 reviewer, date, rework cause (none if applicable) and owner minutes. A09 stays PENDING with no signature in this sealed copy. After review the independent reviewer signs a separate disposition referencing the SHA-256 of run.json. Never overwrite a failed run.

Keep the unit MAC, physical serial, lot, board and both image hashes, instrument calibration dates and errors, reviewer, CRC and boot history together. The instruments file is the instrument_record. The station artifact is the actual fixture JSON. Its power_trace must match the power_cycle path. Reject a no-op reset even if CRC matches. Inspect the power trace independently. Archive failed runs unchanged and repeat affected ATP rows under a new ID.

Use decimal CSV in acquisition order. Time is in microseconds on the common trigger except the retention files, which use exact seconds. Record time uncertainty separately in time_error_us. Preserve original high-bandwidth records and channel names. Each row must reflect the same instant across channels. Populate measured_bounds with conservative extrema including uncertainty. Never enter synthetic values into a physical run.

| Artifact | Columns in order | Interpretation |
|---|---|---|
| first and retained | start_s,end_s,vin_min_V,vin_max_V,backup_min_V,backup_max_V | Contiguous extrema. Split at zero. Maximum 10 ms throughout first crank and at initial discharge, rise and any overlap of (−1,+1) s. Other retained windows at most 1 s. Subtract voltage uncertainty from every outage minimum. |
| branch_currents | t_us,main_A,screen_A,main_error_A,screen_error_A | Nonnegative simultaneous branches. Add positive errors before finding each peak and the maximum simultaneous sum. |
| loom | t_us,board_V,remote_V,supply_mV,return_mV,error_mV,load_mA,load_error_mA,board_sig_V,remote_sig_V,logger_ratio,reference_psi,reference_error_psi,temp_C | Simultaneous local EXC and SIG at each end referenced to its own return. Record return rise, supply loss and actual calibrated ratio. |
| reset_and_bulk | t_us,cycle,sense,reset_n,worker,detect,sd,write,bleed_mA,leak_mA,residual_mA,error_mA,total_mA | Use 0 or 1, active high for SENSE above threshold, released reset, worker entered, seated contact, SD enabled and first write. |
| display_wire | t_us,id,pressure_Pa,source_us | End of decoded batch, unique ID, integer pascals, independent acquisition time. |
| presentation | t_us,frame,id,glyph_psi | Timestamp each camera frame independently. Include consecutive frame number, matched batch ID and the observed one-decimal psi text. |

**Startup.** Record at least cold and restored power cycles, in cycle_ids order on one increasing clock. Begin before SENSE and end each cycle on first write. Include every transition and pulse, with at most 1 ms between rows. Archive full-bandwidth captures. Worker start follows actual reset release. Verify 150 ms discharge plus 450 ms hold, 30 ms seated continuously after both guard and last contact closure, then 20 ms enabled before write. Include both timestamp errors. Capture retries separately. Enter raw min and max SENSE-to-release delays, which must stay within 180–420 ms after uncertainty. Enter c206_settle_ms as the worst stable start relative to SENSE plus dwell and two timing errors. Record peaks for each current component over all settled rows. Enter their conservative sum including error in bulk_at_write_mA. Preserve all excursions. Reject renewed charging. Limit measured C206 case temperature including error to 105 °C and display peak including uncertainty to 0.90 A pending qualification.

**Display.** Use window_us as a half-open common interval of at least 60 seconds. Capture pre-roll and extend the video through the end. Set concurrent_load true only with simultaneous logging, radio and bus traffic and retain those traces. Use a sequence whose one-decimal psi glyphs uniquely identify samples within 250 ms. The conversion is Pa divided by 6894.757. Acquisition times must advance beyond timing uncertainty. Require at least 20 distinct changes in each full second and 20 Hz over the entire window for both streams. Report rates rounded down to 0.001 Hz, maximum acquisition-to-frame latency and maximum visible gap in ms, including twice time_error_us. The checker also reports missed batches and median and p95 latency. Inspect original camera frames and trigger alignment independently.

**Installed accuracy.** Attach a preapproved pressure_plan JSON with serial, harness, approved_by, approved_on, limit_psi, loads_mA, temperatures_C and pressures_psi. The last three are arrays. Include at least two levels each and both endpoints of 0 and 150 psi. Test every combination on the installed 15 ft loom. Independently verify the reference instrument and approved target. Enter the maximum absolute board SIG/EXC ratio deviation from logger_ratio using worst instrument errors, rounded up to six decimals. Its electronics limit is 0.006. Separately report the worst absolute difference between (logger_ratio − 0.1) × 187.5 and independent pressure, plus reference error, against the predeclared installed_limit_psi. The 95 mV harness limit alone gives no accuracy guarantee.

At first write allocate at most 5 mA to the entire branch. At 3.46 V and 990 Ω allow 3.496 mA bleed, 0.5 mA each for time-dependent leakage, charging and measurement error. Residual charging of 0.5 mA corresponds to 150 µV at nominal R158. Use an instrument with calibrated resolution finer than that limit. Require a 20 ms minimum continuous dwell with no later excursion. Verify the limits throughout retries, partial discharge and temperature extremes. The five-minute leakage specification does not bound the startup value.

A successful numeric screen still requires manual inspection of raw evidence, time alignment, device identities, instrument uncertainty and all signed ITP and ATP rows.
