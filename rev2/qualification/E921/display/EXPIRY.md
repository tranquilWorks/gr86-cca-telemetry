# E9.21 BOX visibility and expiry · HOLD

Time the first confirmed removal of the old pressure and LOW from the original acquisition, including all upstream delay, clock error and observation latency. The maximum is 250,000 µs. See the [receiver observer and issued runs](../characterize/README.md). Only the issued image on the actual 28141 counts for visible acceptance.

## Timing budget

| Term | Upper µs | Basis and required check |
|---|---:|---|
| Age at last permitted numeric decision | 106,000 | [Dash::pressureVisible](dash/dash.h). For wired pressure use the largest of three age estimates including receiver service. Add elapsed receive-to-view ticks once. |
| Timestamp quantization | 1,000 | Both native millisecond stamps truncate. The difference understates elapsed time by less than one tick. Sample time after taking the queue snapshot. |
| Wait to next view | 30,000 | Nominal [PHONE period](dash/dash.ino), [other modes](../dash-link/dash_link/dash_link.ino). A missed interval invalidates this budget. |
| Wake delay | 2,000 | Provisional positive jitter including queue access and task scheduling. Bound the gap between consecutive decisions by 32 ms. |
| Render and submit | 24,000 | Provisional elapsed decision through complete framebuffer transfer, including contention. Require completion within the period with wake and tick allowance. |
| Panel scan | 52,000 | Two nominal 820 × 500 periods at 16 MHz take 51,250 µs. Allow for unfavorable phase and a complete scan after transfer. Verify actual pixel clock and refresh behavior. |
| Optical settling | 25,000 | Provisional worst contrast transition across operating temperatures, including any persistence. |
| Camera observation | 5,000 | Include exposure and spacing to first confirmed frame. Resolve the pressure and LOW regions. Gaps and mixed frames cannot prove disappearance. |
| Clock and implementation reserve | 1,000 | Bound drift, alignment residuals and unmodeled latency. Check under simultaneous bus, oil, recording and UI activity. |
| Paired edge error | 8 | Example with ±4 µs per edge. Use actual calibrated errors at both ends. |
| **Total** | **246,008** | **3,992 µs remaining** for the example. This is a bound under the listed assumptions. |

The direct estimate is the source age encoded by the logger plus the encoded wire bound at 40 µs/byte and receiver loop and service delay. An independent estimate uses the latest HELLO on the same boot. Start with HELLO wire and service delay, add local elapsed ticks since HELLO and subtract the interval from that HELLO to the original acquisition on the logger clock. If a sample repeats, also advance its previous charge by elapsed ticks. Use the **maximum**. This keeps the original expiry when a repeat arrives late. Tick differences telescope to a single endpoint pair for each estimate. Verify sender, receiver and capture clock error over the full 1.8 s HELLO interval against the clock reserve.

[Protocol validity](age.cpp) still includes equality at 250 ms. Presentation has a separate limit. The same predicate gates the advisory. Its RPM, temperature, enable, hysteresis and debounce checks still apply and can turn LOW off earlier. A new boot, fault, untrusted age or intervening invalid snapshot breaks advisory continuity across the overwrite queue. A damaged or skipped frame clears pressure. The sender time, latest acquisition and prior charge prevent a replay from renewing the deadline after a same-boot rejoin. The test includes a delayed packet and the actual serial loop. The wire does not authenticate arbitrary synthetic packets. Compare full captures to the independent logger record. Repeated equal values with genuinely new samples may stay visible. Advice is disabled by default.

## Route limits

- The issued image boots to the six-channel PHONE receiver on a fresh unit. Explicitly select and record each [requested route](../dash-link/README.md). WIRED and HYBRID share the eight-channel receiver. HYBRID never fills a lost wired field with phone data. WIRED lap accuracy still needs the actual course, direction and independent timing. No pressure threshold has been commissioned. A06 also includes the existing legacy warning challenge.
- On MONITOR, the [RaceChrono values characteristic](https://github.com/aollin/racechrono-ble-diy-device#monitor-values-characteristic-uuid-0x0006) gives a channel ID and integer value. It carries no source time. [Formatting](../dash-link/dash_link/monitor_text.cpp) permits oil through 40 ms after receipt of a changed 0.1 psi value. That leaves 66 ms from acquisition through the start of the callback under the 106 ms draw limit. Measure the whole chain. A repeated pressure, even after a withdrawal, cannot renew it. An unchanged value can stay blank. RPM expires after 100 ms from receipt.
- [Three-node replay](../dash-link/sim/monitor-cadence-HOLD.csv) uses the actual publisher and BOX with a scripted phone. At 24 ms writes the [previous renderer](../dash-link/sim/monitor-cadence-alias-HOLD.csv) skipped short RPM changes and showed 16/s. Selecting one unseen RPM less than 30 ms old recovers ≥24/s without delaying pressure. Keep its own receipt time. With 0–35 ms upstream delay and 20–40 ms writes the nine scripted service schedules reached ≥24 RPM and ≥25 oil changes/s. At worst the mock offered oil 54 ms before receipt. Add 10 ms acquisition stress and 40 ms local hold, then 140,008 µs for the rest of the budget. The resulting 244,008 µs leaves 5,992 µs. Applying the [incoming](../dash-link/sim/monitor-cadence-incoming-HOLD.csv) 106 ms local timeout to its own worst 50 ms offer delay gives 306,008 µs. Neither bound covers unmeasured queueing.
- A 60 ms phone period still gives 16/s. At 260 ms upstream delay, 24 RPM and 33 pressure changes/s coexist with 279 ms oil age at draw, even **before** the added conversion allowance. This fails. The same write bytes can describe fresh or late samples. A changing delayed stream defeats a local watchdog. Prefer WIRED or HYBRID. Verify the actual phone, profile and queue under interference, reconnect and loss. If delay cannot be bounded, this mode needs an independent reference to acquisition time.
- [Separate periodic challenge](monitor-phase-HOLD.csv) selects RPM on draws 30, 31 and 32 ms apart with every relative whole-ms phase, phone periods 20–40 ms and 35 ms fixed delay. With 40 ms RPM offers, 58,590 schedules limit the 20-change span to 930 ms for RPM and 810 ms for oil. Keep 26.008 ms for scan phase and edge error. RPM age from the ideal offer can still reach 113 ms in the wider phase test, above the 100 ms replay screen. To stay inside it, bound additional delay including publication age to 22 ms at the worst phase. The [20 ms PID request](../dash-link/sim/monitor-fast-HOLD.csv) cuts ideal RPM age to 93 ms. It consumes 50 notifications/s each for oil and RPM plus about 11 for GPS and 6 for sustained status, or 117 of 120/s. Adding even ten more per second exceeds the shared budget. Keep the normal profile pending actual filter, load and transport evidence. The phone owns its filter requests. Never suppress storage warnings or required fields to meet timing.
- Both phase challenges use periodic delivery. The faster one also needs a bound on actual CAN acquisition before offer. Include arbitration, cache age, interleaved transactions, retries and optical transition in the real A06 capture. Recheck if the requested interval, task scheduling, clock or phone changes.
- [Eight-channel sweep](route-rate-HOLD.csv) tests both formatted outputs with contradictory phone values, every 100 µs of phase over a shared 60 s. All 187 service cases reached at least 22 changes each in aligned seconds. Worst 20-change span 932,000 µs plus 26,008 µs scan phase and paired uncertainty leaves 41,992 µs. Maximum modeled oil age at draw was 101,408 µs. The two slower controls miss at 15 and 19. Verify actual task intervals, LCD transfer, optical response and power interruptions separately. Host timing assumes reproducible render times and cannot bound a stalled panel.

## A06 optical supplement

Keep the complete original A06 requirements. For each Monitor, Hybrid and Wired run drive two independent changing streams with unambiguous mappings. Use uniquely identifiable sequences of actual pressure and RPM values. Retain the calibrated acquisition clock, raw CAN, ADC, BLE and wire logs as applicable, wide-angle mode and serial proof, and synchronized raw video resolving the full pressure, RPM and LOW areas. Include all drops and restarts. Reject ambiguous IDs, inferred substitutions, clipped data, uncertain transitions or unbounded upstream time. Pressure zero is a number. Run without a commissioned warning. Independently perform the required expiry and interruption challenges.

Run `python3 -B operator/visibility.py "$capture"` from E921 before human A06 disposition. Use separate private ASCII comma-separated files with exactly these headers. All times are whole µs on the same aligned clock. Report conservative per-edge error, including exposure, digitization, synchronizer residual and drift. Use the SHA-256 of each actual application and verify against the unit's full readback.

| File | Header and meaning |
|---|---|
| index.csv | `mode,run_id,box_sha256,logger_sha256,error_us,start_us,stop_us` one unique run per MONITOR, HYBRID and WIRED, minimum 60 s each. Place the stop at the independent pressure cut. |
| MODE/oil.csv, MODE/rpm.csv | `id,acquired_us,visible_value` each original acquisition in increasing time, IDs 1 upward independently. Expected glyph values in tenths of psi and integer rpm respectively, from independent stimulus and calibrated decoding. Stop oil by the cut including error. |
| MODE/camera.csv | `camera_us,oil_id,psi10,rpm_id,rpm,low` every exposure. Use empty paired ID and value for a confirmed blank. Require numeric preroll and uninterrupted changing input, LOW 0, spacing including error at most 5 ms, at least 250 ms postroll and no oil restart. |

Use only distinct glyph changes with changed acquisition IDs. Bound each change by the previous and current observations with adverse errors. Test both channels in **every** complete rolling second. Assign each visible pressure run to the earliest ordered matching source, including skipped samples. Charge through first observed replacement or extinction and reject redisplay. A newer ID with the same glyph earns no new time. A 294 ms late-blank control with a relabeled final sample must fail. The [calculator](../operator/visibility.py) validates arithmetic and file linkage only. A reviewer must verify clocks, identities, true acquisition-to-glyph matching and capture integrity against originals. Repeated IDs cannot earn changes. Missing evidence blocks A06.

## Offline reproduction

~~~sh
bash display/test.sh
python3 -B display/expiry.py --challenge
python3 -B display/rate.py
python3 -B display/monitor.py
bash dash-link/check.sh
python3 -B operator/visibility_trial.py
~~~

The historical rate controls, reset phases, bad age, queue overwrite and missing batch tests remain active. [Image replay](../images/README.md) verifies the issued and instrumented builds separately. No synthetic run establishes physical readiness.
