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
(first command start). Decode the first command at the socket and enter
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
internal) and pending count within capacity. The sum of offline, written
and abandoned records must fit within captured events. Require zero queue
overflow throughout and zero abandoned records before any remount.
Reconcile disrupted attempts and their loss counters separately.
Keep the separate off-time, contact, discharge, no-rebound and five-second
recovery requirements. A missing channel, non-monotone rise, truncated
capture, unknown clock count or uncalibrated error leaves the unit on HOLD."""

SD_TIMING += """ For U1402 add bus.excitation in each cycle of startup_uart and each functional startup.
Copy cycle, clock and acquisition_id from the same bus. Capture +3V3 at U1402.5,
CORE_RAILS_GOOD at U1402.3, SENSOR_ENABLE at U1401.14 or U1402.1, TP505 and
the loaded remote end simultaneously. Keep raw traces. Time fields are integer
ns on the same origin as the SD capture. Use vdd_lo/vdd_hi for first possible
3.023950 V and last guaranteed 3.19395125 V crossing, mr_lo/mr_hi for 30% and
70% of local VDD and en_lo/en_hi for 0.77 and 0.83 V crossing. Include
threshold and voltage uncertainty at each edge. Enter the final tp_ready
and covered through times, then vdd_err_ns, core_err_ns, en_err_ns and
tp_err_ns as separate positive clock errors. Require release at least 12 ms
and within 28.010 ms of both inputs becoming valid across all extrema. Reject
any early pulse including prebias, slow ramps, chatter and recovery.
Require enable_rises=1, lost=0 and withdrawn=0. Bound total node_upper_fF
including both probes and board to 50000. Record integer microvolts vdd_min,
vdd_max, core_min, en_min, en_max, blocked_max over prebias and all low-state intervals before the final continuous release ramp, tp_min,
tp_max, remote_min, remote_max and positive error_uv covering all channels.
Use continuous valid-state extrema through durable sync. Check blocked enable
below 0.67 V and enabled at least 0.90 V. Separately record source_dc_min,
source_min, source_max, source_ripple and positive source_err_uv, each in
integer microvolts at R153.1. Require DC at least 3.28 V at every static load,
including maximum. Require 3.25 to 3.46 V through transitions and absolute
ripple no greater than 30 mV. Include combined ripple uncertainty in source_err_uv.
At U1402.5 relative to U1402.2, keep vdd_min and vdd_max for the downstream
supply after R153, R177, distribution and return. Record pin_rising in
microvolts for the qualified state entering the delay, strictly above
3.19395125 V. Keep the enabled pin strictly above 3.11605 V and at most 3.46 V
even under load. Verify the separate U202.5 rules. Require CORE at least
70% of VDD, TP505 at 4.90 to 5.10 V and remote at 4.75 to 5.25 V, including
uncertainty. Record inclusive load_low_uA and load_high_uA for each capture
and retain separate qualification at 0 and 75000 µA and across the FA33
sweep. Retain every failed trace. Qualify ramp and cutoff under all
loading and temperature extremes independently of the boot record."""

SENSOR_TIMING = """Also monitor U1402.3 and U1401.14 during each cut.
In the first power_cuts row enter core_hi_ns and core_lo_ns at the
earliest 70% and latest 30% VDD falling crossings, en_hi_ns and en_lo_ns
at the earliest 0.73 and latest 0.67 V falling crossings. Use integer ns
relative to the last powered sample. Include voltage and threshold errors
and enter positive core_error_ns and en_error_ns separately for clock
errors. Require guaranteed off within 20 µs of earliest CORE withdrawal.
Put zero in all six timing columns thereafter. In every row enter
integer exc_peak_uv, core_peak_uv and positive exc_err_uv in microvolts.
The first row is the pre-cut baseline. Include the entire disabled
interval after the measured transitions in the next row and all further
interval extrema through restart. Require no EN rebound to 0.67 V
or CORE rebound above 0.60 V. Verify every prebias and chatter stroke
on a fast capture even below supervisor minimum VDD. Repeat rising
qualification for each restoration without resetting the F1 deadlines."""

SENSOR_TIMING += """ For converter shutdown, use separate fast captures and integer
ns relative to the same trigger. In the first row enter run_lost_ns at RUN
withdrawal, buck_en_low_ns when U151.15 falls below 0.90 V, ph_stop_ns at
the end of switching, shunt_strong_ns at Q152 VGS of 2.50 V and positive
stop_err_ns per edge. Include voltage threshold uncertainty. Require disable
and PH stop within less than 30 µs and strong discharge after both within
150 µs of RUN loss. Capture worst turn-on and shutdown overlap_ns including
a separate positive overlap_err_ns. The guarded overlap must be less than
100 ns. Zero all seven timing fields after this first row. Enter buck_en_peak_uv
at the powered baseline, then the highest voltage over each disabled interval
including partial returns. Apply exc_err_uv to every peak. Require at least
1.65 V powered, no more than 0.90 V disabled and no restart before a
qualified return. Preserve the raw timestamped PH and PG cuts through recovery."""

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
