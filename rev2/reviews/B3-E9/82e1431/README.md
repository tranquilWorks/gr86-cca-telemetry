# GR86 telemetry • E9.5 independent review

15 December 2026 · [design/asc-r2d-e9 at 82e1431](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/82e14313a58ed985d8653a61fa596f08acf60168/rev2/qualification/E9) · [Delta from the E9.4 handoff](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/234597a577196fadcd23ea5d26feba58a077b18f...82e14313a58ed985d8653a61fa596f08acf60168)

**Retain the board for supplier review. Hold fabrication and both 25-unit lots.** I found no demonstrated electrical defect requiring another routing pass. The main remaining design risk is the assumed current profile and guaranteed restart on restored power. Most newly reproduced defects concern data integrity and the equipment used to decide if a board passes. Review firmware, desktop tools, station and inspection together. Paths below are relative to rev2/qualification/E9.

**[Start the next revision with these corrective actions and closure criteria](CLOSURE.md).** Copy the [19-item action register](ACTIONS.csv) into the next evidence package. The [captured observations](results.txt) and [replay](replay.py) describe the reviewed E9.5 baseline.

## What changed and what passed

The implementation is 31010cb and the index is 82e1431. There are 112 changed files. All 1,029 SHA-256 entries matched before and after running bash tools/test.sh on a copy. Native KiCad 10.0.8 with zone refill, all track errors and parity found zero board violations, zero unconnected pads and zero parity issues. ERC returned zero errors and the existing scoped U153.7 PG to F1.1 ground exclusion. The two PDFs have 21 schematic sheets and 20 review pages. The existing image hashes, identities and partitions passed. I did not independently rebuild the Arduino images or regenerate the KiCad 9 production plots.

| E9.4 finding | Reproduced in E9.5 |
|---|---|
| Pressure errors missed while checking excitation | Paired SIG and EXC controls reject the 3 and 40 mV injections. The 170 sweeps and 10,880 endpoint pairs pass. The 72.99 mA reading now fits a 73 mA target with an approved band. Only nominal sensor endpoints are qualified. |
| GPS stops, queue order and delayed voids | The prior queue offsets preserve 9.000000 s ±700 µs. The three dated and undated void delays work. Of 19 selected cuts, 11 join and eight preserve a separate unknown-gap review view. |
| Display | The 32 ms schedule clears all 145 fixed service intervals plus six additional cases on the supplied stimulus. The lowest one-second visible count is 20. The 21/19 wire case fails as required. |
| Startup, travelers and quotes | The 7.085 s write is rejected. Partial I03 FAIL and BLOCKED can be sealed and linked. The original allocation-ID variants are rejected. |
| Board | C206 now carries the 105 °C ceiling. Four resistor lands extend outward. Placement origins and front paste remain unchanged. The BOM has the same selected MPNs. |

## Immediate work for the next revision

### 1. Prevent physically impossible timing and withdrawn fixes

**T1 — desktop/trip.py, coverage.** With two distinct boots on one logger, the software accepted a 9.000000 s ±700 µs gap with no review flags even when boot B recorded CAN at uptime 2 s and received its first verified time at uptime 35 s. The 33 seconds observed within B alone cannot fit the interval after A. A 12 s first anchor also fails the physical consistency check. A 4 s control is feasible.

For a boot change, sum the nonnegative recorded span after A’s last anchor and the recorded span before B’s first anchor. With a documented clock-rate tolerance, compare this conservative minimum against the UTC difference plus both endpoint uncertainties. Reject impossible chronology or show an unknown interval with a review reason. If origin and reboot semantics are established, also test the full known uptime. Carry bounds through intervening unanchored sessions and reject impossible boot reappearance. Keep same-boot remount arithmetic separate. Never extrapolate UTC into unsupported rows.

**T2 — desktop/reconstruct.py, clock block handling.** One lost record between a confirmed fix and its delayed withdrawal leaves latitude 33.2° marked observed with UTC and the affected PPS anchor in use. The family correctly requires review and refuses a combined trip. An engineer consuming channels.csv can still use a withdrawn fix. Reproduced for GZ1 and GG1 with and without rollover.

Carry uniquely matched negative evidence across loss within a mount. Match date, time, epoch and receipt window where available. Mark ambiguous matches disputed. Invalidate affected values and anchors before export. Never use a positive observation across a break to certify time. Preserve unrelated epochs and isolate remounts. Correct the manifest decoder identifier, which still says E9.4.

**Trial outcome.** The disposable gps_trial.py rejects the two impossible joins, preserves the valid control, suppresses all targeted withdrawals and passes seven existing desktop test scripts. Port the logic with explicit tests for identity, ambiguity, omitted sessions, midnight and separate boots.

### 2. Make the actual display stream acceptable

**D2/A06 — endpoint.cpp, display/rate.py and bench/first-article/inspect_run.py.** At 4,970 µs service, add a changing 100 Hz GR86 RPM input to the 50 Hz pressure stimulus. The endpoint properly allows a changed channel through. This causes 98 repeated pressure acquisition times in a minute. A06 rejects the stream although the minimum counts are 26 wire changes and 21 visible changes per second.

Distinguish transport batch identity from each channel’s acquisition. Preserve source timestamps. Require unique batches. For pressure, allow a fresh identical timestamp only with unchanged raw value, validity and quality. Count the acquisition once. Reject backward, altered and stale repeats. Never suppress a fresh alarm or loss indication. Update CAPTURES.md and both sides of the inspector. The isolated rpm.py --trial accepted the host stream with 1,759 distinct wire changes and 1,393 visible changes, and rejected a conflicting 1 Pa reuse. The test format does not include every quality field yet.

**Timing sensitivity.** A 1 ms delay on alternate ideal renders at 5,040 µs service yielded a minimum of 19 changes in a second in two of 24,000 phase-second bins. This is a synthetic sensitivity, not a field failure rate. Recheck actual screen jitter, ADC age, logging, RPM, lap changes, BLE and both buses with synchronized wire and camera data on the Waveshare 28141 BOX.

### 3. Reconcile calibration and first-article evidence

**C1/A07 — station/uart.py, station/calibrate.py and bench/first-article.** The procedure asks for exact post-reboot CAL SHOW bytes including line endings. The real C++ host reply had 441 bytes ending in LF. The J201 adapter normalizes it to 440 bytes and the station hashes that normalized representation. The inspector compares the supplied file to the normalized pre-cycle bytes. An untouched raw capture cannot satisfy that contract.

* Save the raw post-reboot response including delimiters and hash that file. Define a separate canonical parse for semantic comparison to the pre-cycle record. Bind both to serial, boot nonce, calibration CRC, station version and firmware. Test LF, CRLF, truncated and reordered responses. Require the station’s raw readings, commands, residuals and retest evidence before declaring the file set complete.
* An illustrative 4 psi installed allowance let ratio 0.0799 at zero pressure advance to manual review. The compiled oil model returned flag 4 and no numeric pressure. Require firmware validity on every step independent of accuracy. Compare the actual indicated psi, accounting for clamps, against the calibrated reference. Retain unclamped residuals separately. The 4 psi case is a test input, not a recommended specification.

**Q1/Q2 — recorder.cpp, storage worker and startup inspector.** The compiled worker on the project test clock records worker, enable, ready, data and sync at 200, 830, 850, 865 and 1,858 ms. The 630 ms worker-to-enable and 20 ms enable-to-ready intervals just meet the nominal minimum. With 10 µs uncertainty per edge the inspector rejects both. Use elapsed monotonic deadlines with explicit room for twice the uncertainty and clock quantization. Feed the worker’s real test timestamps through inspection. Keep the five-second recording deadline and the physical minimum delays.

The slow input ramp also needs a precise rule. Twelve of 18 modeled one-second ramps returning to 12 V enable the main gate before the input reaches 12 V, as much as 101 ms early. The gate is distinct from SENSE. An illustrative 41 ms rail delay puts SENSE 60 ms early and the checker rejects it. Capture F1, ignition, gate and SENSE separately. Define handling for an already-stable rail when F1 becomes good without hiding dips or retries.

**S3 and power evidence.** A linked retest advanced to manual review after a full failed parent lost scope_power and its reset_and_bulk was altered. Validate every declared ancestor artifact and digest recursively, retaining the partial-failure path. Separately, 0 mA measured SD current in every phase with 5 mA error reached manual review. Require activity evidence synchronized to actual media writes and syncs, probe range and bandwidth, and verify that the cited measurement window includes the load. Avoid an arbitrary current minimum. None of these checker results automatically releases a unit.

## Decisions before cutting metal or ordering boards

### Fixture and artwork

Keep the extended copper for now. In the nominal Gerber geometry R1401 extends 0.40 mm per side and R1403 extends 0.30 mm. The paste remains the old size. The [Stackpole RNCF series drawing](https://seielect.com/Catalog/SEI-RNCF.pdf) supports the R1401 length of 1.55 ±0.10 mm. The [RESI PTFR series drawing, page 2](https://www.resistor.today/upload/soft/datasheet/PTFR.pdf#page=2) gives **1.60 ±0.20 mm** for R1403 and width 0.80 ±0.20 mm. Confirm the drawing and revision with the supplier. The current fixture code assumes ±0.10 mm for both.

| Longitudinal clearance at the current centers | R1401 | R1403 |
|---|---:|---:|
| Inward shank clearance after placement, registration and tilt | 75.6 µm | 50.6 µm |
| Inward tip clearance with a 0.15 mm fillet | 75.6 µm | 50.6 µm |
| Outward tip clearance with 50 µm mask loss | 25.6 µm | 50.6 µm |
| Maximum fillet reach before the swept tip touches solder | 225.6 µm | 200.6 µm |

Update tools/fit46.py and tools/toes.py. The revised R1403 value misses the project’s greater-than-75 µm shank screen. Trial a 25 µm outward head shift on each side of R1403 to X 44.100 and 41.300 mm at Y 71.520 mm. It gives about 75.6 µm inward and 25.6 µm outward margin, with only 0.6 µm to spare against the shank criterion. Compare a smaller shank or tighter registration before fixing the nest. The current swept tip regions intersect the original paste aperture by 124.4 and 249.4 µm respectively. Paste extent does not establish the final fillet edge. Check reflowed parts, alignment, neighboring features, support and repeated contact resistance before relying on the fixture.

[JLCPCB’s capability table](https://jlcpcb.com/capabilities/Capabilities?type=1) distinguishes 0.15/0.15 mm multilayer from 0.16/0.16 mm two-layer for 2 oz copper. It lists 0.20 mm minimum pad spacing for a 2 oz mask bridge. The 708 narrow segments alone do not justify blanket widening. Obtain written stack and etch acceptance, a specific disposition for the **0.149800 mm C532.2 trace-to-land gap**, IMU mask, annuli and a compensated solution for both USB profiles with coupon evidence. The difference to 0.150 mm is 0.2 µm in CAD, not a prediction of finished clearance. The controlled KiCad 9 set reports 278 nets and 860 barrels with no shorts or opens. Preserve the hold on alternate exports and the separate wider trial.

### Rail budget and post-crank restart

The 0 dBm BLE request and controller readback do not enforce a 240 mA current cap. [Espressif table 6-5](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=28) lists 187 mA for 0 dBm TX at 3.3 V and 25 °C. The complete logger still requires measurement. Keep J401 empty, the exact media and RF profile controlled, and verify link performance in the installed position.

| Case at 180 mA SD and 80% conversion efficiency | Modeled U121 at 240 mA ESP+BLE | Spare after 10 mA allowance against 930 mA | ESP+BLE break-even under these assumptions |
|---|---:|---:|---:|
| Settled write | 811.10 mA | 108.90 mA | 354.56 mA |
| Renewed ramp at 816 µF | 855.85 mA | 64.15 mA | 307.49 mA |
| Sensitivity at 1,432.08 µF | 890.35 mA | 29.65 mA | 271.19 mA |

These are sensitivities. Retain the 240 mA qualification target, ≥80% efficiencies, 0.90 A display allocation, closed-case thermal checks, 3.28 V measured upstream DC floor and prohibition on renewed charging during writes. Measure U121 directly, with simultaneous radio, card, acquisition and bus peaks, reconnect, thermal soak and droop. Failure of a provisional budget calls for measurement-led reallocation or a change to concurrency or supply design.

A crank reset remains acceptable. Verify automatic return without a manual power cycle and without stale telemetry. The 12 V restart screen depends on ≤0.75 V pre-release D101 drop. The fixed 1.15 V case still misses 18 of 108 at 12 V. At 12.5 V that modeled stress clears. The [Vishay S5J](https://www.vishay.com/docs/88931/s5a.pdf) test point at 5 A does not bound cold low-current startup by itself.

**Additional sensitivity.** In tools/front.py the aligned high corner also raises the feedback resistance. With the gate discharged a lower feedback resistance increases the threshold. Accounting for the independent adverse sign and trial differential temperature drift reduces 12 V reserve from 74.45 mV to 73.56 mV at 25 °C, 49.49 mV at −20 °C and 41.45 mV at 85 °C. The last is a stress outside the proposed 60 °C ambient limit. This is still a positive static screen. Confirm actual resistor grades and measured path drop. Use independent signs in the successor and include real startup current, leakage and wiring.

Inputs to power.py use the [LTC4367 comparator limits](https://www.analog.com/media/en/technical-documentation/data-sheets/4367fb.pdf#page=4), ±25 ppm/K for [R102](https://www.digikey.com/en/products/detail/vishay/MCA1206MD3304BP500/12768326) and [R103](https://www.lcsc.com/product-detail/chip-resistor-surface-mount_yageo-rt0603brd07169kl_C861153.html), and a ±100 ppm/K sensitivity for [R115/R116](https://seielect.com/Catalog/sei-HVCB.pdf). No probability is attached to these corners.

### Repeatable 25-unit production

The pack reconciles 356 SMT placements, ten manual factory placements and U401 PA1616D as the only owner placement. It is conditional on assembler agreement. Seventeen factory lines spanning 20 placements lack confirmed catalog codes. The 507 schedule entries remain unsigned. Historical partial costs are $109.15 per start for 25 and $97.30 for pooled 50 against $96 allowed, before 41 material lines and services. These figures are not current quotes or proof of component obsolescence.

* Prioritize C907, U101/U1103 and R1205 for 25. Include F101, R513/R523 and U152/U153 on the pooled 50 inquiry. Obtain exact MPN, life-cycle status, reserved quantities, attrition, validity, assembly route and fully burdened pricing. Keep sources without recent pricing visible.
* In bench/procurement/lots.py enforce independence of the pool at supplier/reservation and document level before grouping by MPN. A pool can currently reuse a lot A reservation and signed document for a different MPN. Keep explicitly reconciled A/B splits.
* approved_route can currently say owner for all 366 factory placements. Signed return review is manual, but require an explicit exception for a changed population. Retain U401-only owner work as the default. Define the routine serialized test record separately from the full qualification matrix before estimating test labor for a 25-unit lot.

## Reproduction and scope

Use a trusted checkout of 82e14313a58ed985d8653a61fa596f08acf60168 with rev2/qualification and rev2/ASC-R2C/production. On Linux with Python 3.12, C++17 and the project host-test dependencies, from the unpacked review directory run

```sh
python3 replay.py /absolute/path/to/gr86-cca-telemetry
```

The runner verifies the pinned manifest, then executes the added probes and two trial changes in disposable directories. See results.txt for the run, drc.txt and erc.txt for the independent KiCad checks. Run bash tools/test.sh separately from a disposable copy of rev2/qualification/E9 to rerun the project suite. The probes intentionally reproduce adverse outcomes. A successful run is not hardware qualification. No supplier submission, stock reservation, repository modification, physical test or release was performed.
