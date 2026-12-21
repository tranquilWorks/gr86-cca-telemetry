# Input protection experiments · HOLD

The [native board](../cad/GR86_Rev1.kicad_pcb) keeps D103, Q1103 and the two branch filters. The alternatives below are numerical experiments only. None is in the placement file. A local U121 operating point, a good EN trace or a slow F1 edge cannot establish that either fuse waveform is acceptable. Test all three currents on the same timebase, both polarities, the actual display and repeated events.

## Why an input regulator was screened

[The static comparison](../checks/prereg-summary-HOLD.csv) evaluates a pass element immediately following D103. [The calculation](prereg.py) uses extracted resistance on each side, whole-path display debit, the high-voltage constant-power root and the lower limit set jointly by 10 V local VIN and the F101 RMS allocation. It checks a high programming error for dropout independently of a low error for current. There are [1,728 evaluations](../checks/prereg-HOLD.csv). The guard already in the load allocation is counted once. No resistor, transient or assembly benefit is assumed.

At 12 V with 0.75 V D101, 1.65× foil resistance, 870.696 mA at the upper 5 V rail bound, 80% efficiency and 100 mA RMS ripple even at zero peak duty, an ideal regulator has just 789.20 mV of steady adjustment window. Using all of it still requires dissipating at least 2.12 W in the 16 V screen. A negative width rules out that screen. A positive width only permits further study.

| Device and source | Evidence used | Remaining steady window at this point |
|---|---|---:|
| [LT3065](https://www.analog.com/en/products/lt3065.html) | 500 mA rating, ideal accuracy and dropout | Already 49.42 mA short at the highest feasible local rail |
| [LM2941](https://www.ti.com/lit/ds/symlink/lm2941.pdf) | 1.275 V reference ±64 mV, 1 V dropout screen | −1240.46 mV |
| [LT3081](https://www.analog.com/media/en/technical-documentation/data-sheets/3081fc.pdf) | SET 48.75–51.25 µA, 1.5 V dropout screen | −1239.35 mV |
| [LT3086](https://www.analog.com/media/en/technical-documentation/data-sheets/lt3086.pdf) | 392–408 mV and 49–51 µA bounds, ±2% screen, 425 mV differential, zero added current | −56.70 mV |

Even interpolating LT3086 dropout to 292 mV between 235 mV at 0.5 A and 425 mV at 1.5 A gives +77.10 mV steady and −33.63 mV simultaneous at zero burden. Add just 4.5 mA and steady becomes −5.25 mV. 4.5 mA typical and 9 mA maximum at 0.5 A, interpolation to 20.1 mA and the 1.5 A endpoint are sensitivities. Interpolation cannot guarantee the 0.8 A point. These screens preclude selecting these parts on nominal dropout.

## Independently slew-controlled branches

[Tracker decks](tracker_model.py) put a P-channel stage between D103 and C103 and a separate one between Q1103 and C1102. The common source, harness, fuse, protection, filters, keyed event, display and initial operating point remain loaded. A second pass solves the circuit from a DC estimate without forcing a startup state. A disconnected stage on either branch would miss an overload on the other. The [registry and verifier](tracker.py) retain earlier failed topologies alongside improved ones.

* [Renesas NP15P06SLG](https://www.renesas.com/en/document/dst/np15p06slg-datasheet?r=499286) sets the scale for a 60 V P-channel device. The gate threshold range is −1 to −2.5 V. The typical 1100/150/100 pF input, output and reverse transfer values and 95 mΩ maximum at −4.5 V, −7.5 A anchor a stress model. The level-one curves, fixed capacitors, series resistance and parameter spreads are approximations. The model cannot certify SOA, reverse recovery or transient thermal impedance.
* [TLV9061-Q1](https://www.ti.com/lit/ds/symlink/tlv9061-q1.pdf) supplies representative 10 MHz, 6.5 V/µs and 1.8–5.5 V operating figures. Check input range at **each** amplifier pin relative to its floating supply, including before regulation. The models have idealized shutdown below 2 V and simplified startup, rail limiting, gate charge and local shunt. A production path would need an actual disable circuit, absolute ratings, UVLO, compensation, quiescent budget and hot behavior.
* A proportional/integral gate loop limits charging. A reset path removes the integrated error after negative excursions. The repeated pulse exposes windup hidden by an isolated pulse. The transistor reset, attenuated sense, floating reference and lag networks in `trial` and `damped` are separate from the ideal reset control. Each is checked with its own DC burden.

### What failed

The numerical readback checks [738 rows](../checks/tracker-HOLD.json) and rejects four edits. Keep a signed margin for each gate. For the transient decks the 10 mA allowance leaves 0.79/0.59 A for F101 peak/RMS, 0.89/0.74 A for F1101 and 1.79 A combined peak. The F1 slew bounds remain +0.020 and −0.250 V/µs.

* [Live branch](../checks/tracker-live-HOLD.csv) with a 12.6 to 16 V step, 20 µs ramp, 0.70 A display and 120 µF remote load reaches 5.076 A F101 and 1.338 A F1101. The simple integrator produces 0.605 A once and 4.825 A when repeated. A diode reset still reaches 1.584 A. Both later alternatives pass current in the 60 repeated cases each. Worst waveform deficits still reach 39.42 and 0.87 mV respectively. Both miss current under component spread, faster excitation and remote load challenges.
* [Cold stages](../checks/tracker-cold-HOLD.csv) expose an input common-mode deficit exceeding 5 V on the early circuit, then 222 mV with shunt alone. A loaded immediate start can exceed the source allowance even with the revised networks. [Keyed tests](../checks/tracker-key-HOLD.csv) retain abuse as well as ordinary starts. [Static loading](../checks/tracker-DC-HOLD.csv) still includes negative RMS margin at high duty, high demand or reduced efficiency. A reduction in peak current during one pulse cannot replace the duty test.
* [A second source family](disturbance.py) reuses the independently defined [case excitation](../case/source.py). In the [106 rows](../checks/tracker-disturbance-HOLD.csv), even 12.6 to 12.2 V and back over 20 µs edges with 2 ms dwell drives 1.028 A F101, 1.001 A F1101 and 1.954 A combined with a local positive slew of only 0.01262 V/µs. At 0.25 V amplitude and 10 kHz the branches can reach 0.918 and 0.897 A. [Readback](../checks/tracker-disturbance-HOLD.json) retains 18 current failures in 30 native cases and five tamper controls. Each redesigned stage clears 38 cases, including its added spread cases. The other failures above still apply.

### Next decision

Retain the native path as a failed stress control. Capture a bounded source impedance, both fuse waveforms and I²t, local VIN and EN, and display demand including remote capacitance and brownout behavior. Include warm restarts, repeated dips and ripple. Prove switch SOA, fuse derating, reference start, thermal coupling and emissions on any new circuit. Repeat the full coupled recovery, power, native and factory evidence on the implemented design before considering an article. Neither excess current nor uncertainty is waived by the availability of a measurement plan.
