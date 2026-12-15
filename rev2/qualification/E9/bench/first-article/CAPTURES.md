# Synchronized first-article records

Run from this directory. Use a new directory for each run. Generate draft.json and record.csv with the first command. Enter all channels, instrument records and artifact paths, perform the required inspections and preserve originals. The second command binds SHA-256 digests without replacing an existing run. Use a fresh run with `--retest-of PREVIOUS_ID` after a failure.

```sh
python3 traveler.py RUN --start LOT SERIAL RUN_ID
python3 traveler.py RUN
python3 inspect_run.py RUN
```

Keep the unit MAC, physical serial, lot, board and both image hashes, instrument calibration dates and errors, reviewer, CRC and boot history together. The instruments file is the instrument_record. The station artifact is the actual fixture JSON. Its power_trace must match the power_cycle path. Reject a no-op reset even if CRC matches. Inspect the power trace independently. Archive failed runs unchanged and repeat affected ATP rows under a new ID.

Use decimal CSV in acquisition order. Time is in microseconds on the common trigger except the retention files, which use exact seconds. Record time uncertainty separately in time_error_us. Preserve original high-bandwidth records and channel names. Each row must reflect the same instant across channels. Populate measured_bounds with conservative extrema including uncertainty. Never enter synthetic values into a physical run.

| Artifact | Columns in order | Interpretation |
|---|---|---|
| first and retained | start_s,end_s,vin_min_V,vin_max_V,backup_min_V,backup_max_V | Contiguous extrema. Split at zero. Maximum 10 ms throughout first crank and at initial discharge, rise and any overlap of (−1,+1) s. Other retained windows at most 1 s. Subtract voltage uncertainty from every outage minimum. |
| branch_currents | t_us,main_A,screen_A,main_error_A,screen_error_A | Nonnegative simultaneous branches. Add positive errors before finding each peak and the maximum simultaneous sum. |
| loom | t_us,board_V,remote_V,supply_mV,return_mV,error_mV,load_mA,load_error_mA | Differential excitation, positive supply loss and return rise. Use the larger summed or differential loss plus two channel errors. Respect the 95 mV and 75 mA caps. |
| reset_and_bulk | t_us,sd,write,bleed_mA,leak_mA,residual_mA,error_mA,total_mA | Relative to U202 rising trip. Use integer logic states and at most 1 ms separation, with worst observed values through first write. Record the start of the final continuous dwell as a sample. Include timing uncertainty in reset extrema and the strict 180 ms design guard. |
| display_wire | t_us,id,pressure,source_us | End of each decoded sample batch, unwrapped unique batch ID, changing pressure code and source time. |
| presentation | t_us,id,pressure | Each synchronized camera observation with its decoded batch ID and same pressure code. Include pre-roll. Redraws add no changes. |

Use window_us as a half-open common interval of at least 60 seconds. Exclude batches preceding it from the delivered count and visible changes. Round each rate down to 0.001 Hz. Report latency maximum in ms. The checker also returns median, p95 and maximum microseconds, missed count and worst gap. Review stalls and source freshness independently.

At first write allocate at most 5 mA to the entire branch. At 3.46 V and 990 Ω allow 3.496 mA bleed, 0.5 mA each for time-dependent leakage, charging and measurement error. Residual charging of 0.5 mA corresponds to 150 µV at nominal R158. Use an instrument with calibrated resolution finer than that limit. Require a 20 ms minimum continuous dwell with no later excursion. Verify the limits throughout retries, partial discharge and temperature extremes. The five-minute leakage specification does not bound the startup value.

A successful numeric screen still requires manual inspection of raw evidence, time alignment, device identities, instrument uncertainty and all signed ITP and ATP rows.
