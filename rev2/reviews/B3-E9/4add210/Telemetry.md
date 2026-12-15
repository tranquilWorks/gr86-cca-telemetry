# Telemetry and display remediation

Apply these changes to the successor of `4add210`. Paths start at `rev2/qualification/E9`. Logger files are relative to `firmware-source/firmware/rev1/cca_telemetry`. Keep the supplied probes as baseline witnesses and add assertions to the maintained tests. Run `bash tools/test.sh` in the candidate and regenerate the affected example outputs and image identities.

## T1 · Reject discontinuous UTC and impossible recording joins

[Clock cases](probes/probe_clock_jumps.py) · [Baseline results](evidence/probe_clock_jumps.txt)

Four consecutive one-second PPS edges with UTC seconds 10, 11, 15, 16 currently produce two internally consistent intervals. The code accepts six UTC seconds in three boot seconds. The next recording starts at second 20 and receives an unjustified 4.000 s ±700 µs gap.

1. In `desktop/reconstruct.py`, extend `Clock.finish()` to validate continuity **between** candidate intervals before indexing them. Track boot microseconds, edge count, full dated UTC, uncertainty, recording identity and source block at both ends. Deduplicate shared endpoints of adjacent intervals. Handle 32-bit PPS counter wrap and calendar midnight explicitly. Compare elapsed UTC with elapsed boot time and the observed edge count wherever that count is continuous. Bound permissible error using endpoint uncertainties and justified oscillator drift over elapsed time. Preserve the existing ±250 µs cadence screen. Treat missing or ambiguous evidence as unknown.
2. On a contradiction, split the time mapping, record the affected observations and reason, and flag the manifest and index for review. Keep known-good raw and boot-relative samples. Prevent binary search across discontinuous UTC runs in `Clock.solution()`. Apply the same boundary to `Clock.map()`, oil timing, trajectory smoothing, plots and exports. Resume local interpolation only inside a newly qualified run of consecutive, uniquely dated anchors. Never infer elapsed time across a disputed jump solely from a later valid pair.
3. In `decode()` preserve first and last verified bounds in acquisition order. In `desktop/trip.py` track the last observed boot range per unit and boot identity across the whole plan. Reject same-boot overlaps, regressions and incompatible UTC offsets, even when UTC ranges appear disjoint. Allow monotonic time to restart on a genuine new boot. Require trusted UTC on both sides and positive separation exceeding combined uncertainty for a numeric gap. Preserve unknown duration when evidence is insufficient. Clear stale coverage files on rejected retries.

**Acceptance.** Add cases to `desktop/test_review.py`. The 10, 11, 12, 13 control followed by 20 retains 7.000 s ±700 µs with the 100 µs fixture bound. Forward jumps, backward jumps, same-boot overlap and damaged identities must never yield a clean precise join. Cover missing pulses, wrap, midnight, unqualified phase, torn final records, a legitimate same-boot split and recovery on a new boot. A crank reset may create a new file. Its timeline must show the interruption without interpolating through it.

## T2 · Preserve withdrawals through recording and replay

[Dual-talker probe](probes/probe_void_rmc.py) · [Observed disagreement](evidence/probe_void_rmc.txt) · [10 Hz control](evidence/probe_10hz.txt)

A valid GPRMC followed 10 ms later by a void GNRMC for the same epoch withdraws live position while the file still yields latitude 33.75° as observed. In `cca_telemetry.ino`, `wired::updateRmc` runs before the duplicate branch skips SD capture.

1. Preserve the existing live withdrawal in `src/protocol/live.cpp`. On a newly invalidated epoch, persist a correction keyed to the original epoch ID and dated solution with its own receipt time. Keep valid duplicate talkers idempotent and preserve the 500 ms freshness rule. Avoid advancing cadence or renewing a withdrawn fix.
2. Check `src/recording/session_record.h`, recorder loss handling and `../tools/read_session.py` together. Use a representation that cannot silently leave stale valid data in supported readers. Document compatibility, bump the format or decoder when semantics require it, preserve old-file decoding and fail explicitly on unsupported evidence. Test writes lost to queue pressure and interrupted records.
3. In `Clock.finish()` reconcile retractions before exporting solutions. Use date, block, identity and epoch to disambiguate repeated times. Invalidate affected anchors, position and speed, and break the track in `desktop/analysis.py`. Keep receipt time for diagnostics. Propagate disputed quality to the index and coverage checks. Restore usability on a fresh validated epoch.

**Acceptance.** Compare live and decoded state after valid/void, void/valid, valid duplicates, GGA no-fix on either side, and retraction across a file boundary. Preserve all 303 timed channel values in the qualified 101-solution test, including fractional epochs. With no measured phase bound, timed values stay unavailable and raw observations remain inspectable. Measure actual PPS phase and solution correspondence on hardware before supplying a production bound.

## D1 · Publish a coherent lap and delta

[Display probe](probes/display.py) · [Replay and timing results](evidence/display.txt)

In `src/monitor.cpp`, `Monitor::values()` can change published fields before checking the refresh start. A queued lap written 1 µs before a refresh but serviced afterwards displayed lap 3 with lap 2’s −123 ms.

- Gate writes on callback arrival time before mutating values, timestamps or validity. Associate staging with the current connection and refresh. Commit a valid pair together, preserving reverse-order delivery. Suppress an ambiguous pair on partial change, lap transition, timeout, failed indication, unsubscribe or restart. Test conflicting, duplicate and sentinel fields.
- In `snapshot()` and `display/dash/dash.h` account for the oldest contributing receipt and elapsed transport time. Avoid refreshing both ages when the last fragment arrives. Preserve the wire contract or explicitly version the age semantics. Expire locally even between the 250 ms monitor frames.
- Exercise both sides of the request boundary and the exact boundary in `../tests/test_monitor.cpp` and the display emulator. Require lap 3 with +47 ms only after coherent completion. A 1.45 s fragment split must leave the old delta hidden by 1.50 s from its receipt. Check reconnect and timer rollover.

## D2 · Verify distinct pressure updates at the screen

The 50 ms subscription delivered 1,200 batches in 60 s. With 5.05 ms service, a 40 ms renderer selected only 18.75–19.33 distinct updates/s across 400 phases.

Trial the six-channel subscription at 35 ms in `display/dash/dash.h`. Keep the 40 ms render schedule initially. The simulation reached 22.35–22.98 distinct updates/s at 5.05 ms service and 25 at 3 ms. Retain absolute deadlines in `src/protocol/endpoint.cpp`, skip missed periods without bursts and verify subscription ACK, poll windows, status traffic, UART turnaround and source age. Run the current and proposed periods under jitter, SD writes, BLE load and reconnect. Confirm that pressure acquisition and logging deadlines still hold.

**Acceptance.** On the 28141 BOX use a changing pressure ramp with identifiable steps, synchronized decoded RS-485 and camera captures. Require at least 20 new batches/s and 20 distinct visible updates/s over the same sustained test intervals. Count missed steps, freezes and repeated frames. Report source-to-screen latency distribution and worst gap. Keep the physical check open until measured.
