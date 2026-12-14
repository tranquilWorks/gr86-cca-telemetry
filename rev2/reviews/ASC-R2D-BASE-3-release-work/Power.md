# Power review | Engineering trials

## P01  /  Restart after loss of battery voltage

The routed board retains the original electrical design. In the original return case, battery at 8.260 V, loop resistance 0.25 Ω and logger load 0.99 A produced repeated converter starts. An enable edge count does not count MCU reboots. The upstream study uses a state-dependent **average** load, an approximate pass FET and a simplified gate driver. It is separate from the switching model below.

| Circuit under test | Evidence | Decision |
| --- | --- | --- |
| Change R102 to 549 kΩ and R103 to 18.2 kΩ | [24 recovery cases](evidence/recovery.csv) all clean. [Wider sweep](evidence/divider.csv) failed 49 of 262. | Reject. Repeated switching moved up the scale. |
| 604 kΩ and 16.5 kΩ with 4.7 MΩ from protected output | [262 cases](evidence/positive.csv) yielded 253 passes, 5 failures and 4 unresolved. [Recovery](evidence/recovery-positive.csv) passed 24 of 24. | Reject. U101 still cycled near 10.55–10.65 V. |
| Split UV and OV, 1 MΩ / 51.1 kΩ and 12.1 MΩ feedback from GATE | [111 of 112](evidence/gate.csv) solved cleanly. The missing 11.1 V case resolved at a smaller step in [127 follow-ups](evidence/refine.csv). [24 recoveries](evidence/recovery-gate.csv) passed. | At 12 V out and 11 V overdrive the 12.1 MΩ path draws about 1.86 µA. The data sheet characterizes gate overdrive at 0 and 1 µA load. I increased the feedback impedance. |
| Scaled gate feedback | [86 of 88](evidence/scaled.csv) passed on the first run. Two integration failures at 12 and 16 V resolved under refinement. All [146 follow-ups](evidence/check-scaled.csv) and [24 recovery profiles](evidence/recovery-scaled.csv) passed. | Prototype for independent review. No first article or production approval. |

The [separate KiCad project](prototype/GR86_Rev1.kicad_sch) and [sheet 03](prototype/P01.pdf) implement the last circuit. R102 becomes 3.32 MΩ, R103 becomes 169 kΩ and its second pin moves from OV to GND. R114 feeds OV from REV_BLOCKED_12V through 576 kΩ. R104 stays at 14.7 kΩ. R115 and R116 each contribute 20 MΩ from INPUT_GATE_DRIVE to UV in series. With the gate high this feedback lowers the turn-off point relative to the start point. At 16 V output and 13.1 V gate overdrive the nominal path draws about 0.715 µA. This calculation excludes leakage and transients. The schematic deliberately has no approved part numbers for those five parts. Its footprint choices are provisional. The netlist check permits only that one pin reassignment and the six added pins.

The [LTC4367 electrical tables](https://www.analog.com/media/en/technical-documentation/data-sheets/4367fb.pdf#page=3) inform the 20 µA pull-up, voltage and leakage sensitivity screens. These are specified at particular bias points. The study combines 7.2 or 13.1 V drive, ±10 nA or zero UV leakage, ±0.5% or nominal UV divider arms, and ±2% or nominal feedback resistance with selected input corners. This is a limited set of correlated cases. It does not sweep all independent errors. In 1 ms rising tests the last off / first on pairs were 10.775 / 10.800 V, 10.900 / 10.925 V and 11.000 / 11.025 V at the battery. The actual re-arm voltage is an open product decision. These thresholds do not define minimum protected-feed operation.

Before routing, confirm the restart range with real H2 recordings. Verify low-bias and hot gate drive, weak ignition-off discharge, UV and OV pin currents, surge and reverse stress, interrupted ignition, dwell, FET dissipation, CT slew and fail-safe behavior with each feedback resistor open or shorted. The device model simplifies the shutdown pull-down. The design depends on very high impedances. Check contamination and condensation leakage, actual resistor working voltage, coefficient, temperature range and board cleanliness. Keep the UV node short and away from switch copper. Check gate loading and post-crank recording with actual hardware. The [station](H2-station-review.zip) is bound to the routed candidate and cannot sign off a different prototype.

## P02  /  The switching decision

The [shared limits](power/limits.py) are used by the [model](power/model.py) and [FA26 capture reducer](power/fa26.py). The native component binder checks E1 values, MPNs, footprints and pin nets before numerical variants are applied. Variants are sensitivity studies. No alternate MPN is claimed by those overrides.

* Count transitions on the simulated switch node using 3 V low and 6 V high. Retain separate commanded pulse statistics. Require continuous inductor current above the 10 mA modeled uncertainty for at least three complete periods. Reset edge history at every current gap and window boundary. Pre-step, loaded, unloaded and applicable late intervals are 5.85–6, 7–8, 8.75–9 and 129–130 ms. A run with too few complete cycles is unqualified. No aggregate CCM coverage fails the screen. Capture files should contain each declared continuous interval separately, with measured thresholds and uncertainties. Review the intervening skipped and current-limited periods separately.
* Guard the 1 µs minimum period and 50 ns–10 µs observed on-time with twice the sum of step and 0.5 ns. Rail uncertainty is 0.5 mV in the model. Subtract twice the assumed 0.5 mV FB error from peak-to-peak ripple before checking 12 mV. These illustrative numerical allowances are insufficient to establish real probe uncertainty or model accuracy. Keep the approved 4.90–5.10 V limits and all original model checks. The [TI application guidance](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf#page=19) also targets 20 mV typical ripple. Passing the minimum would still require checking typical ripple, current limit and thermal derating.
* The first instrumented model checked the pre-step SW interval but started the rail check at 6 ms. Dense replay caught [a disagreement](evidence/before-window-failure.log). The final rule includes the pre-step rail. [Twelve independent dense reductions](evidence/all-windows.csv) agree on accept/reject at 5 and 0.625 ns for three sensitive cases on two populations. Phase numbers 0, 1, 2 and 3 denote the four windows above. The [load-only results](evidence/paired.csv) illustrate how pre-step trouble can disappear in a narrower check. Both archived short-period fixtures are rejected under their original thresholds and the common thresholds. See [nine host tests](evidence/fa26-host.log).

### What still fails

The [final layout sweep](evidence/full-common.csv) rejected 335 of 13,632 positive cases. Of those, 64 failed period, 111 failed rail alone and 160 failed both pre-step rail and ripple. All 32 deliberate hard-connect controls were rejected. These are constructed corners, not an estimate of field failure probability. The worst pre-step sample was about 4.869 V. The lowest post-step rail was 4.900522 V, about 22 µV above the illustrative guarded limit.

[Step refinement](evidence/convergence.csv) shows why the original timing result cannot be waived. Timing 205 hot still reached 910.94 ns at 0.3125 ns integration. Main 2977 hot still reached 4.8695 V and 5.57 mV ripple. A 36.5 kΩ R121, 4.87 kΩ R124, 160 pF C126, 2.43 kΩ R122 and 2.29 kΩ R123 trial fixed that short period, yet retained the pre-step sag. Its UVLO 1721 and timing 254 verdicts vary with integration step. Do not approve on a favorable phase.

The original-window results are archived to show iteration. [Layout](evidence/full-layout.csv) had 224 positive failures. [35.7 kΩ R121](evidence/full1.csv) still had 97, and the [five-part trial](evidence/full2.csv) still had 36. They lack the final pre-step guard. Other screens varied L121 with winding-specific DCR and ratings from the [Bourns SRP1265A table](https://www.bourns.com/docs/Product-Datasheets/SRP1265A.pdf), effective ceramic bank, C131 and ripple injection. In the CSV files cb is C126 in pF, bank is C127 plus C128 in nominal µF, poly is C131 in µF, rt and rb are R122 and R123 in Ω. Current-limit events are retained. The model approximates switching losses, pulse clipping and delay. It does not establish loop stability, actual thermal rise or the installed load sequence.


### Final component search and load timing

I screened [720 combinations](evidence/search.csv) against 458 failure-prone cases. The search stops at the first failure of each combination. It used five R121 values, six R124 values, four C126 values, three feedback pairs and two polymer values. L121 stayed at 15 µH and the ceramic bank at 200 µF nominal. This is a finite search over nominal values with the inherited spread assumptions. The additional 220 and 270 µF options retain the stress factors for the C131 branch. They do not represent measured capacitors.

Four combinations cleared that screen. [Additional cases](evidence/holdout.csv) rejected all four. The voltage below is the observed extremum before subtracting the uncertainty allowance.

| Trial | R121 / R124 kΩ | C126 pF | R122 / R123 kΩ | C131 µF | One disqualifying case |
| --- | --- | ---: | --- | ---: | --- |
| S1 | 34.8 / 5.11 | 150 | 2.80 / 2.64 | 220 | UVLO 1940 fast, 5.100001 V |
| S2 | 35.7 / 5.62 | 160 | 2.80 / 2.64 | 220 | UVLO 737 hot, 4.899153 V |
| S3 | 35.7 / 5.62 | 180 | 2.43 / 2.29 | 220 | UVLO 2002 fast, 5.100817 V |
| S4 | 36.5 / 5.62 | 200 | 2.43 / 2.29 | 220 | Timing 231 hot, 5.102097 V |

A [complete S1 run](evidence/full-challenge.csv) retained 11 positive rail failures. Do not interpret microvolt differences in the table as physical accuracy. Small margins and integration-step dependence are sufficient reasons to withhold acceptance.

I also moved the applied and released load edges by 0 to 2 µs in 125 ns increments while retaining the measurement windows. [Phase results](evidence/phase.csv) contain 136 runs per population at 5 ns plus five targeted refinements per population at 0.625 ns. Some refinements revisit the same case for different extrema. The layout failed 50 of those first 136 runs. UVLO 736 hot reached 4.899635 V at +2 µs. S1 through S4 respectively failed 1, 7, 0 and 3 of the 136 runs. S3 still fails the independent UVLO case. This phase sample does not cover every possible waveform.

**Engineering decision** — keep the exact fitted population on hold. Separately characterize C127/C128 biased capacitance, C131 ESR/ESL, soft-start and real load onset. Correlate current-limit pulse clipping and actual SW/FB against TI and physical FA26 traces. The next design experiment should independently control the high-current load turn-on and give the converter more peak-current margin. Recheck cold startup and full rated load, feed dips, shutdown, recovery, sense offsets and heat across the full input range. Do not redefine the pre-step window or scale back the 0.99 A test to obtain a pass.
