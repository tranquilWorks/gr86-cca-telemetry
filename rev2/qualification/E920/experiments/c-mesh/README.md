# U151 with the 4.7 µF local trim and two 3.3 µF host sites

**Engineering hold.** This study uses [the 514-site alternative](../c_native.py) whose normalized board hash begins `13c36c864015b5f8`. It keeps the 256 timing, charge, effective-capacitance, isolation and voltage limits. The [input manifest](record-HOLD.csv) identifies the controls, controller and geometry.

* Local C155–157 and C179–183 use eight C1210C106J3RACAUTO units rated 10 µF, 25 V and ±5%. C185 uses C0805C475J4RACAUTO rated 4.7 µF, 16 V and ±5%.
* C201, C204 and C213–215 use five of the 10 µF units. C801 and C216 each use C1210C335K5RACAUTO rated 3.3 µF, 50 V and ±10%. C801 is adjacent to the load switch. The distinct C216 terminal delivers current through the remote copper.
* C803 and C817 use two of the 10 µF units. Preserve the media, leakage and prebias limits. Keep C806 in maximum switched charge and exclude its diode-fed voltage from falling-socket support.

## Storage

The [3.5 V screen](floors-HOLD.csv) covers the 49-temperature grid, the 100 kHz sample and the minimum from 100 Hz to 1 MHz. The [10 µF response](../k-model-HOLD.csv), [3.3 µF response](../b-model-HOLD.csv) and [4.7 µF response](../c-model-HOLD.csv) receive the stated lower tolerance and an extra low-AC-amplitude allowance. Each joint case uses a single temperature. Separate rows take the minimum for each part independently. For the smaller bypass allowances retain 0.80 × 0.85 × 0.60 before age. Ten years after a 48-hour reference with an assumed 3% loss per decade leaves 0.902153 of the initial value.

| Method and retention | 10 µF unit | C185 | C801 or C216 | Local | Host | Socket |
|---|---:|---:|---:|---:|---:|---:|
| Independent minima, 0.902153 | 6.87428 | 2.49184 | 2.17282 | 57.52292 | 41.07276 | 13.78538 |
| Independent minima, 0.85 | 6.47688 | 2.34779 | 2.04721 | 54.19754 | 38.69836 | 12.98845 |
| Independent minima, 0.70 | 5.33390 | 1.93347 | 1.68594 | 44.63327 | 31.86923 | 10.69637 |
| Multiplicative, 0.85 | 6.35258 | 2.22519 | 2.06088 | 53.08049 | 38.10418 | 12.73984 |
| X7R temperature minimum, 0.85 | 5.90181 | 2.15516 | 1.87898 | 49.40429 | 35.48652 | 11.83829 |

All capacitances are in µF. The multiplicative control takes the lowest zero-bias 25 °C response through 100 kHz and multiplies it by the separate temperature, DC and small-signal response factors, tolerance and age. The last control substitutes 0.85 for the temperature factor while retaining the 0.85 age factor. The two methods are alternative models. Applying that temperature penalty to an already temperature-dependent joint value would count the same effect twice.

The multiplicative control leaves **80.49 nF local, 104.18 nF host and 739.84 nF socket**. The common-retention threshold is 0.848711. If the 10 µF parts all lose another 10.07 nF each with other sites unchanged, the local allocation fails. The independent minima can pass at 0.834661 retention, yet the 0.70 and lower temperature-rating tests show why unconditional coverage cannot be inferred. Measure all three assembled groups independently, subtract uncertainty, and require at least 53, 38 and 12 µF throughout operation. Include bias, temperature, ripple and frequency, mounting, reflow, rest time and end-of-life drift.

The upper unconnected charge uses 132.288 µF local and 101.620 µF host, totaling 233.908 µF. This includes the 1.56 maximum multiplier, 11.872 µF other storage and 1.608 µF of additional pressure. At 3.46 V it yields 809.32168 µC. The largest [endpoint integral](charges-HOLD.csv) at positive initial tolerances is 563.946 µC. Keep the larger requirement. The separate direct socket allocation reaches 31.668 µF. The 34.788 and 54.632 µF stresses remain.

## Model

The [shared solver](../b-mesh/verify.py) reads this directory's [population](population.py) and its independent extracted conductors. It uses the [18-branch equations](../b-mesh/basis.py) with C185 on the local node and distinct host and socket electrodes. Keep the same 0.040 and 0.050 mm positive meshes at the source and socket, 0.050 mm distributed host mesh, 0.080 mm selected host checks, 0.100 mm common ground and the supplementary return meshes. The 45 return electrodes and four interior probes include processor, gate, comparator and supervisor returns. The [method](../ten-mesh/README.md) describes the known limitations of the sheet and branch approximations.

The frequency response uses interpolated log ESR and shifted inverse apparent capacitance. The switched solver retains 0.85 nH per 10 µF unit, 0.661 nH at C801 and C216 and 0.52192 nH at C185 from the [main](../k-esl-HOLD.csv) and [trim](../c-esl-HOLD.csv) passive networks. The time-domain approximation refers the ESR to 560 kHz, with 100 kHz, 50 kHz and 10 kHz checks and explicit mounting sensitivities. The principal lower case uses 6.47, 2.34 and 2.04 µF for the 10 µF, local trim and each smaller host site respectively. The model also stresses the exact 53, 38 and 12 µF group limits and the separate multiplicative combination.

The [unequal assignments](site-steps-HOLD.csv) hold total host storage constant while shifting charge between C801 and C216. They reduce each to 0.50, 1.00 and 2.00 µF in turn, then stress either site independently at the upper 5.148 µF. A further case reduces C185 to 0.50 µF with the difference shared across the eight local 1210s. The [continuous feed calculation](site-feed-HOLD.csv) uses V11960 at 1.01× demand step, a 90 ns release, 125 or 206.5 mΩ and four socket charges, including the full 31.668 µF. Retain the separate 244 mA, 50 mV and 300 mV checks as described for the [16-port branch](../k-mesh/README.md#a-disconnected-socket-and-its-prior-load).

The [DC screen](endpoints-HOLD.csv) debits 5 mV from the margin over 3.11605 V. At 718.3 mA distributed across the host, R814.1 retains 3.20407 mV compared with 2.47768 mV on issue 256. The smallest accepted assignment puts the current at C801 and leaves 2.91681 mV there. Applying the full demand at the R814.1 pickup instead misses by 9.04582 mV. The [feedback comparison](kelvin-HOLD.csv) retains 0.26372 mV with 1.99534 mV remaining on the common reference at or below 720 mA. The [processor return](processor-grounds-HOLD.csv) varies by up to 1.20695 mV across the selected grounds.

The [5,044 loop cases](spectral-HOLD.csv) clear their voltage-loop criteria. The lower 6.47, 2.34 and 2.04 µF unit assignments leave 7.954° and 2.055 dB of phase and gain spare respectively. With lower loss these fall to 6.892° and 1.791 dB. The exact 53, 38 and 12 µF floor control retains 7.373° and 1.944 dB. The maximum-charge case retains 25.385° and 8.164 dB. At 0.70 retention the loop retains 2.506° and 1.006 dB while all three storage tests fail.

## Socket recharge and interruption

The [240 connected intervals](feed-HOLD.csv) use 183.67 mA socket demand at host release. Charging the socket adds current as host voltage recovers. The 8 µF fixture reaches 49.81235 mV and 236.929 mA. This leaves 93.82 µV per endpoint against the 50 mV budget if the only source of error is symmetric voltage measurement. The paired 8.16 µF trial reaches 49.73436 mV and 236.553 mA at 99% step and 110 ns. Its fixed pairing does not cover the opposite step at that charge. At 12 µF the current rises to 252.164 mA. At the modeled 12.97468 µF and crossed losses, the peak reaches 256.056 mA and 53.786 mV. At 34.788 µF the added-charge stress reaches 299.596 mA and 62.844 mV. Keep the 244 mA peak limit and 50 mV precondition on the installed assembly.

The [344,520 forced cuts](opening-HOLD.csv) use the −5 mV U804B crossing as the origin. The limiting stepped 8 µF fixture leaves **3.07612 mV below 300 mV**, or 1.07612 mV after the diagnostic 2 mV guard. The earliest 298 mV and 300 mV crossings are 827.722 and 879.280 ns. Additional input differential error must remain within 212.969 µV at 800 ns. An independent 820 ns pressure would leave only 59.319 µV. Retain 800 ns including timing uncertainty. All 1,260 original 8.00 and 8.16 µF groups meet these paired tests. The 12.97468 µF group retains 15.429 mV after the cut. Both it and the 31.668 µF group fail the precondition in every set of stepped offsets, while all 480 corresponding static groups pass. Measure the connected interval independently.

## Discharge and reset

The [36 path checks](bleed-paths-HOLD.csv) show C812.1 at 164.684 mΩ instead of the intended 20 mΩ. The [split calculation](bleed-logic-HOLD.csv) gives its 0.156 µF upper allowance a dedicated 200 mΩ path. With the other paths extracted, 1.608 µF extra and an opening switch, logic at 4.2 ms reaches 58.317, 61.042 and 80.081 mV at 31.668, 34.788 and 54.632 µF. The allowed further loss is 229.238 mΩ at the last point. With 200 mΩ extra, logic reaches 97.341 mV.

The same 200 mΩ shunt increase gives 103.213 mV with fixed branch limits or 105.886 mV on the alternative single 200 mΩ socket return. The [retained-drive study](bleed-support-HOLD.csv) gives the extracted split case a 39.947 mV Y reserve and 4.524 mV source reserve. The single 200 mΩ socket case misses the latter by 5.865 mV. Preserve those adverse cases. Require real branch resistances and movement, the independent 2.738 V retained model floor, gate-to-source voltage through 4.2 ms and prior-charge confirmation before restart.

The [116 launch trials](starts-HOLD.csv) retain the 254.3 mA startup burden. The 96 starting at 100 mV cover the two controller signs, 4.55 and 5.10 V, 570 and 1,090 kHz and 9.4 or 10.6 nF at 3 or 1 µA. All 96 pass with at least 40.137 mV post-rise lower and 30.865 mV upper spare. Modeled inductor current spans −0.62729 to +1.48945 A. Positive high-side current reaches 0.555094 A averaged over a cycle. Keep the independent upstream current test. Maximum completion time is 11.831932 ms, leaving 3.301927 ms under the assumed 930 ms sensor power budget. Confirm every contributing delay at the actual source, logic, enable and sensor pins.

All four 300 mV warm starts without prebias wait exceed 0.75 A reverse. They reach 0.91891 A in reverse compared with 0.27462 A in the waiting controls. Verify the actual wait logic and retained reverse and startup criteria on warm and cold returns.

## Sustained socket current

The [303 separate histories](service-HOLD.csv) include an unchanged card load during the host release. Among 64 joint trials with that sequence, 48 miss both the 244 mA and 50 mV comparisons. All 32 corresponding simultaneous unloads pass both. Of the 56 same-temperature cases all miss the current screen and 24 miss the voltage screen. Peak excesses are 35.383 mA and 5.082 mV. Measure switch current and both terminal voltages while the processor unloads. Preserve the continuing 183.67 mA socket draw. Then test simultaneous release separately.

The V11960 series-resistance sweep at 8 µF satisfies both screens at 125, 160, 180, 190, 200 and 206.5 mΩ. At 12.97468 or 34.788 µF no tested resistance in the 60–225 mΩ range satisfies both. The smallest current at 12.97468 µF still reaches 253.888 mA. Of the tested edges from 90 ns to 25 µs only 25 µs satisfies both at 12.97468 µF. At 34.788 and 54.632 µF even that release is too fast. The actual release timing remains mandatory.

At 8.16 µF the existing base-loss paired trials do not establish a worst-case bound. A separate V11965 calculation pairing 101% amplitude, 90 ns, halved ESR and high additional inductance at that charge reaches **50.02497 mV**. Retain the full 50 mV precondition with measurement error even though the original paired cuts pass at 8.16 µF.

## Steps and site sensitivity

The [3,227 voltage steps](steps-HOLD.csv) satisfy the voltage screens. Minimum local lower and upper spares are 3.55146 and 2.73653 mV at the rounded lower charge, 3.27412 and 2.53870 mV at the exact 53, 38 and 12 µF thresholds, and 12.81186 and 12.35356 mV at maximum charge. The 0.70 retention control leaves 1.51645 and 1.06381 mV while missing the storage floors. The [branch checks](loading-HOLD.csv) reach 249.39 mA peak and 140.90 mA RMS on C179 in different histories. Maximum estimated series dissipation is 0.03787 mW.

All 44 additional loop cases and 363 voltage steps on the unequal allocations pass. The local lower and upper margins reach minima of 3.58656 and 3.11696 mV. In the 88 separate feed trials all 22 at 8 µF meet both limits. At 8.16 µF only the separate multiplicative combination misses, with 244.094 mA at 125 mΩ and 50.0395 mV at 206.5 mΩ. All 44 histories at their own estimated switched charge or 31.668 µF exceed 244 mA. Keep the full continuous measurement even when these voltage steps pass.

The [integration controls](integration-HOLD.csv) use the [shared modal calculation](../b-mesh/README.md#time-resolution-at-10-khz-esr). None of the 99 original 10 kHz ESR cases shows modal growth on this board. All [17 comparisons](halved-HOLD.csv) between 5 and 2.5 ns have the same passing classification. Maximum voltage change is 0.04505 mV. This sensitivity check cannot establish the chamber, contact or timing uncertainties of a real assembly.

## Replay

Run from E920. The quick check uses the [record](record-HOLD.csv), retained matrices, source models and signed controls. For the full calculation supply canonical sorted JSON from the [C geometry](../c_native.py).

```sh
python3 -B experiments/c-mesh/verify.py
"$CAM" -B experiments/c-mesh/verify.py "$variant/sorted.json" --full --jobs 2
```

The `--electrical` option uses the existing matrices. The `--panel` options are `dc`, `reduced`, `spectral`, `starts`, `steps`, `opening`, `feed`, `service`, `recovery`, `sites` and `numerics`. The DC and complete electrical runs also require the sorted board. Replays compare their outputs without modifying the evidence.
