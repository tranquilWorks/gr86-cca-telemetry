# GR86 telemetry | B3-E9.4 independent review

15 December 2026 · [5bf72ed on design/asc-r2d-e9](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/5bf72eda438553f1762a90cd3c196a8eb4dda58b/rev2/qualification/E9) · [Changes from the previous handoff](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/8820b5a1eb2e2a24479171555ce33d745033192d...5bf72eda438553f1762a90cd3c196a8eb4dda58b)

**Keep orders on hold. Continue from 5bf72ed.** Retain the PCB while investigating fixture access, written fabrication acceptance and power margin in parallel. The new failures below can first be addressed in the software, station or procedures. No design files, orders or supplier communications were issued in this review.

The local agent should preserve all previous negative tests, add the counterexamples in this packet to the native tests, and make each fail on the pinned baseline before correcting it. Keep separate columns for host result, supplier response, first-article measurement and independent disposition. Paths below start at rev2/qualification/E9. All injected observations are synthetic.

## What passed

The implementation is 290ff76 and the evidence index is 5bf72ed. The change set has 70 files. The CAD, assembly set, controlled films, test netlist and review PDFs are unchanged. On a disposable copy, all 1,012 manifest hashes checked before and after the full tools/test.sh run. Image digests, slots and embedded identity checks passed. No independent Arduino rebuild or flash was performed. KiCad 10.0.8 with zone refill and parity found no board violations or unconnected pads under project rules. ERC had zero errors and one previously scoped exclusion for U153.7 PG tied to the ground represented by F1.1. The controlled KiCad 9 films were not regenerated.

| E9.3 concern | E9.4 result reproduced | Remaining boundary |
|---|---|---|
| GPS stop and rollover | 11 stop phases across two boots. The 101-fix case retains 273/303 timed values. Unproven phase gives an unknown gap. Immediate same-epoch withdrawals work. | Queue order, late voids and real interruption traces |
| Lap and pressure | 720/720 steady lap and delta snapshots. A sample aged to 252.62 ms was suppressed. | Per-second display throughput and real screen latency |
| Calibration | 170 modeled sweeps and 10,880 endpoint pairs. The earlier open-SIG drift now fails at 3.433 mV against 2.730 mV. | Cross-channel residual, fitted calibration, actual reboot and fixture |
| Acceptance | Previous early enable/write, contact and retest controls pass their regressions. | Late startup, first failed unit, real instrument readings and quote identities |

## 1. Make the station detect a bad pressure channel

**C1/C2 · station/calibrate.py, read and sweep · paired.inc.** During high excitation the device returns SIG and EXC together. The station keeps only the selected raw channel. In all six high-EXC pairs, injecting +40 mV into the SIG path produced a calibrated ratio discrepancy of 0.007847 against a 0.006 limit. The routine finished with the same 0.001108 report as the control. A +3 mV injection escaped too, even though the SIG residual was 2.969 mV against 2.730 mV saved. This is an electrical station escape. The separate installed test could still catch it.

* Preserve the complete timestamped raw pair and simultaneous independent meter readings including uncertainty. Evaluate both fits after calibration and after reboot wherever both stimuli are known and settled. Check both per-channel residuals and the ratio against their respective limits. Include high, low, open and intermediate conditions. Keep the dedicated REF operation separate when only a reference reading exists.
* Require clean controls to pass and signed signal-only, excitation-only, paired, stale and post-reboot faults to fail at the relevant bound. Confirm the station returns to outputs off on failure. Retain raw observations rather than just the selected scalar.

**A07 · bench/first-article/inspect_run.py, loom loop · qa94.py.** The plan compares measured tuples to the exact set of nominal values. A reading of 72.99 mA at the 73 mA target with 1 mA declared uncertainty fails grid coverage. Give each planned temperature, load and pressure a stable step ID and a preapproved acceptance band. Match every required combination, enforce uncertainty-aware bounds, and use actual measurements in error calculations. Reject missing and ambiguous steps. Do not round the instrument output to the target.

The installed check uses fixed 0.10 and 0.90 endpoints. The logger admits other calibrated endpoints. At ratio 0.8984 the nominal conversion gives 149.700 psi while 0.11 and 0.91 give 147.825 psi. Bind the exact as-run calibration digest and compare the indicated pressure to the independent reference. If nominal-only testing is intentional, enforce the nominal configuration and label the result accordingly. Keep electronics error and end-to-end error separate on the 15 ft loom.

## 2. Protect the time axis when recording resumes

**T1 · desktop/reconstruct.py, first_verified and last_verified · order.py.** A CAN record emitted before a queued earlier PPS in boot two moved the reported 9.000000 s gap to 9.001200 or 9.004500 s. The declared combined bound was ±700 µs and neither session requested review. This is plausible with asynchronous capture and service order. The check uses the extrema of the same decoded UTC timeline, independent of file order.

* Compute chronological extrema of eligible observations in each continuous clock block. Preserve each endpoint's own uncertainty, boot timestamp and block identity. Keep capture order for audit. Do not globally sort away clock jumps. Reject reversals outside the permitted queue window, uncertain block relationships and unsupported phase.
* Exercise earlier and later queued events at both ends of both boots, equal timestamps, rollover, actual reversal and lost PPS. Require an invariant supported gap or an explicit unknown.

**T2 · firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino, RMC handling · retract.py.** A GPRMC valid at 11.00 followed by a GNRMC void for that instant 10 ms later is handled. At 110 or 210 ms an intervening fix has replaced the pending key. The live channel goes invalid while the earlier offline latitude remains 33.75°, marked observed without a review flag. Track a short history keyed by mount, date and epoch, or mark an unresolvable conflict for review. Apply the correction to the referenced epoch and document the live policy for a newer fix. Test receiver logs, delayed talkers, midnight, missing date and remount. No claim that a PA1616D routinely emits this sequence.

**Power cuts · cut.py.** Eight of 19 synthetic 512-byte truncation positions starting at byte 5,120 prevented a combined trip. These are selected file boundaries, not failure probabilities. Keep the conservative refusal to certify disputed data. Offer a review view that shows both intact intervals separated by a damaged or unknown gap. Never interpolate through the loss or silently carry a stale value. Test real media power cuts during mount, write, sync and rollover.

## 3. Align display firmware with its acceptance procedure

**D2/A06 · display/rate.py, protocol/endpoint.cpp and bench/first-article/inspect_run.py · display_replay.py and wire.inc.** The changing 50 Hz stimulus and ideal 40 ms renderer were replayed over 400 render phases and 60 seconds per phase. The sweep uses 145 fixed service intervals from 3,600 through 5,040 µs in 10 µs steps. This is an expanded host model, not a measurement of the Waveshare 28141 BOX.

* At 35 ms subscription, 31/145 service intervals had at least one visible second below 20 changes. At 4,970 µs, the average was 22.70–23.20 Hz while the minimum was 17 changes in a second. Repeated acquisition timestamps occurred in 142/145 cases. The existing 5,050 µs example repeats 78 times in 1,707 batches.
* A separate input with 21 then 19 wire changes, but 20 visible each second, still advanced to manual review. The capture contract calls for both streams to meet the minimum in every full second. Check distinct wire and visible changes over identical half-open windows with pre-roll, source-time uncertainty, unique IDs, glyph, latency, gap and whole-window rate. Feed real scheduler output through this checker.
* The temporary trial requests 32 ms and defers a still-valid repeat for a bounded time, with a 25 ms age escape, clearing state on attachment and subscription. It eliminated repeats and sub-20 bins in this sweep. Use it as a candidate only. Test invalidation, stale and stalled sources, retransmission, single and multiple subscriptions, reconnect, wrap, CPU and bus load. Never let suppression hide loss or delay an alarm. Verify synchronized camera, source and wire captures on the actual screen with BLE, CAN and SD active.

## 4. Prevent misleading acceptance records

**Q1/Q2 · bench/first-article/inspect_run.py · qa94.py.** A synthetic cycle with reset release at 0.395 s, SD enable at 7.045 s and first write at 7.085 s advanced with a 4.0 s recording summary. Even from reset, enable occurs after the five-second target. There is no automatic release. Define the actual healthy-recording event and its time origin. Instrument the worker, card-ready, recording-ready and first-write events on the same clock. Derive the reported maximum across cold and restored cycles, including uncertainty. Require plausible ordering, reject any conflicting summary and test both sides of each deadline. Keep the existing minimum delays and charge rejection.

**S3 · bench/first-article/traveler.py · qa94.py.** An unpowered I03 continuity failure cannot seal without later station data. A linked retest then cannot find the parent run. Support a sealed partial FAIL or BLOCKED record containing serial, lot, exact assembly, operator, instruments, reason, last completed step, hash of available evidence and explicit unperformed steps. Require a parent digest for each retest. A failed partial record must never be promoted to a pass. For a repeatable 25-unit build, distinguish qualification evidence tied to a revision and lot from routine per-serial checks. The present full capture requirements make routine testing expensive. Define invalidation rules before relying on shared qualification results.

**S1 · bench/procurement/lots.py · schedule.inc.** Reusing the same allocation under SIM / A was rejected. Adding trailing whitespace to A or changing SIM to sim bypassed the guard. Use controlled supplier identifiers and normalize or reject ambiguous input before comparing across the two lots and pooled alternative. Preserve signed originals. Only allow an explicit documented split whose quantities reconcile to a single confirmed allocation. Test whitespace, supplier aliases, policy for case-sensitive IDs, duplicate source digests, oversubscription and legitimate splits.

## 5. Decide whether the PCB needs to change

### Start and recovery

A crank reset is allowed. Require autonomous restart and an honest gap at the minimum supported restored voltage. In checks/882/recovery.csv, 18/108 modeled 12 V returns miss restart under the fixed 1.15 V diode stress. At 14 V, all 108 return. These are deterministic sensitivities. Capture connector input, post-protection voltage, rail and supervisor behavior through slow, fast and repeated returns. Verify boot, re-mount, first healthy recording, display reconnection, PPS reacquisition and correct gap output. If a supported return cannot restart, revisit thresholds and path drop.

At 3.46 V, 8 V local input, 80% conversion efficiency, 360 mA ESP plus BLE, 180 mA SD, 5 mA settled bulk and J401 empty, U121 models at 925.17 mA. The project ceiling is 930 mA, leaving 4.83 mA including measurement error. The [LM5164-Q1](https://www.ti.com/product/LM5164-Q1) is rated at 1 A. Preserve the qualified media, radio, load and thermal assumptions explicitly.

| C206 scenario | Modeled U121 current during write |
|---|---:|
| Settled bulk branch | 925.17 mA |
| Full renewed ramp at 544 µF | 954.68 mA |
| Full renewed ramp at 680 µF | 962.30 mA |
| Full renewed ramp at 816 µF | 969.91 mA |
| Inherited stress at 1,432.08 µF | 1,004.42 mA |

The [Panasonic 6TPE680MI](https://industrial.panasonic.com/ww/products/pt/poscap/models/6TPE680MI) specifies 680 µF ±20% and a 105 °C category ceiling. Correct the legacy 125 °C CAD annotation before release. The last row extrapolates beyond the part tolerance. The full renewed ramp is a conditional overlap model. Its occurrence while writing remains unproven. The startup delay covers the 180 ramp cases in the model. Verify actual 68 nF timing, leakage, branch current and downstream transients during repeated droops, mount, retries, simultaneous writes and radio activity in the closed case. If overlap or excess persists, first constrain the actual load or inhibit unsafe concurrency with measured evidence. If these limits cannot be guaranteed, review power hardware and thermal margin before fabrication.

### Calibration contacts

At 0.70 mm compression, 2° tilt and a 0.15 mm fillet, the fine probe has 5.6 µm longitudinal reserve per side at R1401 in the proposed tolerance model. A standard probe misses by 124.4 µm there and 49.4 µm at R1403. Qualify an actual fixture and reflowed fillets, including registration, force, support and repeated contact resistance. R1403 dimensions are still provisional.

A simple larger R1401 footprint gave 0.145 mm clearance to SENSOR_REG against the 0.150 mm rule. A different scratch trial preserved the inner edges and widths transverse to the resistor and extended each outer edge by 0.40 mm at R1401 and 0.30 mm at R1403. The standard probe then had approximately 76 and 101 µm longitudinal reserve respectively. KiCad found only two expected footprint-library mismatches and no new clearance error. This is a space check. The temporary enlargement also changes paste and mask. Do not ship those edited pads.

If access remains marginal, prefer dedicated paste-free exposed contact lands or controlled toe extensions for SENSOR_REG, EXC_DIV_TOP, EXC_FB and EXC_DIV_BOT. Check same-net alternatives first. Verify probe-body and enclosure keepouts, mask registration, stencil, solder balance, post-reflow access and courtyard. Implement in the native library and generator. Rerun parity, DRC, assembly split, placement, films and independent netlist comparison before considering a changed board.

### Supplier and economics

* Request written acceptance of the exact six-layer stack, tolerances, finished copper, 708 narrow segments, 0.149800 mm gap at C532.2, IMU mask and both USB impedance geometries. Get the field solution, compensated dimensions and coupon plan before routing changes. Require measured coupon results on hardware. The wide-route experiment is a separate option if the supplier declines the baseline.
* Verify 356 SMT and 10 manual factory placements, with only U401 PA1616D left for the owner. The 17 factory lines lacking confirmed catalog codes cover 20 positions. An uncoded part may still be procurable. Obtain dated allocations for exact suffixes, attrition, package, assembly route and life cycle for both 25-start lots. Keep pooled 50 separate.
* The historical partial material subtotal is $109.15 per start for 25 or $97.30 for pooled 50. Both exceed the $96 plan before 41 remaining lines and services. Reprice the full product with board, manual operations, programming, calibration, test, yield and shipping. No live stock check, quote, allocation or purchase was made in this review.

## Reproduction

Use a trusted, unmodified Linux checkout of 5bf72eda438553f1762a90cd3c196a8eb4dda58b, including rev2/qualification and rev2/ASC-R2C/production. The probes execute checkout code in temporary directories. Use Python 3.12 with assertions enabled, a C++17 compiler available as c++, and the repository host test prerequisites. KiCad CLI 10.0.8 is optional for the geometry experiment. From this unpacked directory run

```sh
repo=/absolute/path/to/gr86-cca-telemetry
python3 replay.py "$repo"
python3 margins.py "$repo"
python3 geometry.py "$repo"
```

See results.txt, margins.txt and geometry.txt for the captured runs. The replay is pinned to the E9.4 manifest. Success means the observations were exercised, including expected negative cases. The station, wire, traveler and allocation probes use temporary copies of the repository test fixtures. The trial display and board edits are disposable. Port the probes into the next revision as regression tests with corrected expected outcomes. Never substitute synthetic output for measured release records.
