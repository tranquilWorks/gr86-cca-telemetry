# Input protection experiments · HOLD

The [native board](../cad/GR86_Rev1.kicad_pcb) keeps D103, Q1103 and the two branch filters. The alternatives below are numerical experiments only. None is in the placement file. A local U121 operating point, a good EN trace or a slow F1 edge cannot establish that either fuse waveform is acceptable. Test all three currents on the same timebase, both polarities, the actual display and repeated events.

## Why an input regulator was screened

[The static comparison](../checks/prereg-summary-HOLD.csv) evaluates a pass element immediately following D103. [The calculation](prereg.py) uses extracted resistance on each side, whole-path display debit, the high-voltage constant-power root and the lower limit set jointly by 10 V local VIN and the F101 RMS allocation. It checks a high programming error for dropout independently of a low error for current. There are [1,728 evaluations](../checks/prereg-HOLD.csv). The guard already in the load allocation is counted once. No resistor, transient or assembly benefit is assumed.

At 12 V with 0.75 V D101, 1.65× foil resistance, 871.181 mA at the upper 5 V rail bound, 80% efficiency and 100 mA RMS ripple even at zero peak duty, an ideal regulator has just 783.67 mV of steady adjustment window. Using all of it still requires dissipating at least 2.12 W in the 16 V screen. A negative width rules out that screen. A positive width only permits further study.

| Device and source | Evidence used | Remaining steady window at this point |
|---|---|---:|
| [LT3065](https://www.analog.com/en/products/lt3065.html) | 500 mA rating, ideal accuracy and dropout | Already 49.71 mA short at the highest feasible local rail |
| [LM2941](https://www.ti.com/lit/ds/symlink/lm2941.pdf) | 1.275 V reference ±64 mV, 1 V dropout screen | −1246.28 mV |
| [LT3081](https://www.analog.com/media/en/technical-documentation/data-sheets/3081fc.pdf) | SET 48.75–51.25 µA, 1.5 V dropout screen | −1245.03 mV |
| [LT3086](https://www.analog.com/media/en/technical-documentation/data-sheets/lt3086.pdf) | 392–408 mV and 49–51 µA bounds, ±2% screen, 425 mV differential, zero added current | −62.34 mV |

Even interpolating LT3086 dropout to 292 mV between 235 mV at 0.5 A and 425 mV at 1.5 A gives +71.47 mV steady and −39.12 mV simultaneous at zero burden. Add just 4.5 mA and steady becomes −10.93 mV. 4.5 mA typical and 9 mA maximum at 0.5 A, interpolation to 20.1 mA and the 1.5 A endpoint are sensitivities. Interpolation cannot guarantee the 0.8 A point. These screens preclude selecting these parts on nominal dropout.

## Independently slew-controlled branches

[Tracker decks](tracker_model.py) put a P-channel stage between D103 and C103 and a separate one between Q1103 and C1102. The common source, harness, fuse, protection, filters, keyed event, display and initial operating point remain loaded. A second pass solves the circuit from a DC estimate without forcing a startup state. A disconnected stage on either branch would miss an overload on the other. The [registry and verifier](tracker.py) retain earlier failed topologies alongside improved ones.

* [Renesas NP15P06SLG](https://www.renesas.com/en/document/dst/np15p06slg-datasheet?r=499286) sets the scale for a 60 V P-channel device. The gate threshold range is −1 to −2.5 V. The typical 1100/150/100 pF input, output and reverse transfer values and 95 mΩ maximum at −4.5 V, −7.5 A anchor a stress model. The level-one curves, fixed capacitors, series resistance and parameter spreads are approximations. The model cannot certify SOA, reverse recovery or transient thermal impedance.
* [TLV9061-Q1](https://www.ti.com/lit/ds/symlink/tlv9061-q1.pdf) supplies representative 10 MHz, 6.5 V/µs and 1.8–5.5 V operating figures. Check input range at **each** amplifier pin relative to its floating supply, including before regulation. The models have idealized shutdown below 2 V and simplified startup, rail limiting, gate charge and local shunt. A production path would need an actual disable circuit, absolute ratings, UVLO, compensation, quiescent budget and hot behavior.
* A proportional/integral gate loop limits charging. A reset path removes the integrated error after negative excursions. The repeated pulse exposes windup hidden by an isolated pulse. The transistor reset, attenuated sense, floating reference and lag networks in `trial` and `damped` are separate from the ideal reset control. Each is checked with its own DC burden.

### What failed

The numerical readback checks [738 distinct inputs and 770 outputs](../checks/tracker-HOLD.json) across 366 pulse, 52 cold, 32 two-event keyed and 288 DC cases and rejects four edits. Keep a signed margin for each gate. For the transient decks the 10 mA allowance leaves 0.79/0.59 A for F101 peak/RMS, 0.89/0.74 A for F1101 and 1.79 A combined peak. The F1 slew bounds remain +0.020 and −0.250 V/µs.

* [Live branch](../checks/tracker-live-HOLD.csv) with a 12.6 to 16 V step, 20 µs ramp, 0.70 A display and 120 µF remote load reaches 5.076 A F101 and 1.338 A F1101. The simple integrator produces 0.605 A once and 4.825 A when repeated. A diode reset still reaches 1.584 A. Both later alternatives pass current in the 60 repeated cases each. Worst waveform deficits still reach 39.42 and 0.87 mV respectively. Both miss current under component spread, faster excitation and remote load challenges.
* [Cold stages](../checks/tracker-cold-HOLD.csv) expose an input common-mode deficit exceeding 5 V on the early circuit, then 222 mV with shunt alone. A loaded immediate start can exceed the source allowance even with the revised networks. [Keyed tests](../checks/tracker-key-HOLD.csv) retain abuse as well as ordinary starts. [Static loading](../checks/tracker-DC-HOLD.csv) still includes negative RMS margin at high duty, high demand or reduced efficiency. A reduction in peak current during one pulse cannot replace the duty test.
* [A second source family](disturbance.py) reuses the independently defined [case excitation](../case/source.py). In the [106 rows](../checks/tracker-disturbance-HOLD.csv), even 12.6 to 12.2 V and back over 20 µs edges with 2 ms dwell drives 1.028 A F101, 1.001 A F1101 and 1.954 A combined with a local positive slew of only 0.01262 V/µs. At 0.25 V amplitude and 10 kHz the branches can reach 0.918 and 0.897 A. [Readback](../checks/tracker-disturbance-HOLD.json) retains 18 current failures in 30 native cases and five tamper controls. Each redesigned stage clears 38 cases, including its added spread cases. The other failures above still apply.

## Separate current limits after the fuses

[The second experiment](limit_model.py) places separate 671 and 819 mA current limits on the protected paths. Preserve all upstream charging and both directions of displacement current. Each added pass element has a one-way resistive characteristic with saturation, 300 pF feedthrough and a 12 kΩ burden. Trial leads, capacitance ahead of the limit, response time and on-resistance vary independently. Positive overdrive can pass through a first-order high-pass path. This tests finite response without assuming an IC macro-model or asserting that negative excursions are safe.

* [Static feasibility](../checks/limiter-static-HOLD.csv) accounts for ±0.52% programming resistance in the nonzero spread tests. At 700 mA continuous demand and ±10% current error, a nominal setting must be at least 781.82 mA for load and at most 804.88 mA for the peak. 819 mA loses 15.61 mA. At ±15% the bounds reverse to ≥827.81 mA and ≤769.89 mA. At 750 mA sustained, even a perfect series element consumes 10 mA beyond the hot RMS limit after the allowance. Added capacitance cannot correct indefinite excess average current.
* [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=7) data at 1, 1.5 and 2.23 A do not warrant ±5% at these two settings. The 100 mA line has ±15%. Keep the 1 V test condition. The typical 250 ns fast-trip response is associated with a much higher threshold than ordinary limiting. The [LTC4363](https://www.analog.com/media/en/technical-documentation/data-sheets/4363fb.pdf#page=4) alternative needs external sensing, a MOSFET with permitted linear operation, transient control and a new protection design. No response guarantee is borrowed from either device.
* [Waveshare 28141](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B) lists 450 mA at 5 V. A 2.25 W sensitivity at 80% conversion and 20.1 µF, motivated by C1 and C2 on the [module schematic](https://files.waveshare.com/wiki/ESP32-S3-Touch-LCD-4.3B/ESP32-S3-Touch-LCD-4.3B-Sch.pdf), retains a 1.03557 A main peak even on the smaller 12.2 V event. The fitted display version, input charge, full brightness, touch, communications and minimum conversion efficiency are unconfirmed. Preserve the 700/750 mA and 120/470 µF tests.

[All 102 runs](../checks/limiter-HOLD.csv) · [replay, refinement and nine negative tests](limiter.py) · [counts](../checks/limiter-HOLD.json)

| 12.6 → 16 → 12.6 V, 20 µs edges, 700 mA, 120 µF | Main peak A | Remote peak A | Simultaneous peak A |
|---|---:|---:|---:|
| Fitted | 5.07603 | 1.33795 | 6.38903 |
| Instantaneous trial | .67574 | .82337 | 1.49910 |
| Same with .25 µs time constant | .99558 | 1.06669 | 1.99613 |

All 14 native comparisons miss at least one current bound. Even instantaneous saturation has two remote RMS failures and two further U121 slew failures. The .25 µs response misses current in eight of 14. Another 30 of 60 trials miss, including parasitic, programming, bandwidth and step-size challenges. The largest observed peak difference in the selected finer pairs is 26.08 µA. Several cycles retain more than 1 mV of voltage displacement, so the final period cannot be presumed stationary. None of these alternatives is qualified for installation.

## Regulated display feed

Would a step-down stage relieve F1101 while still supplying 750 mA to the remote load? The [59 trials](../checks/feed-option-HOLD.csv) give a qualified answer. The initial branch current falls below the hot limit in every trial. Neither branch is protected against all the subsequent peaks. **Do not fit this alternative.**

[Model](feed_trial.py) · [Sweep and 15 fault injections](feed_check.py) · [Counts and refinement](../checks/feed-option-HOLD.json)

Keep both inlet paths live. Apply the [source event](../case/source.py) from 12.6 V to 12.2 or 16 V with 20 µs edges and 2 ms dwell at each level. Model a nominal 7.8 V, 1 A stage after U1101 and before the cable. Allow 0.40 V dropout, 60 mΩ output slope, 40 mΩ and 10 nH input path, 1 mA overhead, 22 µF local output and 1–4.7 µF input. Vary efficiency from 80 to 90%, remote load from 700 to 750 mA and box storage from 120 to 470 µF. [Waveshare 28141](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B) provides the 7 V input floor. The [LM5164-Q1](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf#page=6) gives a size and power class for comparison. Its 1.25 A minimum high-side peak threshold does not implement the hypothetical 1 A ceiling. There is no supplier guarantee for this conversion, bandwidth or heat estimate.

| Full harness, hot path, 16 V event, 750 mA and 470 µF | F101 peak A | F1101 peak A | Simultaneous peak A |
|---|---:|---:|---:|
| Converter alone | 5.09309 | 1.21473 | 6.26641 |
| Main clamp only at 650 mA | 0.65230 | 1.32178 | 1.97362 |
| Instantaneous main and 745 mA display limits | 0.65472 | 0.74936 | 1.40408 |
| Both, 50 ns response constant | 0.75624 | 0.83673 | 1.59285 |
| Both, 100 ns | 0.81989 | 0.88098 | 1.70065 |
| Both, 250 ns | 0.97726 | 0.96616 | 1.94324 |

These are direct fuse measurements in the numerical model. They include capacitive bypass. The 50 ns result leaves 33.76 mA and 53.27 mA on the branches, with 3.009 mV of cycle displacement. At 100 ns F101 is already 29.89 mA over. The added conversion loss at 85% is about 1.039 W plus 12.7 mW in the feed resistance. The largest conversion loss is 1.4672 W. None of the 12 tests with 250 ns response, 120 µF and varying load and efficiency cleared the current checks. Even instant limiting failed the local slew criterion on two paths. At 100 µH both the instantaneous and delayed pairs lose input headroom. The instantaneous pair ends the interval with the display 324.33 mV lower. Never extrapolate the apparent fuse clearance to a steady repeating cycle.

Three cases needed a second estimate for the full nonlinear DC solution. The simulation starts without forced capacitor values or a bypassed operating-point solve. The test requires a running initial voltage and checks the actual load and inlet currents, operating point, supply charge, output charge and independent [14 comparisons](../case/score.py). All 59 keep the separate capacitor charge errors below 0.000175 µC. Five 6.25 ns refinements shift the largest simultaneous peak by at most 21.38 µA. Switching ripple, startup, short-circuit SOA, compensation, duty-dependent heat, cable behavior and emissions would still need separate evidence.

## Next decision

Retain the native path as a failed stress control. Capture a bounded source impedance, both fuse waveforms and I²t, local VIN and EN, and display demand including remote capacitance and brownout behavior. Include warm restarts, repeated dips and ripple. Prove switch SOA, fuse derating, reference start, thermal coupling and emissions on any new circuit. Repeat the full coupled recovery, power, native and factory evidence on the implemented design before considering an article. Neither excess current nor uncertainty is waived by the availability of a measurement plan.

## Independent A01 branch-current audit

[Raw current reader](fuse_trace.py) · [Oracle and SPICE replay](fuse_test.py) · [42 channel comparisons](../checks/fuse-traces-HOLD.csv) · [Summary and faults](../checks/fuse-integrals-HOLD.json) · [Station review](../operator/fuse_sweep.py)

F1.3 supplies F101.1 and F1101.1. TP101.1 is the only other RAW_12V landing. Keep the display current at the remote end distinct from F1101 input current. For a simultaneous original CSV export use the exact header `t_ns,F1_ua,F101_ua,F1101_ua`, strictly increasing integer times and signed integer currents, positive toward the two branches. Retain the full scope acquisition and calibrated metadata with the phase. If the instrument emits another native format, preserve it and establish a reviewed export chain. An edited CSV cannot stand in for its sealed scope.

For a future authorized capture, run the read-only command below from E920. Substitute the two full digest filenames under the same absolute A01 escrow and each complete hot-cycle interval in ns. The current audit checks the scope, index and owner record. The staged station still has to verify unit identity, timing, calibration, load, coverage, temperature, fuse pulse budget and review of the original traces.

```sh
python3 -B design/fuse_trace.py "$INDEX_JSON" "$CURRENT_SCOPE" \
    --cycle "$START_NS" "$END_NS" --pulse F1101 "$PULSE_FIRST_NS" "$PULSE_LAST_NS"
```

Within each linear segment, exact squared-current area is Δt × (a² + ab + b²)/3. The moving 100 ms maximum can occur between waveform samples. Check every original and translated knot and both interior root families where the leaving and arriving currents are equal or opposites. Preserve the reconstructed signed balance, absolute peaks, ripple, whole-window and nominated-cycle RMS, rolling RMS and A²·ns integral. Enforce unrounded whole and selected cycle limits, including at least 10 mA error. The rolling comparison with the hot limit is a diagnostic. Preserve the actual pulse or train limit separately. Inspect the unresolved bandwidth, clock alignment, peak coverage, analog error and repetition interval. No linear interpolation can recover unsampled current peaks.

For each complete cycle, leave a full endpoint uncertainty band before and after the selected interval. Require both bands to be disjoint and fully captured. Let L be the hot RMS ceiling minus the current uncertainty. Evaluate the primitive of i² − L² at each endpoint of both bands, their internal samples and crossings of ±L. The largest end value minus the smallest start value must be nonpositive. This tests independent start and end movement without rounding. A test with 52.0–55.9 ms selected reports 739.919 mA nominal. At +200 µs on both markers it reaches 740.252 mA. The 740 mA raw limit rejects it. A common trigger offset is one possible member of the larger uncertainty set.

Repeat the pulse option with the limiting train on each channel. Check the exact nominal I²t against the stored pulse, integrate (|i| + error)² across the widest possible interval, splitting at sign changes, and require the recorded pulse plus its stated uncertainty to cover that result within the derated limit. This independent audit covers the intervals identified by the operator. It cannot establish that they included every relevant event. Use the continuous capture, bandwidth record and fuse curve to select intervals and qualify omitted high-frequency energy. Keep the aggregate and each fuse on a common clock.

The 160 exact comparison traces include 74 interior maxima. Another 96 checks each against independent Simpson integrations of signed ramps cover timing and pulse energy, including 66 interior endpoint witnesses. The 55 refusals include duplicate, missing, cross-owned and altered records, signed imbalance and marginal failures that disappear in rounded RMS. Fourteen long solver histories check all three currents. Reducing the time step from 1 to 0.25 µs changed the selected peak, total RMS and rolling RMS results by at most 1 µA. These are comparisons to the input model and have no supplier or bench status.

| F1101 test with 470 µF | Peak reserve | 112.02 ms RMS reserve | Final 36 ms cycle reserve | Rolling vs hot |
|---|---:|---:|---:|---:|
| Full, hot, 0.70 A fixed | +82.820 mA | +34.409 mA | +32.577 mA | +23.537 mA |
| Full, hot, synchronized | +32.824 mA | +9.713 mA | +7.041 mA | −3.669 mA |
| Full, hot, warm | +32.935 mA | +2.537 mA | **−0.380 mA** | −7.393 mA |
| Fast, delayed response, 0.75 A fixed | +33.227 mA | **−15.198 mA** | **−17.017 mA** | −25.833 mA |

The 42 comparisons contain three whole-record and seven final-cycle misses, all on F1101. Eleven rolling windows cross the hot diagnostic. Require a synchronized display input profile, actual cable impedance, installed fuse curve and derating, transient energy and the loaded thermal cycle. An acceptable steady total cannot cover a failed repeated interval.
