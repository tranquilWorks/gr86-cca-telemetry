# E9.11 · Pressure expiry on the BOX

Start at the source acquisition and stop at the first optical confirmation that the previous number **and LOW** have gone. The upper limit is **250,000 µs including uncertainty**. Apply this to the [issued runs](../bench/first-article/trace/README.md) on the installed panel. These host bounds are provisional. Reopen the finding if a measured term exceeds its allocation or the end-to-end limit fails.

## Timing budget

| Term | Upper µs | Basis and required check |
|---|---:|---|
| Age at last permitted numeric decision | 106,000 | [Dash::pressureVisible](dash/dash.h). Use the largest of three age estimates including receiver service. Add elapsed receive-to-view ticks once. |
| Timestamp quantization | 1,000 | Both native millisecond stamps truncate. The difference understates elapsed time by less than one tick. Sample time after taking the queue snapshot. |
| Wait to next view | 30,000 | Absolute [task period](dash/dash.ino). A missed interval invalidates this budget. |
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

## Host challenge

From the E9 directory, run `bash display/test.sh`, `python3 display/expiry.py`, `python3 display/expiry.py --challenge` and `python3 display/rate.py .`. The compiled [view test](expiry.cpp) uses the sketch's actual view function, one-slot queue semantics, encoder, decoder and advisory. It substitutes a clock, drawing calls and LCD. The [original 30 phases](../checks/240/expiry.txt) now request STALE by 135 ms. Additional phases vary sub-tick source offsets, RX load, wake delay and wrap. The external optical gate receives distinct equality and overrun stimuli.

The [first trial at 100 ms](../checks/240/expiry-before.csv) suppressed 352 valid draw opportunities. The [successor sweep](../checks/240/display.csv) found a peak charged age of 103,880 µs and no such dropouts at 106 ms in the 322 supported schedules. The maximum span to 20 distinct changes was 930,000 µs. The rate calculation assumes repeatable render and optical delays. Minimum distinct draw spacing was 28 ms, longer than the assumed 26 ms scan period. Even allowing one additional scan of phase shift and 8 µs paired error, 20 changes fit in a second. Inspect [stalls](../checks/240/oil_stalls.csv), [rejoin](../checks/240/rejoin.csv) and [adverse controls](../checks/240/display_controls.csv) separately. Earlier [E9.10 results](../checks/631/display.csv) remain available.

Measure actual visible changes in every full second and the complete interval to invalidation with a synchronized camera. A scheduler overrun, insufficient optical response, panel freeze or ambiguous capture fails qualification. The observer build requires its own measured effect bound.

## Build identity

Run the [build recipe](../SOFTWARE.md#build-and-regression) twice per role, using fresh output directories. Run `python3 display/check_build.py "$out"/{dashA,dashB,traceA,traceB} "$out"`. Compare `issued.json` with the [pinned sources](../checks/240/issued.json), both application files with their respective issued and characterization copies, and both partitions with the frozen file. The [comparison record](../checks/240/build.txt) includes both embedded ELF fingerprints and the [observer profile](../bench/first-article/trace/profile.json).
