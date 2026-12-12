# H2 BASE-3 recheck

**Keep the PCB for one instrumented first article. Hold the 25-board order.** A gap during starter engagement and one clean automatic reboot are acceptable. The useful test is whether recording restarts on the seated card, once, without another key cycle, a phone or a card pull. The three issues below affect the host test. None demonstrates a physical board fault.

Reviewed [c6b4b31](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/c6b4b311a9fa23bad397c8df1672f0c05b4e2207) against 9cb5afe. [Submitted evidence](../ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/crank-review.md) · [Station protocol](../ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/station/protocol/crank.md) · [Recorder](../../../firmware/rev1/cca_telemetry/src/recording/recorder.cpp)

## What held up

- Verified the package manifests. The PCB, manufacturing data, BOM, placements and firmware binaries remain unchanged. The PCB SHA-256 is `0d8e5f676846cfb9301099ec459a6f382ae98212f143487818d11fd61c585e8d`.
- Replayed all 148 crank model rows with ngspice via its shared library. The published fields matched across 48 dynamic events, 72 returns, 16 load cases and 12 late stops. For the issued circuit, all 24 returns eventually regulated and 20 met the clean-transition criterion. The other four are two corners at two solver steps, with ignition held at an 80 ms, 8.260 V battery shelf, 0.99 A output demand and a 0.25 Ω loop. The finer runs show 115 and 61 U121 enable transitions. These counts cannot establish firmware resets or field failure rates.
- All 14 modeled load cases from 0.15 through 0.95 A at that shelf were clean. Measure actual reset and boot current before changing the input network. If the same cycling occurs on the physical fixture, reopen the restart circuit and its operating-range tradeoff. A brief loss of data alone does not justify a redesign.
- All seven original station suites passed. The FA24 reducer now rejects both the 4.65 V TP122 injection and the 1.90 V 3V3 injection. The saved synthetic recording reproduced the submitted JSON exactly.

## Fix the station before relying on automatic acceptance

| Synthetic evidence accepted by the issued checker | Proposed check |
| --- | --- |
| ESP_EN released at 605 ms while U202.1 stayed asserted until 705 ms | Require ESP_EN to remain low through supervisor release, accounting for sample spacing and edge uncertainty. The PCB connects SUP_RESET_RAW to ESP_EN through R203. |
| 3V3 remained at 2.80 V for 303 ms with neither reset signal low | Screen sustained undervoltage with U202 still powered. Require the raw assertion and its propagation to ESP_EN. Retain analog FA23 timing checks. |
| The archived positive case has ESP_EN rising at 705 ms and a new GH2 mount at 710 ms | Correct the synthetic clock and SD waveform. Reject implausibly early mounts after a measured reset. Continue allowing uninterrupted recording. |

U202.5 and U202.6 share 3V3. For the fitted TPS3808EG33, [TI tables 4, 6.3, 6.5 and 6.6](https://www.ti.com/lit/ds/symlink/tps3808e-q1.pdf) give the 3.07 V nominal falling threshold, fixed accuracy, operating voltage and timing. The optional check uses 1.7 V through 3.07 × 0.985 × 0.95 V with the voltage uncertainty inside both bounds. It allows 300 µs startup plus 50 µs detection and timing uncertainty. This deliberately conservative screen covers clear sustained faults. Keep the directed ramp, overdrive, valid low-level, pulse-width and raw analog review in FA23.

The issued recorder waits 150 ms for discharge, 30 ms for contact and another 20 ms after enabling power before attempting to mount. The original 800 ms ready point leaves only 95 ms after the example reset. The patch uses just the discharge interval as a conservative lower bound for grossly early headers. The new positive example powers the socket at 990 ms and places the header at 1.110 s. Set the actual observation windows from measured boot and seated retry. These examples impose no new product deadline.

## Handoff for the local agent

1. Run `python3 rev2/reviews/ASC-R2D-BASE-3-recheck/recheck.py` from the review checkout with Python 3, Git and the station's host dependencies. The [replay](recheck.py) checks the SHA-256 of the two input ZIPs, extracts into temporary storage and reproduces the three failures with the original analyzer and expanded tests. It then applies the proposed code, runs the seven suites including 14 crank cases, checks both rail injections, rejects the old early header and exercises the corrected fixture through the CLI. All passed here.
2. Review [station.patch](station.patch) relative to the extracted service root. To try it on the source copy, run the following from the repository root on a working branch containing this review.

   ```sh
   patch=rev2/reviews/ASC-R2D-BASE-3-recheck/station.patch
   station=rev2/reviews/ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/station
   git apply --check --directory="$station" "$patch"
   git apply --directory="$station" "$patch"
   ```

3. Integrate through the package generator. Regenerate the saved positive fixture and expected JSON, retain the old early mount as a negative control, and refresh station copies, logs, ZIPs, manifests and the verification index. Check the newly extracted deliverable. The replay here pins the original inputs for reproducibility. No release archives were modified on this branch.
4. Place the pre-event CAN anchor well before the dip. The original 50 ms lead can fall inside normal 100 ms batch and 1 s sync intervals. Allow more than 2 s as a starting point and verify real storage latency. Keep identifiable frames flowing, measure any lost tail, maintain power through a confirmed post-test sync and inventory every family. An extra unselected recording can escape the three-file check. Retain the independent boot trace and card inspection.

## Release decision

All 35 physical traveler rows remain untested. Before the prototype, resolve exact H-grade U101, R1404, R125 allocation, R122/R123 pricing and the applicable fab commitments in the [supplier instructions](../ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/supplier-instructions.md). The committed 25-unit snapshot still shows five short lines and twenty unknown. No live supplier allocation is implied.

Use FA16, FA23 and FA24 on one article with the real loom and card. Capture the actual battery and ignition waveform under FA30 and replay it on the isolated fixture. Keep FA26 on the switching timebase. Require stable recovery, intact closed recordings, a verifiable interrupted prefix and sustained new records. Repeated converter starts during a steady dwell or manual recovery remain failures.
