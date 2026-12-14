# B3-E4 | Power verification

[One-page result](Power-review.pdf) · [Schematics, pages 3 and 4](cam/drawings/schematic.pdf) · [Numerical log](evidence/verification.txt)

See [E4 sensitivities and unresolved ripple result](Engineering.md#power-confidence) before interpreting these baseline tests.

## Restart and shutdown

R102 and R103 now form a 3.30 MΩ / 169 kΩ divider to ground. R114 and R104 independently divide the reverse-blocked feed for OV at 576 kΩ / 14.7 kΩ. R115 and R116 return the gate state to UV through two 20 MΩ resistors. A high gate sustains operation below the rising threshold, reducing cycling when the loaded harness drops voltage. At 16 V protected output, 13.1 V gate lift and 0.5 V UV, the nominal feedback load is 0.715 µA. This excludes parasitic leakage. Check the [LTC4367 electrical conditions](https://www.analog.com/media/en/technical-documentation/data-sheets/4367fb.pdf#page=3) and instrument UV with a suitably high-impedance probe. A 10 MΩ probe changes the circuit.

The [10 nF cross-check](results/cross.csv) found a delayed shutdown at 10.25 V on the descending approach. A 174 kΩ trial shifted the failing band to 9.95 and 9.975 V in a [finer sweep](results/fall174.csv). R103 remains 169 kΩ. The fitted C102 is now 4.7 nF, with R107 unchanged. In the paired [10 nF](results/start10.csv) and [4.7 nF](results/start4.7.csv) traces, the converter went off at about 201.3 and 156.2 ms. Only the latter preceded the 185–215 ms stability window. Traces are decimated for review. Verdicts use the original integration samples.

| Test | Final outcome |
|---|---|
| [Dip and recovery](results/restart47.csv) | 24 of 24, one stop and one restart |
| [Threshold and direction](results/band47.csv) | 146 of 146 |
| [Independent divider extremes](results/cross47.csv) | 84 of 84 |
| [Descending 9.85–10.45 V in 25 mV steps](results/fall47.csv) | 25 of 25 |
| [Startup current and effective output capacitance](results/startup.csv) | 54 of 54 with 4.7 nF. The 10 nF comparison failed six of 24. |

The ngspice deck uses an average load and a fitted pass transistor. It checks transitions, final regulation and recovery. It does not simulate firmware reboots. Inputs include ±0.5% divider stress, ±2.5% feedback resistance, ±10 nA UV leakage, 7.2–13.1 V gate-lift assumptions, and sensitivity runs at 20, 60 and 100 µA pull-up. The extra current settings are exploratory. Gear and trap retries and actual maximum steps are recorded. The startup comparison uses 200 and 400 µF effective output loads. The 8–100 ms startup current peak rose from 0.603 A to 0.941 A across the sampled combinations. That interval excludes the initial cable connection. Check actual input surge, Q101 stress, ignition-off behavior, cold crank and slow ramps before approval. Do not infer a guaranteed trip voltage or uninterrupted logging.

## 5 V regulator

R121 is 34.0 kΩ, R124 is 5.49 kΩ, C126 is 180 pF, R122 is 2.55 kΩ and R123 is 2.40 kΩ. C127 and C128 remain 100 µF each. Two 100 µF polymer branches now return separately through 33 mΩ resistors. C131 uses R131 and C136 uses R136. Keep both returns intact. L121 remains 15 µH.

The [earlier common-window results](reference/full-common.csv) had 335 required failures. The [first parallel trial](results/fullA.csv) still failed main row 3534 hot at 12.827 mV. The [final run](results/fullFinal.csv) uses the fitted XML and BOM with a [part and pin contract](power/model-contract.json). No acceptance thresholds changed. It passed 13,632 positive stimuli and rejected all 32 hard-connected bank controls. The rail range over regulated windows was 4.901819–5.098257 V. The shortest period was 1,045 ns and minimum CCM feedback ripple was 13.478 mV. The modeled 0.5 mV rail allowance leaves just 1.243 mV at the upper limit.

The [shared tests](power/limits.py) include pre-step and regulated windows. Limits are 4.90–5.10 V, at least three eligible cycles, 1 µs minimum period, 50 ns–10 µs on-time and 12 mV minimum FB ripple. Time guard is twice the integration step plus twice 0.5 ns. Ripple loses 1 mV to uncertainty. [Independent dense waveform reduction](results/dense.csv) agreed in all eight cases, including main 3534 and the earlier failures at timing 205 and main 2977. It uses the same modeled waveform, so agreement validates the scoring logic only.

* [Phase](results/phaseB.csv) varied load timing over 0–2 µs in 125 ns steps for 36 cases. All 612 passed. [Refinement](results/refineB.csv) tested those cases at 5, 1.25 and 0.625 ns. All 108 passed. Minimum refined ripple was 13.151 mV, just 0.151 mV over the guarded floor.
* Each issued branch uses 72.7–120 µF, 40 or 120 mΩ **total** resistance and 15 or 100 nH. For identical branches, add capacitances and halve resistance and inductance. The [split model](power/split.cpp) integrates each branch separately. [Opposite corners](results/opposite.csv) and [unequal inductance](results/length.csv) each passed 478 cases. The [57 mΩ, 30 nH trial](results/nominal.csv) and [32.37 mΩ lower-bound trial](results/minimum.csv) also passed 478 each. These are sensitivity tests. No board parasitics were extracted.
* One branch intentionally disconnected caused [15 failures](results/open.csv) in 478 cases. Assembly must verify both branches. This is a fault sensitivity, not a redundant supply.
* Peak modeled inductor current reached 1.881 A and loaded RMS reached 1.238 A. The model does not certify dissipation, diode heating, overload duration or component lifetime. The regulator and average upstream simulations are separate. Actual biased capacitance, impedance, real switching behavior, tolerance drift, and interaction with the harness still need measurement.

Use [FA24 and FA26](forms/article.csv) for hardware correlation. Treat every CSV here as simulated data.
