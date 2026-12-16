# A06 · Two measurements on one BOX

**Characterization equipment only.** Keep the [issued display application](../../../checks/images/dash.ino.bin) and its identity unchanged. The [bench application](GR86RX10-bench-only.bin) is a separate build for a controlled test. No board operation, upload or acceptance is authorized by this document.

The [issued sketch](../../../display/dash/dash.ino) reads `micros()` inside its receiver loop. The wire carries neither previous loop entry nor frame-call time. The [two-schedule replay](../box_test.py) found 1,914 different decoder ages with identical bus and simulated camera observations. No independently validated, nonintrusive method for reading those locals is available here.

| Run | What the observation supports | What remains to verify |
|---|---|---|
| Issued application | Actual encoded bus traffic, turnarounds, grant use, pressure, camera rate, expiry and automatic return | Internal receive latency is unobserved. Do not enter it on an issued trace. |
| GR86RX10 | Frame entry, loop timings, actual decoder state and transmit brackets on the instrumented receiver | Measure perturbation and compare to issued behavior. This run cannot qualify the issued image. |

Keep the same SKU 28141 unit, board, panel, harness, media, configuration and load. Record its exact revision, verified image readbacks and how the eFuse ID was read. See the [Waveshare hardware guide](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B) and [schematic](https://files.waveshare.com/wiki/ESP32-S3-Touch-LCD-4.3B/ESP32-S3-Touch-LCD-4.3B-Sch.pdf). Verify 16 MB flash, 8 MB PSRAM, native USB availability, port isolation, ground reference and absence of backfeed on the purchased unit before commissioning. Stop if the port is unavailable or interferes with RS-485 or power.

## Rebuild without device access

Use the [pinned Arduino installation](../../../SOFTWARE.md#build-and-regression) on Linux. Set `DISPLAY_CONFIG` to its absolute CLI YAML path and `DISPLAY_CLI` to Arduino CLI 1.3.1. From `rev2/qualification/E9/bench/first-article` run the following in a disposable workspace.

~~~bash
set -euo pipefail
build=$(mktemp -d)
bash trace/build.sh "$build/a"
bash trace/build.sh "$build/b"
cmp "$build/a/observe.ino.bin" "$build/b/observe.ino.bin"
cmp "$build/a/profile.json" "$build/b/profile.json"
sha256sum trace/GR86RX10-bench-only.bin ../../checks/images/dash.ino.bin
~~~

The script requires ESP32 core 3.3.6, stages copies of the pinned sketch, `Dash` and shared decoder, then verifies [profile.json](profile.json) and the exact application. The profile pins every staged source, partitions, binary SHA-256 and the ELF digest embedded in the running descriptor. A mismatch requires review. [Build evidence](../../../checks/019/build.txt) records three builds. Leave the issued image pins and both firmware trees alone.

## Prepare before either run

Use an open `RUN_ID/draft.json` and an immutable configuration file. Fill the lot, unit, serial, UTC day, harness, media, logger and display hashes, analyzer channel and artifact paths. Obtain the quality-issued A06 receipt for `issued_presentation.acquisition_id`. Run the commands below from the first-article directory. Substitute the actual directory and BOX eFuse MAC as 16 uppercase hex digits in `ESP.getEfuseMac()` order.

~~~sh
python3 box_capture.py prepare RUN_ID BOX_EFUSE_HEX --span-us 61200000
~~~

Copy the printed second ID to `artifacts.presentation.acquisition_id`. Keep the two distinct IDs in `box-plan.json`. Do not change the identity, role, capture IDs, span or images after arming. The setup token covers them. Use a separate logger boot and camera original for each run. Preserve raw analyzer, console, trigger, load and video originals in quality custody. Use the [example packet](../../../checks/019/examples.json) only to see field names and units.

Both runs require the [full healthy-load measurement](../CAPTURES.md#complete-display-capture). Use a 60 s or longer common window, pre-roll, camera through the end and poll grants on either side. Start the analyzer at the complete opening HELLO. Timestamp first start and final stop bits, preserve COBS bytes including `00` and log turns independently. Record actual visible glyphs and independent source times. Verify concurrent CAN, BLE, SD and display traffic. Use separate `window_us`, `time_error_us`, `bus_edge_error_us`, `display_epoch_us`, `concurrent_load` and measured metrics for each run. Enter issued values under `issued` in the plan, bench values in the run draft.

On each boot, after the timed workload, save the unedited logger `SHOW STATS` and verify the `CAL BOOT` token against HELLO. For each role set `logger_boot`, copy the exact `Oil timing:` line including delimiter to `oil_reply`, and enter positive `oil_error_us` including clock and measurement uncertainty. Require the 10 ms acquisition and 20 ms publication settings, zero violations and maximum plus error ≤5,000 µs. The producer exports one worst value since boot. It bounds every interval conservatively.

## Issued application

Use `issued_analyzer` with exactly `t_us,start_us,direction,byte_count,frame_hex`. Use the [shared CSV columns](../CAPTURES.md#time-series) for `issued_display_wire`, `issued_bus_turns` and `issued_presentation`. Retain `issued_camera`. Enter measured `rs485_min_guard_us`, `rs485_wire_Hz`, `visible_Hz`, `presentation_latency_ms` and `max_visible_gap_ms` under `issued.metrics`.

Collect two independent power interruption captures in `issued_recovery.cycles`, first `at_hello` then `after_hello`. For each use the A06 `capture_id`, actual `automatic` status and the following synchronized observations. Preserve the outage on the external timeline.

* Record `previous_hello_us`, `old_source_us`, `cut_us`, `last_live_us`, `expired_us` and `expired_glyph`. Bound expiry at the first confirmed invalid optical result. Include measurement error. A final live pixel before 250 ms alone cannot demonstrate timely invalidation.
* Record restored F1 `good_us`, new `logger_epoch_us`, the new HELLO and first usable pressure packet as `hello` and `sample` with the five analyzer fields. Preserve three fresh conversion times as `clean_us`, the matching `source_us`, `fresh_visible_us` and `glyph_psi`. Verify boot change, no manual action, correct text and pressure and HELLO freshness. Retain both actual reset-to-valid and reset-to-visible times. Enter the maximum visible interval from restored good plus two timing errors as `measured_bounds.display_recovery_s`.

~~~sh
python3 box_capture.py issued RUN_ID
~~~

This command checks the external evidence on its own. It reports `characterization=PENDING` and never grants release.

## Characterization target

Use only a separately approved BOX already running the verified bench build. Record the independently measured application digest. The host collector checks that value, sends a challenge on native USB hardware CDC and checks the returned BOX ID and running ELF digest. Keep the logger quiet until the collector prints `ARMED`. Start the workload on the opening HELLO. Record through the first logger frame following the terminal grant.

~~~sh
python3 box_capture.py collect RUN_ID --port /dev/ttyACM0 --observed-sha256 "$MEASURED_BENCH_SHA256"
~~~

The collector expects an existing USB device with raw access. Use the assigned port. The default span is 61.2 s from first frame call. Select 60–120 s before arming to bracket both ends of the measured window. Allow for the final grant, response, logger resume and export within the 160 s collector timeout. Budget at most 16,384 valid logger frames. No wrapping or sampling of records is allowed. Preserve failures and restart with a fresh capture identity for any truncation, stall, loss or overflow.

Use `trace_wire` with the five external analyzer columns and `display_wire`, `bus_turns`, `presentation` and `camera` with their ordinary bench meanings. Preserve the collector's `trace_binary`. Enter the measured mapping and perturbation results below in `characterization`. The following commands produce `trace_oil`, then `analyzer` and `receiver`, then `display_runs`. Set each matching artifact path in the draft. Use fresh output filenames.

~~~sh
python3 box_capture.py oil RUN_ID
python3 box_capture.py export RUN_ID
python3 box_capture.py index RUN_ID
~~~

`oil` assigns the measured boot-wide upper bound to every telemetry interval by wire sequence and time. `export` derives the actual receiver columns from the binary and raw packets. `index` binds original and derived file digests. The [inspector](../inspect_run.py) regenerates the columns and checks both scopes before admitting the run for manual review. Keep any missing input pending.

## Clock fit and observer effect

1. Use one calibrated analyzer clock. Fit `common_us = common_epoch_us + local_us × (1 + ppm / 1,000,000)` over independently observed transmitter edges, using both ends and intermediate anchors. Set `mapping.clock` equal to `channels.analyzer`, `units` to `us`, and `error_us` to a positive worst residual including timer quantization, drift, trigger alignment and path uncertainty. Verify against held-out turns throughout the capture. The screen requires |ppm| ≤250 and error within `time_error_us`. The display clock is independent of the logger.
2. Check every reply's encoded millisecond timestamp and observed wire edges against the recorded before-write and after-flush brackets. Allow the measured mapping and bus errors plus at most one encoded byte of path delay. Every logger packet must match receiver sequence and decoded CRC. Retain wraparound, guard, service and age checks. An offset fitted independently for each frame is inadmissible.
3. Measure a paired workload in alternating issued and observer runs on the same setup. Compare matched poll-to-reply residuals, visible latency, frame gaps, losses, expiry and both guards under the same stimulus. Record all repetitions. Use the worst absolute paired shift in bus response timing as `ab_shift_us`. Check timing and throughput separately on each actual image. Investigate any changed presentation, missed or extra frames or altered expiry.
4. Measure the two timestamp calls, entry hook, branch and post-store costs omitted by the internal store timer using independently timed calibration runs on the same hardware. Include timer precision, comparison uncertainty, PSRAM contention and variation at worst load in `extra_cost_upper_us`. Retain the method, raw timings and A/B comparisons with the originals. Require `max(max_observer_store_us, ab_shift_us) + extra_cost_upper_us ≤ 40`. This engineering screen uses one 8N1 byte at 250 kbaud. It gives no extra allowance against the 200 µs guard, 12 ms grant, 250 ms freshness or 20 Hz optical requirement. Unmeasured terms or excess perturbation leave characterization open.

## Binary export

[The staging hook](stage.py) calls the same decoder and `Dash.frame`. The loop records into 1,310,720 bytes of preallocated PSRAM. No diagnostic output, allocation or host transfer occurs in the timed path. The receiver stops after the first valid non-poll logger frame following a poll at or beyond the span. [The producer](recorder.h) exports once, after timing ends.

| Block | Little-endian layout and units |
|---|---|
| Arm | Byte `!`, 32 bytes of SHA-256 setup token from [token](../box_trace.py), four-byte span in µs. Response `GR86RX10 ARMED` with CRLF. |
| Header | 112 bytes, `<8s32s32sQ8I`. Magic `GR86RX10`, token, ELF SHA-256, eFuse ID, version 1, record width 80, retained and total counts, overflow, skipped, decoder errors and maximum store time in µs. |
| Event | 80 bytes, `<QQ9Ii6I`. Absolute call µs and logger boot, ordinal from zero, logger sequence, frame CRC, type, previous and current loop µs, current, oil and last HELLO ms, signed oil Pa, oil age µs, validity, TX start and finish µs, store µs and response flag. |
| Trailer | CRC-32 of all preceding bytes. Any missing or trailing record invalidates the export. |

Subtract loop timestamps modulo 2³² for `late_us` and subtract loop from call modulo 2³² for `service_us`. The [converter](../box_trace.py) checks actual decoder age against transmitted age plus upper wire time and both measured intervals. The [host test](../box_test.py) uses the shared C++ collector, a pseudoterminal and the operator commands. Run `python3 test.py --only box` from the first-article directory. Physical fidelity, calibrated residuals, USB and optical measurements remain open.
