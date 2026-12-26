"""Cycle evidence for initial, retry and routine socket measurements."""

SD_TIMING = """For every A01 cycle and routine startup retain the calibrated J801
scope traces with the original packet receipt. Add an ordered array
`bus.socket` to the startup packet. Supply exactly one object for every
attempt with an access, including failed initialization. Keep each measured off window after worker entry and end the socket coverage
before the closing UART challenge completes, reserving both errors. Record the attempt
number in `attempt`. Use absolute integer microseconds on the cycle clock
for `off_us` (start of confirmed discharge), `t10_us`, `v05_us`
(first 0.5 V crossing), `t90_us`, `stable_us` (last entry into valid
supply), `through_us` (end of continuous valid coverage), and `cmd_us`
(first sampled CMD0 bit). Also enter `idle_end_us` (last sampled bit of
the driver's CMD0 following CMD52), `if_cond_us` (first sampled CMD8 bit)
and `id_last_us` (last sampled transfer bit at the identification rate).
On a failed initialization only, put zero for a driver marker never
reached. Use the actual last sampled bit even on a truncated frame.
On success require all markers in order with opposing timing errors.
Retain the command decode, response lengths, elapsed clock intervals and
the RTOS timing evidence. Decode the first command at the socket and enter
its integer `cmd_index` and `cmd_arg`. Both must be zero. Include integer `off_max_mv` through enable,
`min_mv` and `max_mv` from stable through coverage, and positive
`error_mv` covering all voltage errors. Include `rising_ns`, the first
75 successive rising edges in absolute integer nanoseconds at the socket,
and positive `edge_error_ns` bounding each relative edge error. Set `monotone` and `cmd_high` to JSON true only after checking
the entire rise and the complete CMD-high preamble. Include
threshold uncertainty in the common clock error. Count full periods before
the first command with CMD held high. Preserve raw data to establish that
no earlier traffic or voltage interruption was omitted. Record the
first edge even if it occurs during initial slot setup. The expected
divider output is 320 kHz at both setup and CMD0. Check every pulse
including partial and setup-only pulses at the socket.

Require at least 1 ms below 0.5 V before enable, off through enable at
or below 0.30 V, a 0.5 V to stable ramp of 0.1–35 ms, at least 20 ms
of uninterrupted 2.7–3.6 V before activity and at least 110 ms from
enable to access. Require 74 complete clocks from 100 to 400 kHz at
J801. Within that range independently require each period and the
74-period mean to represent 318.4–321.6 kHz at both error extremes.
At exactly 3,125 ns intervals, 7 ns per edge passes and 8 ns fails.
For every attempt include park_ns, the measured continuous LOW interval
at GPIO39/R807.1 just before GPIO42 asserts, within the confirmed off
window. Bound both ends with edge_error_ns. Record parked_mv and
socket_idle_mv as the highest observed levels on that stub and J801.5
during precharge and through controller takeover before first valid
startup activity. Keep both at or below 300 mV including error_mv.
Check stray_clk=0 for stray clocks, positive recrossings and ambiguous
edge counts from reset, including selector handoff and abandoned attempts.
Use the actual GPIO39 handoff. A GPIO readback alone cannot show the
socket waveform. Include the whole preceding off interval and both
boot and remount attempts in the original captures.

Add the object link to each access with the exact 25 link_* fields
specified in [the timing instructions](../../operator/INTERLOCK.md#active-link).
Measure at 320 kHz from the first CMD0 through the last identification
transfer. Count data bits including frame boundaries and checksums,
excluding preamble, idle clocks and busy levels. Require complete
command frames on successful mounts. See the
[identification timing test](../../operator/INTERLOCK.md#identification-timing)
for the transaction minimum and the independent driver idle interval.
Use
integer picoseconds for periods and edge margins. Require agreement
with all 74 startup periods. Include link_setup_ps, link_hold_ps,
link_tod_min_ps, link_tod_max_ps and both host margins after actual
sampling aperture. Reserve sampling, threshold, quantization, skew
and timebase errors. Require a measured response on every mounted
attempt. Only a failed initialization with no response may record zero
response edges and zero response fields. Keep the scope files, calibration
and decoded timing trace in the original acquisition. Confirm CLK ramp,
20 MHz transfers and 10 MHz recovery independently during qualification.
Capture with sufficient bandwidth and bound relative timebase error,
trigger interpolation and jitter over each interval and the whole span.
Hold through at least first data sync or the end of an abandoned
attempt. End stable coverage before the next measured off window.
Reserve both edge errors between those intervals and before the 140 ms
discharge ceiling, including intervening attempts without access.
Guard the bounds for measurement errors. Record switch enable
to 90% and 10% to 90% separately. Neither establishes valid VDD.
See [SD Physical Layer Simplified 5.10, §6.4.1](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver5.10.pdf#page=192).
With the PG and contact counters retain the raw
`SD session generation=N first_data_sync_us=T` line before the final
SHOW STATS separator. N counts mounted recording sessions and T is the
positive first durable data stamp of the active session. Reconcile N with
the mount, write and GR1 family history. Cross-check T against the final
sync and the boot stamp during an uninterrupted accepted startup. After
a deliberate same-boot remount keep the original boot sync unchanged and
verify the new generation and new stamp against the replacement family
separately. Never use an earlier session to satisfy the active deadline.
Require a real allocator/depth pair (16,384 entries in PSRAM or 256
internal) and pending count within capacity. After successful recovery,
send the opening BOOT challenge, SHOW STATS and closing BOOT in that order.
Verify both UART directions on the raw trace. The last opening bit must
follow durable sync after opposing errors. Even the most favorable
interval at 115230 baud must accommodate the entire opening command
and reply at ten bits per byte. Inspect the actual first command edge
separately. Offline plus pending must leave at least one synced record.
The worker may write queued records before it reports the written count.
The sum of offline, written
and abandoned records must fit within captured events. Require zero queue
overflow throughout and zero abandoned records before any remount.
Reconcile disrupted attempts and their loss counters separately.
Keep the separate off-time, contact, discharge, no-rebound and five-second
recovery requirements. A missing channel, non-monotone rise, truncated
capture, unknown clock count or uncalibrated error leaves the unit on HOLD."""

SD_TIMING += """ For U1402 add bus.excitation in each cycle of startup_uart and each functional startup.
Copy cycle, clock and acquisition_id from the same bus. Capture +3V3 at U1402.5,
CORE_RAILS_GOOD at TP124, U1402.3 MR, SENSOR_GOOD at U1402.1 and U202.3,
SENSOR_ENABLE at U1401.14, TP505 and
the loaded remote end simultaneously. Keep raw traces. Time fields are integer
ns on the same origin as the SD capture. Use vdd_lo/vdd_hi for first possible
3.023950 V and last guaranteed 3.19395125 V crossing, pg_lo/pg_hi for 30% and
70% of local VDD and en_lo/en_hi for 0.77 and 0.83 V crossing. Include
threshold and voltage uncertainty at each edge. Enter the final tp_ready
and covered through times, then vdd_err_ns, core_err_ns, en_err_ns and
tp_err_ns as separate positive clock errors. Require release at least 12 ms
and within 28.010 ms of both U1402 SENSE and MR becoming valid across all extrema. Reject
any early pulse including prebias, slow ramps, chatter and recovery.
Require enable_rises=1, lost=0 and withdrawn=0. Bound total node_upper_fF
including both probes and board to 45660. Record integer microvolts vdd_min,
vdd_max, core_min, en_min, en_max, blocked_max over prebias and all low-state intervals before the final continuous release ramp, tp_min,
tp_max, remote_min, remote_max and positive error_uv covering all channels.
Use continuous valid-state extrema through durable sync. Check blocked enable
below 0.67 V and enabled at 0.90–1.30 V including error. A 3.0 V
downstream stress is separate and cannot earn normal service credit.
Separately record source_dc_min,
source_min, source_max, source_ripple and positive source_err_uv, each in
integer microvolts at R153.1. Require DC at least 3.28 V at every static load,
including maximum. Require 3.25 to 3.46 V through transitions and absolute
ripple no greater than 30 mV. Include combined ripple uncertainty in source_err_uv.
At U1402.5 relative to U1402.2, keep vdd_min and vdd_max for the downstream
supply after R153, R177, distribution and return. Record pin_rising in
microvolts for the qualified state entering the delay, strictly above
3.19395125 V. Keep the enabled pin strictly above 3.11605 V and at most 3.46 V
even under load. Check U202.1 against its own return at U202.2. U202.5 is the timing capacitor. Require CORE at least
70% of VDD, TP505 at 4.90 to 5.10 V and remote at 4.75 to 5.25 V, including
uncertainty. Record inclusive load_low_uA and load_high_uA for each capture
and retain separate qualification at 0 and 75000 µA and across the FA33
sweep. Retain every failed trace. Qualify ramp and cutoff under all
loading and temperature extremes independently of the boot record."""

SD_TIMING += """ Retain independent traces of supervisor behavior. In excitation
measure primary_mr_lo and primary_mr_hi at 30% and 70% of local VDD at U1402.3,
including input rise, threshold and interconnect error. Give a positive
primary_mr_err_ns. Require primary_mr_min_uv ≥70% VDD in normal service and
primary_mr_max_uv ≤6 V at all times. With SD at 20.10 MHz and CAN2 SPI at
4.02 MHz measure active_x_min_uv at U154.4 ≥4.84 V, active_run_min_uv at U154.2
≥3.34 V and active_mr_min_uv at U1402.3 ≥3.20 V. Capture active_mr_drop_uv as
the worst positive VDD minus local MR, at most 205 mV. Keep run_min_uv ≥3.001 V
even during valid transients. Use the same positive error_uv for voltage extrema.

Measure release_lo and release_hi bounding the initial and final release of
U1402.1, then mr_lo and mr_hi at 25% and 70% of U202 VDD on pin 3. Include
positive release_err_ns and mr_err_ns separately. All times are integer ns.
Bound mr_upper_fF by 50000 on SENSOR_GOOD including measurement loading. Apply
the limits over all crossing combinations, including the earlier and later
of the two uncertainty endpoints. Require 12–28 ms primary delay, MR valid
within 4 µs of release and EN guaranteed high within 15 µs. Keep independent
PG timing and verify the auxiliary monitor is valid by auxiliary_ready_ns
before MR rises. Never use a PG rise to restart either supervisor timer.

Record supervisor_low_uv ≤400000, worst absolute sensor_ground_uv ≤80000
and local receiver mr_low_uv ≤480000 and ≤25% VDD. Require mr_high_uv ≥70%
VDD and the valid auxiliary_min_uv and auxiliary_max_uv within (3.11605,3.46] V.
Measure reset_low_uv ≤250000 and reset_high_uv ≥75% local VDD. Count reset
release independently from the original primary SENSE crossing and from MR
at U202.3. Each measured interval must be 180–420 ms including both errors.
Confirm U202.1 backup threshold separately. CT is U202.5. Take ct_min_pf and
ct_max_pf with positive ct_err_pf within 241080–250920 pF in operation.
Use ct_leak_pa for maximum absolute external leakage and positive ct_leak_err_pa
with total ≤25000 pA. At restart measure maximum absolute ct_residual_uv and
positive ct_residual_err_uv. Enter model_review=1 whenever the guarded residual
exceeds 1 mV or measured timing departs from the characterized MR delay
203.962–370.953 ms or SENSE delay 215.962–398.953 ms. Otherwise enter zero.
A flagged sample requires explicit disposition, even within the mandatory
180–420 ms. Keep each five-second timer running from its original event."""

SENSOR_TIMING = """Also monitor U1402.3 and U1401.14 during each cut.
In the first power_cuts row enter core_hi_ns and core_lo_ns at the
earliest 70% and latest 30% VDD falling crossings, en_hi_ns and en_lo_ns
at the earliest 0.73 and latest 0.67 V falling crossings. Use integer ns
relative to the last powered sample. Include voltage and threshold errors
and enter positive core_error_ns and en_error_ns separately for clock
errors. Signed CORE crossings may precede the last powered sample. Compute
legacy_core_to_en_ns as en_lo_ns plus en_error_ns minus core_hi_ns plus
core_error_ns. Record legacy_core_late=1 above 20000 ns and zero otherwise.
This is the retained coupled-shutdown comparison. PG alone must inhibit SD
and GNSS without pulsing the sensor or CPU reset as long as RUN and SENSE are
valid. Require guaranteed off within 20 µs of both RUN loss and earliest MR
withdrawal after true shutdown, with no extension for prior PG activity.
Put zero in all six timing columns thereafter. In every row enter
integer exc_peak_uv, core_peak_uv and positive exc_err_uv in microvolts.
The first row is the pre-cut baseline. For exc_peak_uv include the
greatest U1401.14 voltage before and throughout the falling edge on
every PG-only, powered RUN, SENSE-only, orphan and manual reset exposure.
Require all powered levels within 0.90–1.30 V including uncertainty.
Retain the 4.10 µs shutdown measurement with the installed node load.
Include the entire disabled
interval after the measured transitions in the next row and all further
interval extrema through restart. Require no EN rebound to 0.67 V
or CORE rebound above 0.60 V. Verify every prebias and chatter stroke
on a fast capture even below supervisor minimum VDD. Repeat rising
qualification for each restoration without resetting the F1 deadlines."""

SENSOR_TIMING += """ For converter shutdown, use separate fast captures and integer
ns relative to the same trigger. In the first row enter run_lost_ns at RUN
withdrawal to 0.30 V at U154.2, buck_en_low_ns when U151.15 falls below 0.90 V, ph_stop_ns at
the end of switching, shunt_strong_ns at Q152 VGS of 2.50 V and positive
stop_err_ns per edge. Include voltage threshold uncertainty. Require disable
and PH stop in less than 30 µs and strong discharge after both within
150 µs of the earlier of the 70% RUN and 0.30 V RUN crossings. Record
disable_from_run_ns and ph_from_run_ns as signed edge differences
buck_en_low_ns or ph_stop_ns minus run_lost_ns. The converter can
stop before the U154.2 tail reaches 0.30 V. Keep the pre-cut sample
powered and check both absolute deadlines including endpoint error. Capture worst turn-on and shutdown overlap_ns including
a separate positive overlap_err_ns. The guarded overlap must be less than
100 ns. Zero all seven timing fields after this first row. Enter buck_en_peak_uv
at the powered baseline, then the highest voltage over each disabled interval
including partial returns. Apply exc_err_uv to every peak. Require at least
1.65 V powered, no more than 0.90 V disabled and no restart before a
qualified return. Preserve the raw timestamped PH and PG cuts through recovery."""

SENSOR_TIMING += """ Keep the paired raw traces for every phase and every
independent fault stimulus, including adverse controls. Retain the timebase,
board serial, exact image, channels and calibration with the raw acquisition.
Record FAST fields only in the first row and zero-fill them on all later rows.
Use integer ns on the indicated local clock with integer fast_err_ns and
fast_err_uv positive per endpoint. Include probe movement and voltage
uncertainty in the timestamp interval. Record worst cases, including a dwell
at the threshold and the fastest ramp. Recheck at minimum and maximum rail.

For a RUN-first loss use the last powered sample as zero. Record run_high_loss_ns
at the first downward U154.2 crossing of 70% of local +3V3, separately
from run_lost_ns at 0.30 V. Record run_vol_uv, the maximum sustained
U154.2 low level with no rebound, including high-impedance operation,
and require ≤0.30 V after uncertainty. Use the earliest of both RUN
markers and U1402 MR 70% for the 20 µs EN limit. Measure primary_hi_ns
and primary_lo_ns at the 70% and 30% U1402.3 thresholds. Capture primary_low_ns
at U1402.1, timer_mr_ns at U202.3, raw_low_ns at U202.6 and U802.1, cpu_low_ns
at U201 reset, permission_low_ns at both U802.3 and U802.13 and on_low_ns
at U801.3. Require primary low within 500 ns, auxiliary MR low within another
400 ns, raw low within another 1000 ns and EN below 0.67 V within 9 µs of
primary low. Additionally require EN below 0.67 V within 4.10 µs of
MR reaching 30%. Retain a 7 µs sensitivity test. Correlate U154.2, both U1402.3 thresholds and the 0.82 V
crossing. Retain an independent high-impedance RUN orphan under rapid loss
below the valid U154 supply, including Q153 capacitance and the separate
35 µs internal-cutoff sensitivity. Record VDD, RUN, MR and EN through
full decay. Flag missing low crossings and unresolved timing for HOLD.
Require CPU reset, EN low and no SD activity within 100 µs of
the last powered sample and RUN loss. Do not recover before qualification.

For U1404 keep paired powered and high-impedance cuts with both polarities
of 80 mV local return displacement. Include the displacement in the
uncertainty on every affected threshold. Record run_powered_ns from X at
U154.4 crossing 4.125 V downward with U154 MR high to RUN ≤0.30 V.
Require ≤50 µs including both errors. Monitor RUN_SENSE at R827.2,
RUN_DIV at U1404.4 and RUN_OK at U1404.5 and U1402.3. Enter run_div_min_uv
for the overall trough, run_div_max_uv for the absolute peak and
run_div_high_uv for the minimum enabled input. Include uncertainty.
Require 0–5.50 V, an active level ≥0.610 V and confirmation of at least
100 mV overdrive on falling. Enter run_od_ns at the first guaranteed
0.3704 V downward input crossing. Require U1402 MR at or below 30%
of VDD by 2 µs later, including both errors. If already low, retain
the true earlier edge. Check run_spikes zero through full decay, slow
starts, chatter, prebiased ports and comparator POR. Do not infer a
guaranteed response from nominal propagation at the input threshold.

Measure the U154.2 load line independently at 3.001 V across operating
temperatures, leakage and tolerance corners. Characterize a matched
fixture with supervisor output isolated or measure the load directly
under controlled conditions. Never drive against a powered output.
Enter run_load_na and positive run_load_err_na in nA, including fixture,
setpoint and transfer errors. Require positive current and ≤800000 nA
after errors at this point. Keep separate direct captures with the actual
MAX811M loaded to the installed network. Require ≥3.340 V at X ≥4.84 V
and ≥3.001 V in valid transients. Capture actual source current at both
levels for supplier review. The 0.8 mA test does not guarantee voltage
at higher current.

Record effective load in fF for run_pad_ff, run_wire_ff, run_sense_ff,
run_div_ff, run_mr_ff and run_q153_ff at U154.2 package and route,
R827.2, parasitics at U1404.4 excluding C1415, U1402.3 and Q153 gate.
Require maxima 20, 30, 60, 25, 60 and 2800 pF respectively, including
probe load and run_err_ff. Do not count Q153 twice. Retain the unloaded
and 50 pF parasitic-only cases separately. Measure C1415 in run_filter_ff
at installed bias and temperature and record the complete RUN_DIV load at
U1404.4 in run_total_ff. Include mounted lands, input, routes and probes.
Use a de-embedded reference or matched coupon for run_div_ff with traceable
uncertainty. Apply positive run_err_ff separately to all three. Require
26.46–27.54 pF for the component, no more than 52.54 pF total and overlapping
bounds for the measured sum. Retain the 53.54 and 78.5 pF loading controls.
Sweep J201 simultaneous edges of EN and UART in both polarities at the
threshold and 4 µs after overdrive with safe isolated stimulus. Keep probe TX
high-impedance outside the valid programming window. Capture RUN_DIV and
RUN_OK including coupling. Count any unintended crossing or chatter in
run_spikes, and require zero through shutdown and recovery.

At U1404.4 relative to U1404.2 capture run_up_min_uv, run_up_max_uv,
run_dn_min_uv and run_dn_max_uv over all rising and falling comparator
trips, including temperature, rail movement and coupled edge sweeps.
Require 490000–510000 µV rising and 470400–489600 µV falling.
Record run_rise_reverse_uv and run_fall_reverse_uv as positive magnitudes
of the largest wrong-way excursions anywhere on each transition,
including held plateaus, simultaneous J201 pulses and recovery. Apply
positive run_sense_err_uv to each threshold and both rebound endpoints.
Target ≤250 µV uncertainty using differential ramp injection and
time-correlated interpolation with independently calibrated slopes.
Use the measured uncertainty even when higher.
The minimum rising minus maximum falling threshold after both errors
must strictly exceed the larger rebound plus both endpoint errors.
Reject an unresolved direction or threshold crossing. Record run_oper_min_uv
for the minimum over every interval at +3V3 ≥1.60 V, requiring ≥0 V
after error. Record run_partial_drop_uv as the largest excursion below
local ground during partial supply, zero if none. Bound this magnitude
to ≤0.30 V including error and require no false assertion.

For every phase repeat with X falling rapidly through 4.125 V into
the unpowered state and 3V3_VIN retained. For orphan timestamps only,
that crossing is time zero. Use a separate fast acquisition. Force
at least +50 µA lift into RUN after X drops below 1 V using an approved
isolated fixture, without exceeding electrical limits. Enter actual
run_orphan_na and positive run_orphan_err_na. Require the lower bound
to cover the stress. Record orphan_hi_ns and orphan_low_ns at U154.2
70% and 0.30 V, orphan_od_ns at the U1404 input overdrive, orphan_mr_hi_ns
and orphan_mr_lo_ns at 70% and 30% U1402 MR. Capture orphan_en_ns at
U1401.14 below 0.67 V, orphan_buck_ns at U151.15 below 0.90 V,
orphan_stop_ns at the last PH pulse and orphan_shunt_ns at Q152 VGS
2.50 V. Apply the same deadlines including the 50 µs limit from X,
the 2 µs comparator path and both converter and sensor limits.
Require ≤60 µs RUN 70% to 0.30 V on every capture. Record peak sustained
run_orphan_low_uv ≤0.30 V and zero orphan_rebounds through restart.
Preserve the earlier 2.8 nF slow-decay and missing-crossing controls.
A low rail cannot excuse a missing event. Keep manufacturing on HOLD
until the energized and orphan paths are measured.

For Q152 use a differential probe between pins 1 and 2 and monitor Y at C162.
For each powered and orphan capture, measure from the first guarded 2.50 V
shunt crossing through at least 4.2 ms after the respective 0.30 V RUN edge.
Use the earliest possible start and latest possible end, including voltage
threshold and sample-time error. Enter the minimum continuous VGS in
shunt_floor_uv or orphan_floor_uv, and the measured endpoint in
shunt_through_ns or orphan_through_ns on that capture's clock. Apply
fast_err_uv and fast_err_ns in addition to the uncertainty of each
RUN origin. Require the guarded floor within 2.50 to 5.10 V. Count all
PH pulses after stop in shunt_pulses and orphan_pulses, and any loss
of strong discharge during the required interval in shunt_rebounds and
orphan_shunt_rebounds. Require zero for all four. Retain the PH record
through qualified restart. Capture the 525 mA GNSS stress separately,
including non-GNSS Y current after 80 µs and ground bounce. Do not use
that control to pass the normal 500 mA limit. Retain a hard-short or
depleted-Y control with early gate collapse separately and require logic
off, no rebound and no uncommanded restart even on that control.

For the sag_ fields inject SENSE-only loss with RUN held and use the measured
primary threshold as origin. Include 5% underdrive and the limiting ramp.
Measure sag_primary_ns ≤47000, sag_timer_ns ≤400 ns later, sag_raw_ns ≤1000 ns
later, sag_cpu_ns ≤50000 and sag_en_ns within 9000 ns of primary low. Record
sag_mr_width_ns ≥1000 ns and positive sag_err_ns. Apply the 50 µs total
supervisor limit as well. Retain the 50+1.4 µs control as adverse evidence.

For independent CPU reset force GPIO42 continuously high before and through
the event. Use raw_assert_ns at U802.1, cpu_assert_ns at U201, manual_end_ns
as the last forced sample and raw_hold_ns as the uninterrupted low duration.
Measure manual_permission_ns and manual_on_ns as delays from U802.1 low to
SD_PERMISSION low within 4.80 µs and to ON and all selectors safe within
6.05 µs. Repeat through fastest partial-power decay. Record partial_off_ns
through the last safe edge and observer_ns to first logic exit at 1.70 V.
Require >2.8 µs guarded separation. Include C816 and all parasitics inside
permission_low_ff to permission_high_ff with positive permission_error_ff,
28–42 pF total with 27 pF C816. Retain the prior 24–36 pF pressure sweep with the 22 pF network separately. Preserve both timing limits. Record zero raw_failures and decoupled_restarts. The fallback
never replaces earlier warning, clock or no-traffic deadlines.

Keep the largest disabled level in each of mr_vol_uv, sensor_vol_uv,
timer_vol_uv, raw_vol_uv, cpu_vol_uv at the 1.70 V endpoint, permission_vol_uv, select_vol_uv and
on_vol_uv. Limits in mV are 510, 400, 480, 250, 425, 450, 450 and 350.
Also measure U1402 MR ≤30% and U202 MR ≤25% of their respective local VDD.
Enter signed_undershoot_uv as positive magnitude of negative MR excursions
and positive_overshoot_uv as maximum voltage. Stay within −0.30 to 6 V.
During separate PG-only warnings hold logic above 3.11605 V and capture
logic_high_uv, warning_min_uv at EN within 0.90–1.30 V, sensor_good_min_uv ≥70% local
logic, cpu_min_uv ≥75%, raw_high_uv and permission_high_uv ≥1.35 V under
continued request. Require early_reset=early_drop=0. Preserve adverse cases
including the earlier CORE-coupled shutdown and permanent fault while seated.

For every A08 interruption append the **charger** group to the first sample
and zero it thereafter. Exercise PG-only and RAW-only overrides separately
with the other input held high. Include coherent loss, card-only veto,
slow and abrupt removal, immediate restoration, retained GPS_VIN, repeated
early PG and chatter. Do not command an active sensor restart for a PG-only
fault. Capture both U406 inputs, supply and local return, EN at U405.3,
and unfiltered R415, R128 and U405 input and output measurements.
Keep raw traces including the first 2 ms and throughout the next valid
release. Positive errors must cover the whole acquisition chain.

1. With +3V3 ≥3 V use charger_pg_ps and charger_raw_ps from the first
   guaranteed low input to sustained EN ≤0.40 V, each ≤100 ns inclusive
   of two charger_skew_ps errors. Repeat rising with both asserted
   through ≥2 V at EN for charger_release_ps. Under 1.65–3 V measure
   charger_brown_ps to disable within 2 µs. At the pin limit PG low
   to 0.40 V, RAW low to 0.25 V, and allow at most 30 mV return error.
2. For both inputs report both extremes at 3 V equivalent with actual
   VCC ratio and uncertainty. Require rising 1.88–2.32 V and falling
   0.88–1.24 V. Keep charger_low_uv as the absolute falling floor in
   the active 3–3.46 V range. Read charger_disabled_uv and charger_on_uv
   at EN, plus charger_partial_uv ≤0.30 V once inactive. Repeat disabled
   and back-powered tests through the undocumented 0.2–0.8 V interval,
   cold boot and partial brownout. Require zero unauthorized pulses.
3. Record charger_epoch_ns per edge. Measure charger_hold_ns across at
   least 10 ms after the first loss, and charger_off_ua_ns as the delay
   to U405 forward source remaining ≤250 nA including both errors.
   Record charger_live_ns and charger_steady_ns from the same epoch as
   raw_return_ns. Never restart before RAW and PG. Require GPS_VIN
   ≥2.70 V during the pulse and ≥4.60 V by 2 ms, holding for any shortfall
   at 1.5 ms. Keep ≤500 mA at U405 output and ≤930 mA total at R128 in
   every case. Include probe and thermal uncertainty. Apply the separate
   10 ms leakage and 25 ms signed isolation tests to A03.
"""

SD_TIMING += """ Use a guarded high impedance CT probe. A 10 MΩ tool alone
draws 129 nA at 1.29 V and invalidates the 25 nA budget. Include input bias,
surface leakage and all fixture current. Capture ct_residual_uv directly
before each start and retain the discharge trace. Keep SENSE, MR and RAW
observations independent of CT loading.

Scope U201.3 and U202.6 continuously. In excitation record esp_low_uv ≤600000
during reset, esp_spare_uv as the least simultaneous 0.25 × local VDD minus
EN with positive guarded margin, and esp_high_uv at least 75% of local VDD
while running. Include the full point-by-point subtraction error in error_uv.
Use esp_rebounds=0. Measure esp_delay_ns from actual RAW high to valid ESP_EN
with positive esp_err_ns, strictly positive to 2000 ns inclusive at the upper
bound. Include fixture loading in esp_load_ff ≤50000 and raw_load_ff ≤40000.
Keep gpio42_pre_uv ≤733000 and raw_preserve_uv, the permission level before
a valid request, ≤450000.

Measure C1412 installed at 32340–33660 fF using c1412_min_fF, c1412_max_fF
and positive c1412_error_fF, plus input, traces and probe_fF ≤12000. For
every cycle capture VGS directly across Q1402, U1401 EN, SENSOR_REG and
EXC_FB, including the entire prior shutdown. Require dump_clear_lead_ns from
VGS ≤0.15 V to EN crossing 0.77 V strictly positive after dump_err_ns and
en_err_ns. Use dump_active_uv for maximum VGS while enabled. Require
dump_glitch=0. Record dump_before_uv at entry, dump_residual_uv just before
enable ≤350000, dump_fb_min_uv above −300000 and dump_fb_max_uv below 12000000.
Check settled fb_trough_uv and fb_crest_uv against 792000–808000 with positive
fb_error_uv. Use dump_cold=1 only for the first cycle A with proven entry
≤0.35 V and zero dump_high_uv and dump_dwell_ns. For any warm or unknown
history use dump_cold=0. Measure dump_high_uv ≥2500000 sustained for
dump_dwell_ns ≥11000000 plus twice the edge uncertainty. Retain the same
residual and nonoverlap proof. Apply error_uv to each rail and differential
quantity including common mode, loading and reference error."""

SENSOR_TIMING += """ In each first FAST row measure Q1402 gate to source
at the initial dump_edge_ns crossing 0.22 V after EN is below 0.67 V.
Require positive separation beyond both timing errors. Capture dump_on_ns
and dump_stop_ns bounding at least 11 ms continuously at dump_gain_uv
≥2500000 after subtracting two dump_edge_err_ns. Require dump_max_uv ≤150000
during enable, dump_residual_uv ≤350000 immediately before renewed enable,
dump_fb_drop_uv as the magnitude of any negative FB excursion below 300000
and zero dump_overlap and dump_rebound. Preserve direct traces of the whole
recovery and an independent bus.excitation proof on restart.

Capture RAW at U202.6 and ESP_EN at U201.3 over the full trajectory with
local grounds. Use ena_low_ns for EN guaranteed low within 1000 ns after RAW
low, ena_through_ns covering at least 100 µs and socket switch cutoff, and
ena_rebounds=0. Measure ena_peak_uv ≤600000 while asserted, ena_vil_spare_uv
as minimum simultaneous 0.25 × local VDD minus EN down to 1.70 V, with
positive guarded margin. Retain cpu_vol_uv ≤425000 at 1.70 V. Use the
full differential uncertainty. Check both the highest and lowest rails and
all intermediate values. Use reset_sink_ua ≤400 down to 1.50 V, esp_fixture_na
≤18000 summed opposing current and reset_ground_uv ≤30000 maximum absolute
reference displacement. Include reset_err_ua, esp_fixture_err_na and
reset_err_uv respectively, all positive.

During an unforced reset record gpio42_low_ns by 100 µs, gpio42_blocked_uv
≤733000 and permission_blocked_uv ≤450000 held through raw_return_ns and
gpio42_through_ns until fresh request. Verify no pulls, gpio42_pulls=0 and
permission_rearms=0. Retain the separate forced request held high after
the card became valid. Require held_bus_good=1 before injection, held_latched=1
at U807.4, held_reconnects=0 and held_capture_ns covering at least 180 ms
plus both endpoint errors. Also exercise forced-high before first permission
as an adverse condition. Without a falling bus edge this cannot prove the
latch. Confirm no inadvertent request at power-on. Bound permit_cross_ff
≤1500, permit_charge_fc ≤2000 and permit_leak_na ≤4500, each including its
positive permit_cross_err_ff, permit_charge_err_fc or permit_leak_err_na.
Inspect both edges including the 1.01 pF control. Require permit_spikes=0.

Capture both U805 channels at actual local bias. Refer input threshold
measurements to 3.00 V by multiplying by three divided by local VDD.
Record buffer_up_min_uv to buffer_up_max_uv in 1880000–2320000 and
buffer_dn_min_uv to buffer_dn_max_uv in 880000–1240000. Also require absolute
buffer_low_uv at least 880000 at falling trip and absolute output drop
buffer_drive_uv ≤110000 from either rail. Include positive buffer_err_uv
after scaling. At buffer_load_ff ≤15000 on each output require worst
buffer_delay_ps ≤4800 at the specified switching levels. At U803.1, U803.6
and U807.6 use buffer_slope_ps_v ≤10000 over 0.8–2.0 V, both directions.
Include positive buffer_err_ps and buffer_slope_err_ps_v respectively.
Require buffer_faults=0 and retain the 30 pF, 5500 ps adverse control as
separate evidence. Repeat A08 with the original independent PG, shutdown
and actual card-only stimuli. Retain full source traces for each run."""

SD_TIMING += """ Supply one bus.regulator object on the same cycle, clock and
acquisition_id for each A01 and routine startup. Retain the scope files,
calibration, CSV and exact trace returned by the clock converter. At U151.15
capture the first possible 1.10 V and last guaranteed 1.40 V crossing
as enable_lo_ns and enable_hi_ns in integer ns. Include threshold and
voltage errors. Record positive enable_err_ns, alignment_ns over the entire run
including drift, ss_err_ns and sw_err_ns per transition including threshold
timing and rounding, and positive clock_ppm. Include probes in ph_upper_fF
and ss_upper_fF limited to 5000 and 25000. Require rises=1 for EN and
lost=withdrawals=slips=0. Keep synchronized diagnostics for every failed start.
Record integer microvolts with a positive common error_uv bounding each
channel. Include pin and local ground movement. Capture vin_min, vin_enable,
vin_loaded and vin_max at U151.1/.2/.16 from EN, across EN, during active
demand and at the peak. Require 4.58 to 5.10 V, at least 4.67 V at release
and 4.70 V at load. Record en_min, en_low, en_high, en_max for EN including
disabled maximum ≤0.90 V and enabled minimum ≥1.65 V. Enter prebias_max
≤0.10 V at R153.1 immediately before each U151.15 rise, allowing for the crossing window. Verify pg_min, pg_low ≤0.30 V while actively low and
pg_max on U151.14 including the other open-drain drivers. Record fb_ready at
the valid CORE edge, fb_min, fb_max after settling at U151.6. At assertion
require 93–107% of the 0.790–0.811 V reference, then 95–107%. Confirm
individual UV, OV and release transitions on separate sweeps.
Record fb_300_ns and fb_550_ns at the first possible VSENSE crossings
of 0.300 and 0.550 V, and fb_85_ns at its first possible crossing of
85% of the measured settled feedback. Give positive fb_err_ns including
threshold error, final-value uncertainty, timing and rounding. Use the
first crossing even on a nonmonotonic trace. Each quarter or half-rate
cycle must begin before the corresponding first or second threshold.
Only the last such cycle may straddle the crossing. Require full rate
by the third crossing and no later reversal. Record L151 signed valley_ua
and peak_ua in integer microamps from the first PH pulse through the
whole capture including foldback. Apply positive current_err_ua at both
ends. Require ≥−750000 and <2900000 µA after error. Retain separate
forced-mode and prebias challenges up to 0.30 V. Verify en_min,
en_max, pg_min, pg_max, rt_min and rt_max between −0.30 and 7 V,
ctrl_min and ctrl_max across SS, VSENSE and COMP between −0.30 and 3 V.
Capture ss_reset immediately before charging strictly below 40 mV including error, ss_200_ns,
ss_600_ns and ss_1100_ns at 200, 600 and 1100 mV including threshold
uncertainty. Provide cap_lo_pf and cap_hi_pf bounding C153 including drift
and measurement loading. Require 9400–10600 pF and 1–3 µA charging from
200 to 600 and independently from 600 to 1100 mV. Verify feasible
initial 200 mV timing including the measured reset level and enable
window. Require consistent extrema over the same capture.
Capture boot_abs_min relative to ground and boot_min and
boot_max relative to PH, ph_min and ph_max relative to power ground. Require
BOOT ≥−0.30 V and BOOT−PH −0.30 to 7 V. Include each negative and positive
excursion using the [edge export and timing
checks](../../inspection/README.md#regulator-clock)."""
