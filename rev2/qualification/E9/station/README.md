# Profile 7 calibration station • fixture concept and software verification

**Blocked for physical use.** No commissioned instrument driver, contact fit, rail waveform or production residual is on file. The [dry run](simulated.json) includes deliberately synthetic equipment identifiers and a simulated DUT. Reject earlier E6 station recipes.

## Isolated fixture drawing

```
 Current limited DUT supply ───── F1.3      F1.1/2 ───── supply return
 Controlled ignition ──────────── F1.4      J201 ─────── isolated 3.3 V UART0
                                                        VTREF sense only
 DC DAC high Z, ≤2 mA limit ───── J701.3    J701.2 ───── DAC return
 Independent meter A ──────────── J701.3 to J701.2, sensor unplugged
 Independent meter B ──────────── TP505 to TP504, rail monitor always present
 TP510 ── U501 output side         TP509 ── private return, never tie to ground

 Passive fixture, floating normally open dry contacts, mechanical interlock
 R1401 pad 1 ●────── K1 ─── 300k or 619k ────● pad 2   lower rail
 R1403 pad 1 ●────── K2 ─── 60k4 or 121k ────● pad 2   raise rail
```

Use the [populated access study](../checks/882/contacts.csv) before fixture design. Pad centers are references only. Neither top termination has a proven contact window. Trial the outer toe only after confirming finished fillet, flat area, XY registration, supported travel, compression and acceptable force. Stop if a probe can touch the body or slide. Qualify repeated cycles on assembled units. Consider dedicated lands in a future revision if this fails. Use [page 20](../E9-visual-review.pdf#page=20) and [native target coordinates](../checks/07b/targets.csv). In pad order, R1401 is (37.525,69.800) and (40.375,69.800) mm. R1403 is rotated 180° with (44.238,71.520) and (41.162,71.520) mm. Remove the cover. Verify the F98 insulated shank with radius ≤0.20 mm at the part plane and the complete tooling envelope including support underneath. Confirm the R1403 drawing and measure fillet reach ≤0.15 mm past the worst placed body. Rework the nest if any solder, body or neighbor intrudes. A stencil edge does not predict the final fillet. Confirm datums and pad reach on the actual board. Use insulated compliant probes, an unloaded support nest, isolated relays, resistor at each probe and break-before-make switching. No voltage source contacts the divider or excitation. Default both open restores the regulator. Inhibit power on a bad contact map or welded relay. Check resistance and alignment with the board de-energized. Latch the fixture supply and DAC off on overvoltage, overcurrent, lost communication or interlock opening, independently of Python. Never use the fixture in the vehicle.

At 0.8 V FB, 4.99 kΩ + 360 Ω over 1 kΩ + 14.3 Ω gives 5.01966 V. Trim currents are under 15 µA at nominal voltage. Model endpoints are 4.95527 and 5.08852 V, giving 107.2 mV raw separation at gain 0.804785. Only 7.2 mV nominal excess. The nominal low point also lies close to the initial software limit. Some boards may reject the fit. Abort on any actual rail violation, stale sample, nonmonotonic stimulus, ADC saturation or insufficient span. Do not change firmware limits. Measure transients and contact bounce on a protected first article, allow settling to within 1 mV for three readings, then check every saved point against CAL SHOW. Verify chosen divider tolerances and relay insulation at temperature.

## Procedure

Run from E9 with Python 3.11 or later.

```sh
python3 station/test.py
python3 station/calibrate.py /tmp/E9-simulation.json --confirmed
```

The dry run uses both real firmware command formats and synthetic responses. The operator confirmation follows verification of polarity, board identity, unloaded ports, fixture wiring, output-off indication, DAC high-impedance setting and a valid independent DMM calibration. Commission a local module implementing the Simulation interface before using --adapter, --serial and --unit with the engraved serial mapped to base MAC. Its open_fixture must start de-energized. off and is_off must physically open both trim relays and inhibit outputs. metadata must independently verify the logger hash, profile, MAC, instrument identities, calibration, DAC limit, range and worst-case uncertainty. set selects a DAC voltage and one passive relay state. observe waits for fresh conversion and settling and returns measured signal, excitation, total port current and stable status. command uses J201 with bounded timeouts and returns just the complete solicited response. Reject unrelated diagnostic lines. reboot must cycle the DUT, wait for stable rails, then allow the adapter to repeat the sweep. Require a hardware watchdog for process failure.

Save the original CAL SHOW. A measured transducer fit requires separate preservation and requalification before refitting either ADC channel. SIG and EXC points are saved with the DMM values, then independently checked in each direction. The simulated bound adds worst residual, repeat spread, twice meter uncertainty, 1 mV provisional allowance and 0.5 mV reboot guard. Review the actual uncertainty budget before use. Require 1–25 mV per path and (E_sig + 0.94 × E_exc)/(4.90 − E_exc) ≤ 0.006. For a measured ratio span below 0.8, multiply that limit by span/0.8. The script accepts nominal endpoints only. A failed write or failed reboot check quarantines the board even if earlier writes persisted.

Repeat with 15 ft one-way loom and independent sensor-end meter. Log supply and return drops separately, differential excitation, signal against each return, temperature, auxiliary loads, ignition interference and protected open/short recovery. Require combined cable drop ≤95 mV, board 4.90–5.10 V, remote 4.75–5.25 V and ≤75 mA continuous total. For measured supply drop S, return rise G and board excitation V, compare (signal_board − G)/(V − S − G) with signal_board/V. Convert the difference using 150/(r150 − r0) psi per ratio unit. Keep nominal sealed-gauge Honeywell endpoints until certified pressure references justify CAL 0 and CAL 1. Never assume ambient is zero.

Record the board serial, harness, both image hashes, calibration revision and CRC, instrument serials and dates, contact map, test conditions, captures and disposition per unit. IMU work separately requires six gravity orientations, gyro zero, temperature sweeps, scale, cross-axis matrix, installed alignment, vibration and antenna offsets. Archive installed transform and bias by version and unit.

### Adaptive passive network

The fixed resistors above illustrate the nominal operating point. For board spread, use a passive switched decade behind each relay with a permanent minimum series resistance of 120 kΩ (top) or 22 kΩ (bottom). After power_on, the adapter baseline method keeps DAC isolated and both relays open and returns the independent settled TP505 measurement. configure takes the resulting map of named settings to divider branch and total shunt resistance in ohms. Validate the selected value with outputs disconnected. Treat normal as a level requested during the test. Release every contact in off. Do not attempt to calibrate outside the modeled baseline range. Worst additional shunt current is about 37 µA at 0.8 V across 22 kΩ.

[DC sensitivity](trim.csv) spans 170 baselines over 4.920–5.089 V. The solver matches lower and upper stimuli with a 1 kΩ step and a 3 MΩ upper bound. Endpoint stress assumptions are 0.792–0.808 V FB, 4987–4993 Ω upper, 998–1002 Ω lower, 0.1% shunts and 0.800 minimum gain. The result spans 4.95237–5.09278 V and leaves just 1.65 mV above minimum raw separation. It omits loop transients, loading and fixture parasitics. Meter and firmware limits always govern. Implement the hardware-specific supply, independent DMM, DAC and relay methods on the commissioned fixture and inherit [J201](uart.py) for UART. CAL RAW returns both actual conversion start counters and ADC-domain volts. The script rejects repeated timestamps, including a stuck reference conversion.

## Metered reference commissioning

Before applying DUT power require unloaded sensor ports, an independent high-impedance DMM, verified relay map, bounded adapter calls and a hardwired trip with a watchdog of at most 1 s. The trip must disable stimulus and power independently of the host on stale readings, lost communication, interlock loss, overcurrent or out-of-window excitation. Report ports_unloaded, hardware_trip and watchdog_ms. guarded() must check live interlocks, watchdog and DUT state. The 180 s host deadline supplements hardware cutoff. The adapter owns continuous DMM monitoring and watchdog servicing. Keep every command bounded.

Use power_on() with outputs isolated. Run EXC before SIG. The read-only CAL REF command takes a fresh measured voltage on each request. Enforce 4.90–5.10 V including DMM uncertainty and a nominal ADC estimate within 40 mV. The comparison allowance covers approximately 20 mV ratio deviation plus the tested ADC errors and measurement uncertainty. No bypass state persists. This UART command cannot independently verify a meter or empty ports. Never use it to authorize runtime data. Normal CAL RAW and shared excitation guards are unchanged. The final sweep uses normal CAL RAW.

Compare each saved sample acknowledgment within 1 mV of the final pre-save reading. Check displayed fit values against the acknowledgment and commanded points within 1 µV. Require both verified errors and stored points to match the final expected six-decimal values within 0.51 µV. Check base MAC, device binding, model v5, nominal endpoints, pressure point mask and six write increments in the persistent revision field. A new write increments the former reserved word within the existing CRC-protected record. Use disable_stimulus() and confirm stimulus_off() while the DUT remains powered for CAL SHOW. Reboot with stimulus isolated, verify revision and CRC again, repeat the sweep, then use off() to remove all power.

[Corner results](corners.csv) use all 16 resistor sign combinations at ±0.1%, ±1 mV offset, ±0.1% ADC gain and 250 µV quantization. The adverse nominal-ADC case additionally runs through the entire station at every baseline. These are sensitivity tests. They provide no yield or fixture safety certification.

The current command returns only `REF <reference_start_us> <adc_volts>` on a successful metered probe. A missing or discarded SIG conversion is expected at the adverse corner. Stale REFP or AVDD, a failed supply check or an out-of-range meter value returns `RAW INVALID`. CAL RAW still requires both channels. The adapter rejects legacy mixed responses. The [compiled command test](corners.py) includes the sketch's serviceAnalog and command implementations, real calibration codec and CRC, with simulated conversion data and in-memory Preferences. Supply a trusted copy of the 894fe28 sketch as its sole optional argument to repeat the [before and after comparison](../checks/commissioning.txt).

## E9.3 fixture interface

Keep both independent trips active throughout. Implement contacts() as actual closed feedback for K1 and K2. disable_stimulus() must open both before switching. set(2.5, 'open') applies only bounded SIG. The adaptive normal level may use a shunt. Measure unshunted TP505 against TP504 before fitting, again by single-use metered CAL REF, then by fresh RAW pairs with independent SIG after reboot. Use three settled readings within 1 mV. Retain raw values, timestamps and all signed residuals. Coverage applies to measured points only. Test installed loaded operation separately.

CAL BOOT takes 16 uppercase hexadecimal nonce characters. Require one BOOT reply containing the same nonce, the zero-padded 64-bit eFuse MAC and nonzero 64-bit boot ID. MAC byte order follows the chip integer, least significant octet first in CAL SHOW. Check through all six writes. Keep CAL SHOW framing unchanged. reboot() must isolate stimulus, cycle power, capture collapse and recovery and return the relative trace path. Verify the same unit, firmware, profile, binding and full readback on a new boot before resetting timestamp history. Keep the retest read-only. Quarantine partial writes and lost acknowledgments with their logs. No physical adapter or fixture has been commissioned here.

### E9.4 open-contact check

K1 and K2 must report open on the unpowered fixture before enable, before and after reboot and after shutdown. Check each meter independently for ≤1 mV peak-to-peak spread in each triplet. Post-reboot SIG includes the unshunted measurement. Add the maximum absolute residual, full residual spread, twice the instrument uncertainty and 1 mV, then round up to the next µV. Reject any result above the saved bound. Preserve the rejected record and verify both outputs and relay feedback before reuse.

### E9.6 paired checks

Save version 5 reports and all raw commands including aborted runs. Each triplet retains both acquisition times, raw values, independent simultaneous meter values and voltage uncertainty. Check forward progression with wrap and 25 ms maximum pair skew. A REF operation supplies only EXC. Its SIG entry is null. Freeze each channel limit from its own sweep before applying both fits to every settled RAW pair. Require each channel's guarded triplet residual within that saved bound and the corrected SIG/EXC within 0.006 of both meter-ratio extremes. Validate high, low, open and intermediate levels on both sides of the power cycle. Confirm feedback open and both outputs off on every exit. Capture exact CAL SHOW bytes for the nominal installed-pressure test. The ADC procedure alone cannot certify the transducer or loom.

Use the [F98 target study](../checks/07b/fixture.csv). Keep the earlier [F96 comparison](../checks/82e/trials.csv) for reference only. Maximum tip radius is 0.030 mm, combined radial registration error 0.020 mm, stroke 0.50 mm and tilt 2°. These are tooling requirements for a trial. Obtain a controlled part and probe drawing and a force, resistance, cycle-count and spread agreement before freezing the nest. Sweep registration extremes on reflowed coupons and assembled units. Log each miss and recheck adjacent nets, fixture insulation and board support. Stop if the finished contact or registration window is insufficient.

Supply the engraved serial with --serial. Preserve each complete CAL SHOW including the last LF or CRLF. Keep the station JSON and its .pre_cycle.uart and .post_cycle.uart siblings. Use fresh filenames. The adapter returns the original ASCII text and the parser normalizes only a uniform delimiter. Independently match MAC, profile, firmware, nonce and changed boot before reviewing the two maps, CRC and error bounds. A truncated copy cannot replace a raw reply. Inspection replays the original command sequence with recorded meter values, rechecks the timestamp pairs, six saves, paired residuals and retest arithmetic, then compares the entire regenerated report. Separate equipment custody, relay feedback, power trace and operator observation remain necessary.

### UTC acquisition day

Use a verified UTC reference. The [station](calibrate.py) takes timezone-aware instants directly and emits `Z` timestamps. Check each instrument on the start day, including its calibration date and excluding the due date. Verify serials, certificate scope and the earliest expiry against the lot file before power. Do not change the host time zone. A physical adapter cannot set an audit date.

Save `started_utc`, the UTC `date`, each meter `captured_utc` alongside the original ADC `timestamp_us`, and `finished_utc` after safe shutdown. Clock reversal, UTC midnight or a 180 s timeout aborts the run. Retain any `clock_fault_utc`, attempted command, readings, raw UART and both start and stop dates. Independently confirm outputs off and open relay contacts. Preserve a failed I05 with the actual stop timestamp, even on the next day. Quarantine until reviewed and use a new linked run with valid instruments. Restart the station if the installed or functional phase would fall on another UTC date.

The [v5 compiled example](../checks/019/host-station.json) and [dry run](simulated.json) are synthetic. Simulation defaults to 2026-12-14. Transcript audit applies the original explicit UTC day and checks the full interval against the current UTC instant. Review archived v4 captures under [0192b7f](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/0192b7ff40c137b9eee9db5f14eca1620d07cc29/rev2/qualification/E9) with their original evidence. Never edit a sealed record to upgrade it.

### Hand over to the installed or functional test

The final electrical sweep ends with a powered-off unit and open K1 and K2. Preserve the station report and UART bytes. Confirm power and stimulus are off before removing the DAC and attaching the sensor or approved functional setup. Retain the independent shutdown evidence. A later recording will have a different boot ID.

Follow the [E9.10 phase procedure](../bench/first-article/CAPTURES.md#station-shutdown-and-fresh-phase). Use `installed` for the A07 GR1 recording and `functional` for [routine startup, storage and screen checks](../bench/first-article/ROUTINE.md). Verify a fresh boot and the same CAL SHOW before and after each uninterrupted phase. The station after_boot stays with the post-cycle electrical check. Never copy it into a later recording.
