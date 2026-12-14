# B3-E5 | Power verification

[One-page result](Power-review.pdf) · [Schematics, pages 3 and 4](cam/drawings/schematic.pdf) · [Numerical log](evidence/verification.txt)

**P02 failed.** Restart checks use a different model. See the [switching results](#5-v-regulator).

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

**P02 failed. Withdraw the E4 numerical pass.** At zero inductor current with both switches off, the legacy solver assigned the switch node the old output voltage. It then updated output voltage before computing the inductor slope. A falling output created fictitious current, changing switch events and feedback ripple. The corrected model holds current at zero until turn-on. TI describes low-side turnoff at zero current in diode emulation in the [LM5164-Q1 data sheet, section 6.3.1](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf). The idealized model omits switch-node ringing, reverse leakage and parasitics beyond its explicit states.

[Main line 3534, hot](review/dem.csv) at 0.3125 ns, zero delay and 40 mΩ per leg gave 15.308656 mV before the fix, 6.44262946 mV with the clamp and 6.44262921 mV evaluating the inductor slope against saved output. The 13 mV simulation target includes 1 mV of allowance above 12 mV. The independent update confirms that this failure persists. It does not validate the silicon model.

### Results on the unchanged acceptance limits

[Re-scored table](results/fullCorrected.csv) · [Exact replay hashes](evidence/replay-sha256.txt) · [Scoring](power/limits.py) · [All trial values](review/trial.csv)

| Network | Required failures | Guarded rail range | Minimum ripple | Shortest period |
|---|---:|---:|---:|---:|
| R124 5.49 kΩ, C125 10 nF, C126 180 pF | 4,734 | 4.891261–5.097839 V | 5.624 mV | 925 ns |
| R124 17.4 kΩ, C125 4.7 nF, C126 330 pF | 2,242 | 4.895404–5.102739 V | 10.222 mV | 1,095 ns |

Each run covered 13,632 required cases plus 32 deliberately hard-connected negative controls. Both rejected all 32. These counts describe corner coverage. They have no statistical weighting. The replay file fullE5.csv is identical to fullCorrected.csv, so only the latter is distributed.

The [failure breakdown](evidence/power.json) counts 4,284 ripple-only failures, 145 with both ripple and rail flags, 32 rail-only flags, 72 frequency flags and [201 cases without enough pre-load pulses](review/unclassified.csv). The 201 are inconclusive under the two-start rule. Retain them as failures until a longer pre-load window is validated without omitting startup behavior. Rail scoring takes the pre-load and active extrema with 0.5 mV per side, referenced to local ground at TP122. Period and pulse checks reserve twice the integration step plus 1 ns. These allowances exclude uncharacterized component and probe errors.

### Sensitivity and next design decision
 
The [dense comparison](results/dense.csv) applies the article analyzer to synthetic CCM windows on four hot cases at two integration steps. Both [5 ns](power/witness-5.csv) and [0.625 ns](power/witness-0_625.csv) timing 205 samples are simulated failure fixtures. They carry the E5 hash and have no measured serial.

[784 solver comparisons](review/envelopes.csv) include both hot and fast row 238 unloads with 80 and 120 mΩ per branch, 17 offsets from 0–2 µs, four steps from 1.25 to 0.078125 ns and two integration schemes. All 544 row 238 cases passed. For six other witnesses with five offsets each, both methods missed 15 of 30 at the finest step. See [grouped extrema](review/solver-summary.csv). Their switching grid and control logic are shared. The finest rail and ripple extrema still change with phase and step. Do not treat the model as converged across the entire grid.

The [six search grids](review/search-summary.csv) cover 919 candidate entries, with overlap between grids. Shortlist success did not survive the full trial. The coil sweep retains the existing DCR and current limits. The available grid means preferred values only. No replacement parts have been qualified or priced. Keep the fitted design on hold.

Next, characterize the voltage at FB relative to converter ground with TP122, SW and inductor current synchronized. Include each C131/R131 and C136/R136 branch current and measured impedance versus temperature. The fast model combines two identical parallel legs and cannot resolve branch imbalance. Check whether the 40 mΩ low-end assumption is realizable given the [path estimates](review/branch-E5.csv). Preserve the issued cases independently of any fitted model. Compare a controller with specified internal ripple generation or a compensated current-mode design against the full input, load and thermal envelope if the existing injection network cannot meet limits. Re-run startup, steady load, release, phase, branch mismatch, protection, reverse feed, cold crank and first-article checks before considering release. The [protocol](First-article.md) is a qualification plan only.
