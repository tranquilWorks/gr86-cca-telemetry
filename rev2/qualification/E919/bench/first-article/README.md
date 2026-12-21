# First-article evidence • #64

**HOLD** • [E9.19 offline traveler](../../operator/TRAVELER.md). The [native inspection identity](../../inspection/binding-HOLD.json) has no release authority. All physical approvals are blocked. Order files, a production stencil, fixture qualification and supplier acceptance remain pending.

Follow the [blank and postflash evidence contract](../../operator/SEQUENCE.md). I04 is electrical only. Require both preflight and claim records, untouched dumps and logger shutdown between the two targets. Program and read back before first boot at I05. Receipt after station shutdown. Use a fresh powered cycle for A01 or the routine functional run. Keep A06, installed phase and A07 in that order.

**E9.19 · Physical evidence pending.** Keep the F101 and F1101 hot RMS limits at 0.600 A and 0.750 A or lower per the actual curves. Keep peak limits separate. Use the inspection tools through [bench.py](../../tools/bench.py) from this directory. Supply an external records path. Examples use illustrative directory names. Preserve the original measurement files outside this repository. An accepted data format cannot approve a unit or waive any [hardware limit](../../../E912/REVISION.md).

[ITP](ITP.md) · [ATP](ATP.md) · [Blank traveler](record.csv)

**Physical tests pending.** No physical E9 unit, assigned instruments, vehicle or independent analyzer traces were available. The older ASC-R2B first-article material does not identify E9. This check verifies data completeness and numeric limits only. A successful run always requires human review.

Use the [test matrix](../../inspection/README.md) and [station procedure](../../../E9/station/README.md). Begin on isolated supplies with known loads. Verify startup, both display fault channels, SD recovery, passive CAN1, calibration and branch currents before connecting a vehicle. Use only approved E9.19 hardware with factory C407. No separate retention fixture is required.

Use the [E9.19 traveler and evidence procedure](CAPTURES.md) for new runs. Review I01–I05, then the acceptance tests, then I06 and I07. Keep the station's two boot IDs separate from the new installed or routine boot after shutdown. The [capture helper](../../../E9/bench/first-article/phase.py) reads ASCII replies and never controls hardware. Retain all originals with [step receipts](CAPTURES.md#acquisition-records). Each failed measurement requires fresh traceable evidence on retest.

## Thermal and signal integrity priorities

The two examples below are the earlier E9 controls. Keep the [E9.12 controls](../../../E912/REVISION.md). Apply all stricter requirements in the [E9.19 ATP](ATP.md) to the actual candidate. Measure U154 and the actual CT, PG and RUN sequence, 5 V at U403 and both buck returns. Preserve scope records, the current-probe zero, test conditions and uncertainty for each acceptance row.

[Baseline thermal example](../../../E9/checks/heat.csv) at 8 V local, 85 °C ambient, 43.4 °C/W, 0.2 W other loss, 0.65 A ripple and 1.2/0.6 Ω switches gives 140.85 °C at 0.99 A. At this point the modeled limit for 125 °C is 0.804 A. At 70 °C/W it falls to 0.565 A. These are screening limits. Start at low current, measure ambient, case, board and electrical losses, derive a defensible junction upper bound with uncertainty and stop before exceeding 125 °C. Verify the actual package and enclosure thermal paths. Include display heat, GNSS recharge and all active consumers. Exclude unsupported steady loads from the qualified range.

[576 ngspice trials](../../../E9/bench/first-article/damping.csv) reproduce all 144 issued SCK trials and vary added source resistance. Using the same lossless coupled-line assumptions, 15–60 Ω drivers, 1/3/6 ns transitions and 5/15/50 pF loads gives these worst values.

| Added series resistance | Peak | Victim peak | 5% settling |
|---|---:|---:|---:|
| 0 Ω | 4.860 V | 33.70 mV | 13.92 ns |
| 22 Ω | 3.612 V | 17.84 mV | 18.05 ns |
| 33 Ω | 3.3001 V | 15.47 mV | 20.11 ns |
| 47 Ω | 3.3001 V | 13.72 mV | 22.72 ns |

For a separate controlled engineering sample only, trial **33 Ω at the source** first if measurements confirm overshoot. Require a separately reviewed land and route. A future controlled ECO would place SCK and MOSI damping beside U201 and MISO damping beside the MCP2518FD. The 4 MHz half-period is 125 ns, but the 20.11 ns result excludes receiver setup, skew, simultaneous switching, clamp currents and real driver models. Measure all three at their receivers during concurrent traffic. Preserve the unmodified control. Reproduce with NGSPICE pointing to ngspice 39.3 and CAM to the Python/NumPy environment, then run "$CAM" damp.py. Run that historical control in E9/bench/first-article. The table is a prior sensitivity study. Remeasure the new board and hold for an ECO on failure.

## Import and controls

Start and seal the run with [traveler.py](../../tools/bench.py) using the [capture contract](CAPTURES.md). Keep every raw file under that directory and assign its relative path and SHA-256. Preserve instrument IDs, calibration dates, test operator, load/environment, pressure CRC, harness revision, decoder and image identity. Record separate original files for power, timing, CAN, USB, phone, screen, harness, pressure, IMU, GNSS, assembly and sign-off. Use conservative measured bounds inclusive of uncertainty in measured_bounds. Record zero only for genuinely observed zero counts. Record the combined off-state drain as a positive measured upper bound. The 75 µA budget belonged to a retired test board. Use actual outage minima to qualify E9.19. Never fill a missing reading with a nominal value.

The first and retained files use CSV columns start_s,end_s,vin_min_V,vin_max_V,backup_min_V,backup_max_V,u405_in_min_V,u405_in_max_V,u405_en_min_V,u405_en_max_V,u405_out_min_V,u405_out_max_V,c407_min_V,c407_max_V,r413_min_uA,r413_max_uA,r413_error_uA,r412_drop_min_mV,r412_drop_max_mV,r412_error_mV. Also attach the original high-bandwidth captures in scope_power. Use extrema over contiguous acquisition windows, never subsample the waveform. Align zero to loss of the input and split that transition. Start at −2.01 or −300.01 s and end at 10 or 1800.025 s respectively. Use the first 10 ms for the discharged state and resolve initial rise and loss in ≤10 ms each. Intervals must be ≤10 ms for first crank and the second on either side of loss, otherwise ≤1 s. Account for worst instrument error in uncertainty_V. Use TP404 as vin and R412 pad 2 as backup. The first outage is characterization only. The 30-minute trial must stay within 2.05–4.25 V including uncertainty. Check turnoff slew, recovery, initial C407 discharge, instrument loading and repeated cycles manually. Keep original recovery and leakage traces. Other captures, including SPI margins, calibration, actual CAN mode, probe placement and reviewer identity, require substantive external review.

Run python3 ../../tools/bench.py inspect_run PATH_TO_UNIT. Missing files, invalid data or missed limits return a nonzero status. A complete numeric check returns MANUAL REVIEW REQUIRED. Run python3 ../../tools/bench.py integrated to replay synthetic fault cases. Synthetic test data never enters the measured record. A matching hash binds a file to the manifest but cannot vouch for the measurement.

## Boxed display and load captures

Use the [two-run procedure](../../../E9/bench/first-article/trace/README.md). The issued BOX can support external checks alone. Retain a separate GR86RX10 trace on the same identified BOX and configuration for receiver timing. Missing evidence keeps the requirement pending. Collect both phases of each [interruption mode](../../../E9/bench/first-article/trace/OUTAGES.md) on the issued application. Reconcile [SD backoff](../../../E9/bench/first-article/SD-CAPTURE.md#backoff-and-contact-timing) on the same original power timeline and keep any contact HOLD for independent disposition.

Use the purchased SKU 28141 with the installed harness. Attach complete RS-485 analyzer frames, receiver service measurements, decoded batches, grant intervals, camera presentation trace and synchronized branch-current captures separately. Use changing test data. Report the minimum sustained rate of new data batches and distinct visible values separately over the same interval, with dropped frames and presentation latency from acquisition to visible change. Require 20 Hz for both. Manually review the latency distribution, brightness and readability. The checker uses the existing 250 ms pressure freshness limit for observed age and worst gap. Count distinct rendered values every full second.

The numeric screen applies the [limited prototype envelope](../../../E912/REVISION.md). Measure the combined external U121 load plus local shunt current, excluding switching ripple from this load metric. Measure switch peaks separately against the applicable cycle limits. Capture the F101 and display branches independently at boot, with empty C407 and under simultaneous recording, traffic and screen startup. Record budget exceedances as failures for review. Do not assume zero load from missing instrumentation.

## Cold start and crank evidence

Use the [A01 raw capture sequence](../../../E9/bench/first-article/SD-CAPTURE.md) for every cycle. Preserve the original F1 crossing through failed attempts. The recording endpoint requires the worker's first successful telemetry sync.

The first test configuration uses the U401 onboard antenna. J401 is factory populated. Leave the external antenna unplugged. In addition to branch_currents, attach antenna_current (observed J401 configuration and U401 supply trace), reset_and_rail (time-aligned rail, reset and U202 captures), and restart_timeline (boot IDs, files, display video and decoded link). No automatic release follows a numeric pass.

* Use a common trigger at F1. Capture both protection paths, F101, U121 load, both R153 nodes, U202 sense and return, SUP_RESET_RAW, ESP_EN, SD_POWER_EN and J705. Include the first cold start and repeated fast and slow returns with the card present. Record extrema inclusive of instrument error. F1_combined_peak_A is the measured simultaneous branch sum. Check the upstream harness independently.
* Measure U202.5 against U202.2 with VDD and MR valid. Require strictly positive falling and rising margins after ripple, return and instrument error. Measure from the rising trip. Capture both sides of the 100 mΩ R153, use its calibrated four-wire value and account for temperature, fixture offsets, solder and measurement uncertainty. Capture the actual U202.5-to-U202.2 minimum, the signed return and source ripple. Use continuous interval extrema including transients and a positive worst-case voltage error in mV. At SENSE qualification require 3V3_SOURCE DC ≥3.28 V, peak ≤3.46 V, downward ripple ≤30 mV, U202 minimum strictly above 3.11605 V and absolute return ≤5 mV, all after error. Maintain a continuous ≥20 ms dwell before reset release and every SD access. Complete it before 180 ms and before the measured release with both edge errors. No subsequent loss through retries, sync or BLE. Retain raw traces. Record every edge and level change. Bin width is at most 1 ms, with full-bandwidth extrema and a measured uncertainty covering resolution, calibration, noise, timing and offsets. See [capture fields](CAPTURES.md).
* Trigger crank while logging. Track actual logger restart, first valid samples, autonomous display rejoin and first fresh frame. Verify no operator intervention, no stale lap or storage state, and a visible missing interval or explicit unknown duration in the exported timeline. Preserve prior files. Report display recovery seconds including any link delay. A protective downstream fault must stay latched. Recovery is required for a normal power interruption only.

See the [lot and serial matrix](ROUTINE.md) for required scope, independent qualification, invalidation and labor accounting.
