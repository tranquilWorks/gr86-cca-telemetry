# Calibration fixture sizing · engineering HOLD

Use **≤50 µV total absolute uncertainty per channel** as the starting budget for the complete setup. Enter the actual upper bound on each unit. The staged interface takes one number, so use the larger of the two inclusive bounds over the entire run. Keep the [operator limits](../operator/SEQUENCE.md#installed-calibration), pair checks, interlocks and 180 s deadline. A failed sweep, even after both verification writes, blocks the unit. This is a planning study, with no fixture, hardware measurements or purchasing approval.

## How a reproducible fit can fail on restart

The [switch replay](fit_headroom.py) runs the staged calibration code and actual host-built analog commands. The voltage, contact, ADC and meter inputs are synthetic. It varies 297 base voltages, both ADC polarities, stressed trim and contact combinations, and signed signal and reference errors. The five histories include exact readings, fixed range error, a sign reversal on restart, shared drift and extra change within a triplet. The latter two need not affect the two channels in the same direction. Keep the individual [traces](fit-response-HOLD.csv) and [group counts](fit-limits-HOLD.csv).

| Budget per reading | Accepted | Stopped before verification | Stopped after verification |
| --- | ---: | ---: | ---: |
| 50 µV | 20,196 | 0 | 0 |
| 75 µV | 20,188 | 0 | 8 |
| 100 µV | 19,632 | 0 | 564 |
| 400 µV, seven anchor bases | 140 | 0 | 336 |

Across all ten budgets, 61,601 of 63,920 runs finished, 224 stopped early and 2,095 stopped later. Each finished or aborted with the stimulus off and both contacts open. At 75 µV the full group could fit initially and subsequently fail on the within-triplet change. At 50 µV the worst initial rounded ratio debit is 753,359 ppb and the smallest observed repeated channel reserve is +104 µV. The sweep is finite and does not establish yield. Real measurement error can have histories outside these profiles.

The [thermal cross-check](fit-service-HOLD.csv) also tests whether a fit can ever satisfy each of the 2,520 field budgets. It uses the 1,500 µV floor plus twice the instrument uncertainty on **both** channels before residuals. At the sampled 50 µV debit, 1,764 budgets have enough room. Of the rest, 462 already fail without a fit debit, 208 cannot admit even 1 µV with the station floor and 86 more miss the sampled debit. A better meter cannot resolve those first two groups. Require evidence for installed drift, thermal gradients, return drop and ageing separately.

## Equipment screen

The [18 error budgets](meter-budget-HOLD.csv) illustrate what a setup must substantiate. They are examples, without a brand requirement. On the 10 V range even the 24-hour basic specification of the [Keysight 34470A, page 18](https://www.keysight.com/content/dam/keysight/en/doc/ungate/data-sheets/5991-1983.pdf#page=18) allows ±60.8 µV at 5.10 V. Automatic calibration alone does not establish 50 µV.

For comparison use the [3458A DC specifications, pages 12–15](https://www.keysight.com/content/dam/keysight/en/doc/ungate/data-sheets/5965-4971.pdf#page=12) at fixed 10 V, high impedance, autozero on, MATH NULL and the applicable warm-up, ACAL, external calibration and temperature conditions. For the 90-day example stay within one day and 1 °C of ACAL and within 5 °C of calibration. Maintain range for over four minutes. Include factory traceability, full step settling, display and command rounding. At 5.25 V the 90-day base term is 22.025 µV. Reserve a further 10.50 µV for factory traceability, 5.25 µV for a step, 0.55 µV for representation and 0.545 µV for loading. The latter assumes ≤1 kΩ source impedance, ≥10 GΩ input and ≤20 pA leakage at 25 °C. Verify or replace each assumption. The **remaining 11.130 µV** must cover all other error including aperture, cables and contacts, thermal EMF, switching, stability, calibration residuals, common mode, temperature and actual source change between meter and ADC. The standard one-year case starts 9.345 µV short before those extras. Check calibration intervals again before lot two.

## Throughput screen

The [timing replay](meter_time.py) charges virtual elapsed time on the unmodified station's monotonic deadline. It leaves the station's separate synthetic UTC path in force. A complete run includes 72 settings, 216 paired readings, a separate baseline, 239 command responses and a simulated power cycle. The [36 trials](meter-time-HOLD.csv) include 100, 10 and 1 power-line cycles, 50 and 60 Hz, sequential and concurrent reads and three interface delays. The model uses published selected reading rates, then adds 100 ms per setting, 40 ms per command, 5 s for restart and 25, 300 or 375 ms per pair. These allowances are hypotheses. Eighteen cases time out and shut down.

* At the 100 PLC basic accuracy condition, none complete. The 10 PLC concurrent case with 25 ms handling takes 113.995 s at 50 Hz and 99.493 s at 60 Hz. The sequential 50 Hz case times out after verification. Even concurrent reads fail at 50 Hz with 375 ms handling.
* Try synchronized, independently traceable high-impedance channels or a characterized dual-channel transfer fixture. The 100 PLC accuracy figure cannot be carried over to the faster mode. Prove the extra error at the chosen integration time and rate, including settling after switching, polarity reversal, the quietest and noisiest power histories and a full reboot. Verify actual wall time and independent watchdog response during blocking reads, bad replies and disconnects. Keep current, hardware cutoff, power, UTC and identity safeguards active. Do not use repeated averaging to hide a failed reading.

Reproduce from E920 with `python3 -B experiments/fit_headroom.py --simulate` and `python3 -B experiments/meter_time.py --simulate` in the [pinned environment](../VERIFICATION.md). The source calibration limits, real traceability and full installed acceptance still govern.
