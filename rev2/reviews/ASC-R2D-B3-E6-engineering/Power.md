# B3-E6 power review

**The E5 electrical regression is resolved in the issued model. Hardware qualification remains open.** Use [the case join](review/case-comparison.csv) to find each original failure by suite, CSV line including header, and corner. See the [register](Findings.md) and [pilot protocol](First-article.md) for physical checks.

## What changed

The [P02 failure](history/E5.csv) persisted after fixing a spurious inductor-current update at zero current. The old network failed 4,734 required stimuli. [Trial one](history/proposal.csv) missed 972, and the [first offset trial](history/offset-full.csv) missed 512. We retained the corrected zero-current update throughout the final design. The [last trial](history/offset-low.csv) and [replay using exported KiCad values and connections](results/fullE6.csv) match on every shared field. All 13,632 required stimuli pass and all 32 hard-connected bank controls fail. No stimulus was reclassified.

[Sheet 4](cam/drawings/schematic.pdf) and the [layout comparison](review/Changes.pdf) show the new feedback path. U122 places its 4.096 V cathode-to-anode reference between the output and R122. R123 returns FB to the output. R137 biases the anode to ground. With the reference regulating and negligible FB current the DC relation is Vout = Vfb + Vz × R123 / (R122 + R123). At 1.2 V that gives about 4.978 V before ripple injection. R122 is 1.33 kΩ and R123 is 15.8 kΩ. R137 is 120 Ω. R121 sets the on-time. R124, C125 and C126 shape the ripple. The [native model contract](power/model-contract.json) checks the exact component identities, values, footprints and pin assignments against XML and BOM.

The two output ceramics are each 33 µF. Each polymer branch uses 220 µF and a 33 mΩ series resistor. The issued equal-branch model uses 160 or 264 µF per can, 40 or 120 mΩ total per leg and 15 or 100 nH. Ceramic retention varies with the input corner. The 40 mΩ leg is a low-loss sensitivity below the single-route hot copper estimate with the fitted resistor. [Unequal branches](results/asymmetric.csv) use separate RLC state variables and ±2.25% on R137. All 448 trials passed, including exchanged branches. Actual AC impedance with shared return current requires measurement.

## Numerical acceptance

| Check | Observed result |
|---|---|
| [Issued cases](evidence/power.json) | 4.917856–5.090125 V guarded. Cold-start peak at most 5.065957 V. |
| Switching measurements | Minimum settled CCM feedback ripple 16.653 mV. Shortest period 1,275 ns. Minimum five pre-load starts. |
| [Phase and step](review/shift-low.csv) | 944 runs, including 544 on timing line 238 with 80 and 120 mΩ per leg. |
| [Longer phase sweep](review/extended.csv) | 1,100 runs from 0 through 6 µs on 18 selected cases. 4.917355–5.095393 V guarded. |
| [Refinement](review/refined.csv) | Timing 238 fast and UVLO 197 hot at 39.0625 and 19.53125 ps. See [extrema by solver and step](review/solver-summary.csv). |
| [Capture analyzer](results/dense.csv) | Eight model and waveform verdicts agree. The two E5 negative waveforms in power/witness-* still fail frequency. |

The simultaneous rail checks include pre-load and regulated extrema and reserve 0.5 mV on each rail boundary. Allow 0.5 mV per FB endpoint and twice the sum of integration step and 0.5 ns per measured interval. Require 4.90–5.10 V, ≥12 mV ripple, ≥1 µs period and 50 ns–10 µs on-time. The [analyzer](power/fa26.py) needs the actual instrument uncertainty at FA26. The two integration schemes share the device equations. A step change can shift the switching phase and move an individual crest. Use the envelope across all runs, including coarser steps. The upper allowance left by the extended sweep is only 4.607 mV. There is no measured bound on model error. Neither a pointwise convergence claim nor a field reliability probability follows from these tests.

The [TI LM4030 data](https://www.ti.com/lit/ds/symlink/lm4030.pdf) give the A-grade initial tolerance, temperature coefficient and minimum current. The model uses ±16 mV for the reference, ±0.0725% for each divider resistor, 0.275 Ω assumed incremental shunt resistance and the issued start-delay corners. Steady shunt current in the required runs was 6.54–7.72 mA. Check the dynamic impedance, delay, self-heating, aging, bias and capacitor response with the actual parts.

## Current and heat

The [cutoff summary](review/limiting.csv) separates peak current limiting from steady rail acceptance. 4,152 required rows contain at least one modeled current cutoff after 5.85 ms. Main 1866 hot has 6,567. The controller can limit pulses and still maintain voltage. The CCM test uses runs of at least three cycles above the 10 mA floor. Short intervals are counted separately in the dense replay. The maximum whole-run inductor peak was 1.880 A and the maximum loaded RMS was 1.088 A. These are winding currents. The 0.99 A external case plus approximately 8 mA of bias is close to the 1 A continuous rating. Verify regulator current, inductor heating and load headroom before adding accessories.

The [TI LM5164-Q1 data](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf) give a reference 43.4 °C/W junction-to-ambient metric and 150 °C junction ceiling. The [thermal sensitivity](review/thermal.csv) estimates conduction from triangular current ripple, switch duty and resistance, with 0–200 mW additional dissipation. It gives upper trial temperatures of 115.85 °C at 60 °C ambient and 140.85 °C at 85 °C. Nine hypothetical 105 °C cases exceed 150 °C. This is a design warning. The package metric is board-dependent and does not qualify a mounting zone.

Use [the derating table](review/derating.csv) for fixture planning. For the 125 °C engineering target at 43.4 °C/W, the worst trial permits about 0.80 A external at 85 °C, or 0.46 A at 105 °C. For 0.99 A at 85 °C the same 1.287 W loss would require about 31 °C/W or better. Verify the populated enclosure and actual loss at FA20. If that operating point is required and the margin is inadequate, reduce the load, improve the thermal path or qualify a larger regulator. No firmware derating or measured operating envelope is claimed.

## Battery input

The [120 front-end cases](review/input.csv), [24 recoveries](results/restart47.csv), [146 band checks](results/band47.csv), [84 crossings](results/cross47.csv), [25 descending cases](results/fall47.csv) and [138 fitted startup checks](results/startup.csv) pass. With the former 10 nF C102, 12 of 48 comparison cases failed. E6 keeps 4.7 nF. The average-load deck uses a 680 µF reservoir setting with additional 200, 337 and 400 µF startup sensitivities. It represents the upstream protection and load approximately. The detailed switching runs use 8–16 V at the modeled source. Neither study proves continuous operation at a 7 V battery. Verify interruption and durable log recovery with the H2 loom and real firmware.

