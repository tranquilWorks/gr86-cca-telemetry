# A01 · First durable telemetry

**Physical acceptance is pending.** Use the [approved fixture procedure](CAPTURES.md#cold-start-and-automatic-return). A crank reset is allowed. Start one clock at the first F1 crossing with ignition present. Keep that origin through every automatic retry. Report each cycle and the worst corrected recovery. Use a separate record for BLE.

## Signals and originals

Collect the following on a common trigger for each cold and restored run. Keep the independent instrument files, setup, calibration and uncertainty budget in `scope_power`. Preserve the exact captures and quality receipts under separate custody. A manual time entry cannot stand in for a missing channel.

* Capture F1, ignition, input gate, SENSE, reset release, detect contact, switched socket supply and enable, clock, CMD and DAT0, with both UART0 directions. Keep the original power and bulk channels in [reset_and_bulk](CAPTURES.md#time-series), including the first bus activity and every off edge. Resolve contact interruptions separately from a failed mount. Also retain the measured BLE request and response.
* Trace the card traffic through a successful write and synchronization. Reconstruct the first 96 logical bytes of the successful GR1 file from the bus, in file order. Save the initial GH2, GB1 and first chained 32-byte data record, including CRCs, as 192 hex digits. Check the file after safe shutdown. File creation alone cannot establish the successful `fsync` time. The worker's own successful sync stamp and the matching bus evidence are both required.
* Keep the UART stream through the closing boot reply and preserve continuous power at least through both successful recovery edges plus their errors. A missed status, UART loss, saturated time, queue overflow or unresolved timebase invalidates the trial. Preserve any indicated loss and review it against the interruption test.

## Capture one cycle

Run these host commands from `bench/first-article`. Only use a separately approved procedure to interact with hardware. The helper prints text and reads files. It never transmits commands. Enter the run identity, `utc_date`, firmware SHA, media, `cycle_ids`, `channels.reset_and_bulk` and the A01 `reset_and_bulk.acquisition_id` in the draft first. Replace `RUN_ID` and `CYCLE` with actual values. Create new files for each cycle.

~~~sh
python3 sd_start.py RUN_ID/draft.json CYCLE > RUN_ID/CYCLE-plan.json
~~~

1. On the same powered boot after the expected recovery, use the two planned commands, in order, on the 115200 baud 8N1 console. Preserve their transmitted LF bytes. Save the first complete `BOOT` reply as `CYCLE-open.uart` and the entire `SHOW STATS` reply from the CCA Stats heading through the closing equals line and delimiter as `CYCLE-stats.uart`. Retain LF or CRLF exactly. Do not retype, strip or reorder lines.
2. Produce the final challenge from the opening identity and both exact responses. Use that single command on the same boot and preserve its original response in `CYCLE-close.uart`.

~~~sh
python3 sd_start.py RUN_ID/draft.json CYCLE --close RUN_ID/CYCLE-plan.json \
  RUN_ID/CYCLE-open.uart RUN_ID/CYCLE-stats.uart > RUN_ID/CYCLE-close-command.uart
~~~

3. Assemble the packet without transcoding the replies.

~~~sh
python3 sd_start.py RUN_ID/draft.json CYCLE --close RUN_ID/CYCLE-plan.json \
  RUN_ID/CYCLE-open.uart RUN_ID/CYCLE-stats.uart --reply RUN_ID/CYCLE-close.uart \
  > RUN_ID/CYCLE-packet.json
~~~

4. Complete only the measured fields below. Put each packet under its exact cycle ID in the `startup_uart` JSON object. Preserve all raw files and transcripts. The [synthetic example](../../checks/019/examples.json) uses a shortened mock status for readability. A bench run must keep the complete reply. Compare the actual analyzer transcript under independent custody.

| Fields | Meaning |
|---|---|
| `lost` | Count dropped console bytes or records. Require zero, along with zero reported attempt and logger drops. |
| `opening_end_us`, `request_end_us`, `response_start_us`, `response_end_us`, `closing_end_us` | Common trigger times of the last opening reply bit, final SHOW STATS command bit, first and last response bits, then final closing reply bit. Finish before the next cycle. |
| `mapping` | Fit `common_us = epoch_us + native_us × (1 + ppm / 1,000,000)`. Include positive worst offset residual in `residual_us` and positive remaining frequency uncertainty in `rate_error_ppm`. |
| `bus` | Use the matching receipt, cycle and trigger, successful one-based `attempt`, `prefix_hex`, `header_complete_us` after both header slots and `first_data_complete_us` at the end of the first complete data transfer. Use measured common times. Allowing for alignment error, the first data transfer cannot finish before the timestamp of its chained record. |

Determine clock origin and rate from the independent reset, SD enable, traffic and UART timing with multiple separated anchors. Include propagation and alignment errors. Validate the fit over the entire interval. Never select an epoch to admit a suspect timer. The [parser](sd_start.py) screens absolute rate correction plus residual rate error at 250 ppm. At each relevant native stamp `u` the budget `1.501 + residual_us + rate_error_ppm × u / 1,000,000` must fit one edge allowance `e = 1000 × time_uncertainty_ms` in µs. This includes one native microsecond with drift and nearest-microsecond export. Keep positive measured uncertainty and round projected times to nearest microsecond, ties to even.

## Compare against the producer

The [issued worker](../../firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) records every attempt. Map its native `detect enable access mount data sync` to the [attempt array](CAPTURES.md#additional-e910-files) using `write` for data. A zero suffix on an aborted attempt becomes JSON null. Record worker start on every attempt. Never replace an earlier failed row. Use actual off time for `abort`. Check the retry counters, slower clock and errno against contact and bus evidence. No successful sync may precede the final attempt. Match `SD start us` to that attempt, including `synced_data`. Two separate timestamp loads can differ slightly.

The one-second timer is initialized inside `writeSession` after the header is processed. Each `millis()` truncates the native microsecond clock. For native timestamps require `floor(sync/1000) ≥ floor(mount/1000) + 1000`. Apply the same check to the earliest possible header completion by inverting the measured mapping at `header_complete_us − 2e`. Both are necessary lower bounds. A write can occur just before an eligible sync. The host worker's 1,008 ms interval is one observation.

Use the latest of the aligned successful sync stamp, summary synced-data stamp and `recording_ready` edge. The corrected elapsed interval is that time minus the original `input_good` crossing plus `2e`. Require ≤5,000,000 µs. Enter the maximum across cycles as `sd_s`. A 4.170 s mount leaves insufficient time. A header sync or write cannot end this timer. The [compiled controls](sd_test.py) also test 5,000,001 µs, a real delayed worker and a first write only 1 ms ahead of sync.

The witnesses can expose a contradiction or a replaced transcript. They cannot authenticate a physical recording, guarantee media persistence through power loss or prove rail behavior. Keep [A08](ATP.md) cuts, file readback, trace alignment and independent disposition open until measured.
