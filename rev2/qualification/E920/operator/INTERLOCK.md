# A08 first-article isolation evidence

**HOLD.** Do not energize a unit until the approved fixture, measurement plan and hold releases exist. These checks address the interlock timing. They cannot prove file durability, card behavior, probe calibration or capture authenticity from a CSV.

## Capture set

Use an independent externally powered recorder. Arm it before F1. Record local grounds, 5V_VIN at R812.1 and U121.21, R814.1, SD_REF at C810, both U804 outputs, INPUT_MON, CORE_RAILS_GOOD, GPIO42, U803.6 and .4, U801.3, U802 VDD and all four selectors, both sides of CLK, CMD and DAT0, J801 supply, load and all applicable rail validity markers. Use the same calibrated timebase or demonstrate end-to-end synchronization. Include sample clock, trigger interpolation, voltage thresholds, drift, probe loading, deskew, PG propagation and release delay on the raw traces. Preserve command identity and the busy interval after the last command. Record interruption and active-session first sync separately.

1. Record every phase in the fixed order mount, write, sync, rollover, ble and loss. For each, acquire separate held and release cases on the actual powered path at the same observed bus rate. The two captures are slots 0 and 1. Keep the complete measured phase survey in the release case. The held and release records must come from this phase of this acquisition.
2. Under mount only, **also** record slots 2–25. Use 10,000 then 20,000 kHz. At each rate use the six stimuli below in order. Within every stimulus record held followed by release. Keep pending busy evidence at each speed in both modes. Include partial power, masking, the final check-to-command race, chatter and both directions. The 24 characterization captures are separate from the 12 actual captures.
3. Keep one original native scope archive per slot. Include its calibrated waveform channels and every sweep segment, including adverse settings. Preserve a failed, aborted or out-of-window acquisition and obtain a new complete acquisition after disposition. Reject missing phase coverage, any scope clipping or a failed time or voltage bound. Do not replace captures, remove a missed event or average delays.
4. Independently verify activity before the warning. Confirm no command, signal coupling, backfeed, partial-power injection, busy completion credit or autonomous rearm after isolation, including PG returning before software handles the edge. Check actual electrical levels in both directions, all preceding segments and all rail envelopes. Abort if the hardware is already isolated at the start of a capture.

| stimulus | Required profile |
|---|---|
| actual | Observed operational cut for that phase, slots 0–1 only |
| 020 | Sustained 0.020 V/µs fall |
| 100 | Sustained 0.100 V/µs fall |
| 20225 | Sustained 0.20225 V/µs fall |
| 250 | Sustained 0.250 V/µs fall |
| plateau | Slow approach at 0.00025 V/µs, precharged dwell near the lower trip bound, then 0.250 V/µs fall |
| pg | Independent PG withdrawal with healthy upstream input |

Capture the service envelope through 0.25 V/µs at both local points. Retain earlier 2.45 and 3 µs sensitivities separately as adverse controls. For all voltage stimuli reference the downward **6.780109980 V at R812.1**. Use the exact analysis constant in trigger_nv (6780109980 nV, rounded upward by less than 1 nV) and bound the actual crossing. This precision describes the threshold in the calculation. It does not imply instrument resolution. Capture the 48 mV tap and ripple challenge at U121.21, 6.732109980 V, plus the earlier 38.019 mV sensitivity at 6.742090812 V. Evaluate the 3,500 ppm drift sensitivity separately at 6.765113119 V, 6.717113119 V with the 48 mV offset. Never substitute these cases for the local origin. Retain the superseded 6.786341671 V and 6.748322504 V pair as negative controls. The 6 V marker is diagnostic. A late comparator, PG or IRQ edge cannot start this timer. For pg use zero in trigger_nv and time the independently applied withdrawal, including the uncertainty of that edge.

## Verify the monitor first

Keep R814.1 above 3.11605 V and at or below 3.46 V throughout the valid service interval, including probe and local return error. Check effective C810 from 446.5 to 493.5 pF on the 470 pF population. Include board, comparator and probe loading in the measured SD_REF time constant of 3.60–4.25 µs. Capture startup settling, both comparator channels and the worst input perturbation including VOS. The total differential error at the comparator must stay within 5 mV. Verify both comparator polarities at service temperature, offset and contamination corners. Preserve uncertainty on every limit.

Record worst-case switching pickup at both R812.1 and U121.21 while observing both comparator inputs. Refer to the 5V_VIN input and bound the late and early errors separately, without subtracting opposite peaks. Keep the DC tap, PWM term and comparator disturbance independent. Include the 4.53 kΩ R811 and 7.50 kΩ R810 with their installed ±1.25% tolerances. Resolve the full measurement uncertainty including trigger alignment, sample interpolation, probe delay and loading at both 1.30 µs held and 2.20 µs release limits. Reject an unresolved crossing even if the nominal waveform passes. Check C811 separately from the total input loading. Retain the positive 21–25 pF subset and full 16–25 pF qualification. A model is insufficient to establish the measured limits.

## Record every release phase

Use one row for the held request with GPIO42 high through isolation. The release case starts with a separate worst case where U802.13 goes low early enough that channel 4 has already opened before Q falls. Then sweep GPIO42 withdrawal across the U803.4 fall, from at least −100 to +100 ns. Include calibrated endpoints. Sort measured settings in strictly increasing order. Two settings must remain distinct after opposing errors and at most 5 ns apart after error. Densify the sweep where the output changes or use smaller increments throughout. Include relative timing of GPIO42, U802.13 and the observed Q fall. The earliest fully open control stays a separate first row and must precede the sweep even with timing uncertainty. Keep each request edge and held witness inside the recorded window.

Record integer fields in the [exact exported order](interlock_prepare.py). The CSV contains phase, slot, raw, speed_khz, stimulus, mode (held or release), trigger_nv followed by the measurements below. The raw field is the scope file name next to the CSV. Use a simple name of letters, digits, periods, underscore or dash starting with a letter or digit. Repeat that file name and slot identity on every member of its sweep. Use a different file for every slot.

| Fields | Measurement |
|---|---|
| logic_valid_ns, arm_ns | Start of uninterrupted valid R814.1 logic and actual SD arm. Require at least 20 ms valid before arm including both edge uncertainties. Keep the complete prehistory in the original record. |
| tap_abs_uv, pwm_late_uv, pwm_early_uv, rail_err_uv | Magnitudes in µV with positive aggregate error added independently. Require DC tap ≤8 mV, late PWM distortion ≤40 mV and early PWM distortion ≤42 mV under the actual switching load. |
| diff_a_uv, diff_b_uv, diff_err_uv | Absolute residual error and positive uncertainty at each U804 comparator, ≤5 mV including offset, bias, local ground, coupling and common-mode effects. |
| c810_ff, ref_extra_ff, ref_cap_err_ff | C810 and separate board, comparator and probe capacitances in fF. Include positive error on each. Require 446.5–493.5 pF and 5–25 pF respectively. |
| tau_low_ns, tau_high_ns, tau_err_ns | Effective SD_REF time constant bounds, with positive error, 3,600–4,250 ns. |
| c811_ff, mon_ff, mon_err_ff | C811 alone and total INPUT_MON capacitance at U804.3 in fF, each with positive error. Require 15.68–16.32 pF and 16–25 pF respectively. Include package, probe and board. Require the smallest total to cover the largest standalone value. |
| input_mid_ff, ref_mid_ff, return_ff, mid_err_ff | INPUT_MON_MID and SD_REF_MID individually 0.3–1.5 pF, MON_RETURN ≤1.5 pF, including positive error. Enter all four fields in fF. |
| start_ns, through_ns, valid_to_ns | First and last captured time, then earliest loss of hardware validity (including monitored supply, service nodes, sensor and card). Use the last demonstrably valid point if no electrical limit was crossed, especially for pg. Include at least 3 µs after the trigger and at least 10 µs after bus_open_ns. Allow opposing edge and skew errors at both ends of the latter interval. Keep intentional early PG distinct from actual electrical failure. |
| od15_ns, trigger_err_uv, slew_floor_uv_us | First INPUT_MON minus SD_REF crossing −15 mV, positive local threshold error and positive lower slope magnitude through the trigger in µV/µs. Use zero in these three fields only for pg. For the plateau bracket the local crossing on the actual trigger segment and preserve the dwell separately. |
| core_ns, clear_ns, q_ns | CORE withdrawal, [U803.6 at ≤0.80 V](https://assets.nexperia.com/documents/data-sheet/74LVC1G175.pdf#page=6) and U803.4 at ≤0.35 V. Use the latest qualified crossings through all chatter. Times may be negative relative to the late-threshold origin. |
| on_ns, sel1_ns, sel4_ns, sel10_ns | [U801.3 at ≤0.35 V](https://www.ti.com/lit/ds/symlink/tps22917.pdf#page=5), then [U802 pins 1, 4 and 10 at ≤0.45 V](https://www.ti.com/lit/ds/symlink/tmux1511.pdf#page=6). |
| bus_open_ns, last_pass_ns | Measured latest electrical isolation of all three paths and last transferred edge in either direction, including ringing and re-coupling. Use the last verified pretrip transfer for an idle interval. Reject a transfer later than physical separation after allowing opposing errors, even when both timestamps meet the absolute deadline. |
| edge_err_ns, origin_err_ns, skew_ns | Positive edge, trigger and relative alignment errors in ns. Include both voltage and time error. Round uncertainty upward. For voltage triggers cover at least 1000 × trigger_err_uv divided by slew_floor_uv_us. |
| logic_min_uv, logic_max_uv, level_err_uv | Minimum and maximum local R814.1 voltage during qualification and positive aggregate error in µV. Require >3.11605 and ≤3.46 V including error. |
| clear_low_uv, u803_low_uv, on_max_uv, sel_max_uv | Worst qualified low voltage at CLR, Q, ON and the highest of the three bus selects through the inhibited interval in µV. Apply level_err_uv to each. |
| gpio_offset_ps, gpio_err_ps, open_before_q | Calibrated GPIO42 fall time relative to Q fall in signed ps, positive error including both edges, and 1 only when channel 4 was already open at Q fall. For held use the verified high-through time relative to Q as a lower bound and set open_before_q to 0. |
| clk_open_high, host_rises | Use 1 only for an observed high CLK on the socket side at opening, otherwise 0. Count certain MCU-side rising edges within the first 10 µs after CLK disconnect, allowing for timing uncertainty. |
| socket_extra, socket_unresolved | Counts of excess J801 CLK rising edges and unresolved possible events after CLK disconnect. Both must be zero through the full capture, including any renewed MCU activity. |
| tx_busy_ns, lost, slips, rearm, credited | Observed card busy interval after the trigger, counting only captured time after timing uncertainty. Independently mark truncated busy in the original trace. Counts of lost samples, timing slips, renewals without a fresh request and interrupted operations credited as durable must all be zero. |

[Every event is evaluated](interlock.py). The last qualifying edge plus trigger, edge and synchronization errors must occur by 1.30 µs held or 2.20 µs release and strictly ahead of actual validity loss after allowing skew and independent edge errors. Separately retain raw processor dispatch, last-command, inhibit, busy, validity and readback measurements. Check interrupted records and tell the driver about every unconfirmed tail. A still-busy card earns no completed sync.

## Exclude clock rebound

1. Observe host CLK and the J801.5 socket clock against local pin 6, socket supply pin 4, CMD and DAT0. Mark the instant the clock path disconnects separately from the latest opening across all three paths. Check threshold crossings from the clock opening, including when the other paths remain active. The minimum observation window extends 10 µs past the **last** opening including both endpoint errors.
2. For each 10 and 20 MHz supplemental set, and for both held and release requests, capture opening on a high socket clock with the host clock continuing. Require at least 99 and 198 certain host-side rises respectively in the 10 µs interval. At most 101 or 201 fit within the approved rate ranges. Retain natural host stops and challenge resumed drive at different phases. Extra clocking on the host side can be intentional.
3. On the socket side include probe loading, channel alignment, voltage uncertainty and ringing. Record the falling transition through VIL and 0.30 V. Check for a positive crossing or recrossing anywhere from 0.25 to 0.625 times the local operating card voltage. Apply tighter limits for the selected medium. Treat ambiguity as a failure. Record all excursions during partial power and check absolute limits.
4. The automated gate checks the declared interval and event counts. Review the actual trace and threshold reconstruction independently. The minimum coverage alone cannot exclude later rebound. Continue through full discharge and re-arm, verify no card-side clock until a fresh valid request, and check the distinct 140 ms discharge and startup requirements.

## Bind the evidence

Set the first-article identity and interruption_review acquisition_id before collecting evidence. Keep the actual scope files together with events.csv outside the repository and the run folder. Use a fresh, absolute external staging path for STAGED, outside the inputs and station custody directory.

~~~sh
python3 -B operator/interlock_prepare.py headings
python3 -B operator/interlock_prepare.py stage "$RUN/run.json" "$SCOPE/events.csv" "$STAGED"
~~~

[The staging utility](interlock_prepare.py) reads those files, hashes the original bytes and checks every event. On success indices.json maps the six phase names to the six SHA-256 indices. Put each index in interlock_index at t_us=0 for that phase in power_cuts. Leave every later row empty in this column. Bind and sign the run through the normal station. An interrupted stage with no final inventory has no authority.

Have the independent service register the six index files, 36 scope objects and their 36 owner receipts in the externally protected, read-only GR86_A08_RAW store. Keep the complete original files, CSV, calibration records and inventory. Never overwrite existing objects, reassign a raw file or purge a failed run. Only commissioned evidence custodians may resolve conflicting records. Keep prior acquisitions available for retrospective reviews. Use separate storage from GR86_I05_CUSTODY and from the run itself. Set GR86_A08_RAW to its absolute directory for review. The first-article inspector reopens the actual waveform bytes. The index binds serial, lot, logger MAC, board, firmware, design, instrument record, A08 acquisition and phase. A receipt associates only one raw digest with one case in one index. Require independent review against the instrument and the actual acquisition chronology. Hashes establish consistency only.

[Offline tests](../inspection/interlock_trial.py) use disposable records and verify the grid, guard bands, release timing, clock selection, credentials and file integrity. Routine production checks retain their own startup and acceptance requirements.
