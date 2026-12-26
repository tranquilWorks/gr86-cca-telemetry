# U151 with two 4.7 µF trims and a separate remote 2.2 µF

**Engineering hold.** The [D copper](../d_native.py) has normalized SHA-256 `365334c3afe555e92db82cdd769598f22c709c247db29095e37f5fcb8d796031`. Its nominal allocation is 141.6 µF before smaller bypasses, regulator input storage and the switched bank. The binding to the board, controller, model inputs and outputs is in the [replay record](record-HOLD.csv).

* Eight C1210C106J3RACAUTO units at C155–157 and C179–183 supply the local bank. They are 10 µF, 25 V, ±5%. C185 adds C1210C475J5RACAUTO, 4.7 µF, 50 V, ±5%, on the front at (24.38, 11.315) mm with the positive electrode at x = 25.88 mm.
* Five of the 10 µF parts at C201, C204 and C213–215 supply the host. C801 at the switch uses the same 4.7 µF trim as C185. The more distant C216 has its own C1210C225K5RACAUTO, 2.2 µF, 50 V, ±10%.
* C803 and C817 use two more 10 µF units on the socket. Retain C806 in the maximum charge. The diode prevents counting it as direct support of a falling socket.

## Retention and timing assumptions

The [3.5 V sweep](floors-HOLD.csv) keeps the [10 µF catalog](../k-model-HOLD.csv) separate from the [two trims](../d-model-HOLD.csv). The joint calculation combines the minimum of each model over the 49 temperatures and frequencies through 1 MHz, the lower production tolerance and the small AC correction. The multiplicative control uses the minimum zero-bias 25 °C capacitance through 100 kHz with separate temperature, DC, small AC, tolerance and age factors. The rated temperature control substitutes 0.85 for the temperature factor. Double application of temperature would overstate the loss. Values are µF.

| Recipe | 10 µF | C185 and C801 each | C216 | Local | Host | Socket |
|---|---:|---:|---:|---:|---:|---:|
| Joint, 0.902153 | 6.87428 | 3.29281 | 1.44612 | 58.32389 | 41.46606 | 13.78538 |
| Joint, 0.85 | 6.47688 | 3.10245 | 1.36252 | 54.95221 | 39.06892 | 12.98845 |
| Joint, 0.70 | 5.33390 | 2.55496 | 1.12208 | 45.25476 | 32.17440 | 10.69637 |
| Multiplicative, 0.85 | 6.35258 | 3.17839 | 1.40435 | 54.03369 | 38.56515 | 12.73984 |
| Rated temperature, 0.85 | 5.90181 | 2.83568 | 1.25336 | 50.08482 | 35.81760 | 11.83829 |
| Rated temperature, ten years | 6.26392 | 3.14166 | 1.38860 | 53.28771 | 38.06939 | 12.56252 |

The last row drives the main electrical replay. It assumes 3% loss per decade through 87,660 h, from a 48 h reference for the 10 µF parts and a 1,000 h reference for both trims. The small bypass terms keep 0.80 × 0.85 × 0.60 × 0.85. The last 0.85 is their own age factor. A common 48 h reference including the small bypasses at the resulting 0.902153 factor gives 38.01525 µF at the host. Leaving only those bypasses at 0.85 instead drops the host to 37.87907 µF.

[Independent loss and time controls](age-HOLD.csv) vary both trim references, the 10 µF reference, and the 10 µF and trim loss slopes. For 3% per decade with 48 h on the 10 µF parts and 0.85 on the small bypasses, the host reaches 38.01105 µF when only the 4.7 µF trims get 1,000 h. Giving that reference only to C216 yields 37.93740 µF. The common trim reference would have to be at least 330.53 h in this model. Holding the principal reference times fixed, the maximum common loss rate is 3.05661% per decade. Confirm reference conditions against the actual family, production reflow and aging data.

The principal lower case has only **69.39 nF host reserve**. Losing an extra 13.88 nF from each 10 µF part would consume it. Holding all other storage unchanged, the respective minimums for the three part families are 6.25005, 3.07228 and 1.31922 µF, rounded up. These individual limits cannot be combined. Require direct installed measurements with uncertainty, temperature, aging, actual bias, excursion and frequency. Keep the 53, 38 and 12 µF lower bounds on all three groups independently.

The 1.56 maximum multiplier on the main parts, 11.872 µF other storage and 1.608 µF additional stress give 132.288 µF local and 102.088 µF at the host. The 234.376 µF total requires 810.94096 µC at 3.46 V. The [largest sampled upper integral](charges-HOLD.csv) of 564.82106 µC leaves the maximum charge requirement in place. The socket maximum is 31.668 µF. Retain separate 34.788 and 54.632 µF trials.

## Route and model

Use the [shared eighteen-port solver](../b-mesh/verify.py) with this [population](population.py). Each capacitor retains its own positive and ground electrode in the sampled conductor model. The two local and socket positive meshes use 0.040 and 0.050 mm. The distributed host solve uses 0.050 mm and selected checks at 0.080 mm. The 45 ground terminals, four interior probes and smaller comparison meshes retain the same method as the [other distributed layouts](../ten-mesh/README.md). The 18-branch reconstruction retains the fitted controller and distinct C801 and C216 positions. Package series inductances of 0.85, 0.94 and 0.70 nH come from the [main](../k-esl-HOLD.csv) and [trim](../d-esl-HOLD.csv) networks. Connector, placement and return inductance need measurements on the physical build.

The [redistributions](site-steps-HOLD.csv) move storage between C801 and C216 without changing the total. Each is lowered to 1.10, 1.20 or 1.30 µF in turn. Additional controls raise either alone to its 1.56 ceiling or transfer all but 0.50 µF at C185 to the other eight local units. The [continuous feed replay](site-feed-HOLD.csv) keeps V11960 at 1.01× step, 90 ns release and 125 or 206.5 mΩ switch loss with four different socket charges. The [earlier service conditions](../k-mesh/README.md#a-disconnected-socket-and-its-prior-load) apply, including the 244 mA and 300 mV gates and the separate 50 mV engineering check.

## Voltage delivery

The [18-port board](matrix-ground-HOLD.csv) has 2.292659 mΩ on [L151.2 to C185.1](matrix-local-HOLD.csv) and 1.622929 mΩ on the separate C185.2 to U151.5 return. [R177.2 to the host terminals](matrix-load-HOLD.csv) gives 22.818095 mΩ at C801.1, 12.408401 mΩ at C216.1 and 37.516348 mΩ at R814.1. The distributed resistances are from the pad solves. The independent simplified inductance sensitivity retains a 12.5 mm ladder position for C185. Do not interpret it as a measured package-to-coil run.

The [mount-veto calculation](endpoints-HOLD.csv) applies 718.3 mA and the 5 mV debit above 3.11605 V. With redistribution it leaves 3.18680 mV at R814.1 versus 2.47768 mV on the issued geometry. The all-current-at-C801 case limits the accepted assignment set at 2.89956 mV. Forcing that current directly through the R814.1 pickup still misses by 9.06308 mV. [Return changes](processor-grounds-HOLD.csv) can move the processor observation by 1.20695 mV. [Sense checks](kelvin-HOLD.csv) retain 0.26371 mV feedback and 1.99535 mV common-reference allowance at or below 720 mA.

All 5,044 points in the [loop study](spectral-HOLD.csv) satisfy the model limits. The ten-year profile leaves approximately 7.437° and 1.948 dB, with unity crossings from 21.49 to 45.50 kHz. Its low-loss sensitivity leaves 6.401° and 1.690 dB. The exact 53, 38 and 12 µF control leaves 7.346° and 1.943 dB. The upper-charge case leaves 25.405° and 8.169 dB. The joint 0.70 retention control still leaves 2.959° and 1.103 dB while missing the storage limits. Keep both controller and storage checks on the mounted network.

## Remaining voltage during a card interruption

The [opening scan](opening-HOLD.csv) retains 344,520 timed interruptions. The 8 µF pressure at 248 mA after disconnection with a host step offset of +1 µs is the tightest. The 40.7 kΩ comparison includes the 10 ppm/K, 125 K and 4,500 ppm drift stress. At 800 ns after the first −5 mV crossing, the worst C801.1 to J801 spare below 300 mV is **2.638061 mV**, or 0.638061 mV after the 2 mV guard. Using R814.1 instead leaves 2.62788 mV before that guard. Across the same fixture range the earliest 298 mV and 300 mV crossings are at 816.481 and 867.908 ns. The 8.16 µF paired corner leaves 3.76006 mV and reaches 298 mV no earlier than 846.212 ns.

At the 298 mV comparison the minimum input-referred allowance beyond the −5 mV requirement is +126.872 µV for 800 ns. **Adding a further 20 ns outside the 800 ns window fails**, with −27.097 µV on the finest V11965 step. The result remains negative with the C810.2 return assignment. The 820 ns diagnostic must not be interpreted as an allowed measurement error. Include all timing uncertainty inside 800 ns, measured from the earliest crossing. A selected 10 to 5 ns step refinement moves the fixture comparison by at most 0.181 µV. It does not establish a bound on the physical error.

All 1,260 original paired 8.00 and 8.16 µF groups meet the opening checks. At 12.562524 µF the smallest post-cut spare is 14.277 mV. All 240 stepped groups on 12.562524 and 31.668 µF have a preceding condition above 50 mV on at least one cut. The 480 static groups at these charges pass. Keep the 50 mV, 244 mA and post-cut requirements separate.

The [continuous switch calculation](feed-HOLD.csv) includes entry, plateau, a host release and subsequent settling. The original 8.00 µF trial reaches 49.928642 mV and 237.510 mA. That leaves only 35.68 µV equal error per endpoint at the 50 mV comparison before any other errors. The paired 8.16 µF case uses 99% amplitude and 110 ns. It reaches 49.850043 mV and 237.130 mA. This pairing leaves the opposite amplitude and edge at 8.16 µF unresolved by that table. A separate matched-condition check at 101% and 90 ns exceeds 50 mV at 8.16 µF. Require direct measurement across the full specified range.

At 12 µF with the original fixture history, the peak is 252.872 mA. At the ten-year lower charge and crossed low resistance and high inductance it reaches 255.436 mA and 53.654 mV. The load continues drawing 183.67 mA while the recovering host rail charges the switched capacitors. At 34.788 µF the added-charge control reaches 300.457 mA and 63.020 mV. The larger post-cut margin does not qualify any of these prehistories.

## Discharge and restart

The [36 extracted paths](bleed-paths-HOLD.csv) retain a 164.684 mΩ C812.1 path, which exceeds the 20 mΩ socket allocation. The [split capacitor model](bleed-logic-HOLD.csv) keeps its 0.156 µF at 200 mΩ separately. Using the other extracted paths and 1.608 µF extra, the 4.2 ms logic residual with a disconnected socket reaches 58.700, 61.436 and 80.540 mV at 31.668, 34.788 and 54.632 µF. Adding 200 mΩ shunt loss raises the last point to 97.876 mV. Its calculated additional series resistance limit is 223.286 mΩ.

Keep the original adverse cases. With fixed path limits including the separate C812 path the last point rises to 103.773 mV. Using a 200 mΩ path for the entire socket raises it to 106.452 mV. In the [drive study](bleed-support-HOLD.csv) the split extracted case has at least 39.95 mV of Y spare, 59.83 mV at the gate and 4.52 mV at the source comparison. The entire-socket 200 mΩ alternative misses the source check by 6.85 mV. Retain the 2.738 V retention floor, direct gate-to-source recording through 4.2 ms and independent restart tests.

In the [116 launches](starts-HOLD.csv) the principal 96 trials at 100 mV prebias use 254.3 mA initial load, both controller signs, 4.55 and 5.10 V, 570 and 1,090 kHz and 9.4 or 10.6 nF at 3 or 1 µA. These 96 pass the model. The minimum lower and upper spares are 40.139 and 30.858 mV. The largest positive high-side average over a cycle reaches 0.555335 A and the inductor spans −0.62735 to +1.49005 A. Confirm upstream current separately. The longest 11.831932 ms interval retains 3.301927 ms in the 930 ms sensor-power sum under the existing timing assumptions.

All four 300 mV prebias trials without waiting violate the 0.75 A reverse check, reaching 0.91937 A reverse. Their waiting counterparts remain within 0.27463 A reverse. Require a local differential capture of prebias, the actual controller wait response, magnetic current and the independent F1 timing and current bounds.

## Host and socket load timing

The [303 connected histories](service-HOLD.csv) expose the missing pairing directly. On **8.16 µF at 101% step and 90 ns** all four host-only releases cross 50 mV even with the baseline package impedance. The worst reaches 50.073622 mV for V11965. Time over the limit varies from 0.837 to 0.858 µs. Peak current remains below 239 mA on these four.

Among the 64 joint host-only cases 52 violate 50 mV and 48 violate 244 mA. All 32 simultaneous host and card removals satisfy both comparisons. Keep both load sequences unless an independently proved timing exclusion is available. In the same-temperature tests every one of 56 histories fails current and 24 also fail the voltage comparison. The worst excesses are 35.122 mA and 5.069 mV. This eliminates a mixed-temperature explanation as the only source of the observed recharge problem.

In the selected V11960 sweep the 8 µF trial satisfies both limits at 125, 160, 180, 190, 200 and 206.5 mΩ. No value among 60 to 225 mΩ satisfies both at the installed lower charge. Even the smallest resulting peak is 253.270 mA. At the installed lower charge only 25 µs in the 0.09 to 25 µs edge sweep satisfies both limits. Even that duration misses at 34.788 and 54.632 µF. Retain the actual host release and socket load envelopes, individually measured path resistance, phase and capture uncertainty.

## Switched response and position sensitivity

All [3,227 sampled steps](steps-HOLD.csv) pass the voltage tests. For the ten-year lower values the least local lower and upper spares are 3.32541 and 2.49290 mV. For the exact group floors they are 3.28436 and 2.54380 mV. The upper charge leaves 12.84581 and 12.37684 mV. The rejected 0.70 retention control leaves only 1.60247 and 1.14989 mV while missing the storage requirements. Even the controller case with all voltage checks passing requires a separate continuous U801 test.

The [branch records](loading-HOLD.csv) put the greatest current at C179, 250.11 mA peak and 141.32 mA RMS on distinct cases. Largest modeled series dissipation is 0.03806 mW. In the 12 site variations, C801, C216 and C185 respectively reach 193.30, 49.89 and 28.20 mA peak. The 48 additional loop checks and 396 steps on these assignments pass, with at least 3.487 mV and 3.023 mV of lower and upper local reserve. Confirm the installed ripple, thermal behavior, loop response and step response under the actual position and loss tolerances.

Across the 96 [site feed histories](site-feed-HOLD.csv), all 24 assignments at 8.00 µF satisfy 244 mA and 50 mV. At 8.16 µF, nine of twelve exceed current with 125 mΩ, up to 244.402 mA. The same nine exceed 50 mV at 206.5 mΩ, up to 50.08252 mV. Only the controls raising C801 or C216 to its maximum and the separate multiplicative assignment pass both tests at both resistances. Every assignment at its estimated switched capacitance or at 31.668 µF exceeds 244 mA. Raising one trim to its maximum cannot solve the installed-condition problem.

The [integration check](integration-HOLD.csv) uses the [shared modal test](../b-mesh/README.md#time-resolution-at-10-khz-esr) at the 10 kHz ESR endpoint. No nonzero mode indicates growth among the original 99 D steps. The retained 5 ns maximum and [17 refinements](halved-HOLD.csv) at 2.5 ns agree in classification. The largest voltage difference is 0.03126 mV. All these checks require real measurements, especially the timing of current peaks relative to the comparator threshold and the signed effect of measurement errors.

## Replay

Run from E920. Supply the canonically sorted JSON from this alternative's [isolated geometry build](../d_native.py) for the full run. The quick audit uses the [record](record-HOLD.csv), stored matrices, model tables and signed checks.

```sh
python3 -B experiments/d-mesh/verify.py
"$CAM" -B experiments/d-mesh/verify.py "$variant/sorted.json" --full --jobs 2
```

Use `--electrical` in place of `--full` to retain the fingerprinted meshes, or `--panel` to isolate a calculation. Choices are `dc`, `reduced`, `spectral`, `starts`, `steps`, `opening`, `feed`, `service`, `recovery`, `sites` and `numerics`. The DC panel and the complete electrical replay also take the sorted geometry. The full replay compiles and solves in temporary directories and compares its outputs with the retained CSV files. All of these commands leave the supplied geometry and experiment unchanged.

