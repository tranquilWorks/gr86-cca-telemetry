# U151 with two 0805 sizes in the distributed bank

**Engineering hold.** The [input record](record-HOLD.csv) binds a separate 514-footprint prototype to the canonical geometry beginning `258be7ad81ee5d2d`. Its 18 terminals include a new C185 and the re-used C216 location. Qualification still requires the original thresholds, a suitable assembly, and actual measurements. Neither this calculation nor the other routed alternatives changes the issued logger.

* The local bank has eight C1210C106J3RACAUTO parts at C155–157 and C179–183 and one C0805C225K4RACAUTO at C185.
* The logic bank has five of those 1210s at C201, C204, C213, C214 and C215. C801 and C216 are C0805C475K3RACAUTO. C801 is still adjacent to U801. C216 contributes through the intervening copper and has a separate current and voltage in the model.
* The socket has two of those 1210s at C803 and C817. Small-bypass and switched-charge rules follow the [16-port analysis](../k-mesh/README.md). Hold C806 out of falling-socket support. Keep the inserted media within all measured capacitance, current, leakage and reset requirements.

The [bias and temperature data](../k-model-HOLD.csv) and [additional parts](../b-model-HOLD.csv) provide apparent capacitance and resistance. The comparison applies ±5% to the 10 µF units and ±10% to 2.2 and 4.7 µF. The low screen applies each extra low-amplitude debit and retains minima at 3.5 V, 49 temperatures, 100 kHz and the frequency range through 1 MHz. Include the [independent combination of minima](floors-HOLD.csv) even if they occur at different temperatures.

| Common retention | Minimum 10 µF unit | Minimum C185 | Minimum C801 and C216 each | Local total | Remote total | Socket total |
|---|---:|---:|---:|---:|---:|---:|
| Ten years at 3% per decade from 48 h | 6.87428 | 1.37043 | 2.13459 | 56.40152 | 40.99631 | 13.78538 |
| 0.85 | 6.47688 | 1.29121 | 2.01119 | 53.14096 | 38.62633 | 12.98845 |
| 0.70 | 5.33391 | 1.06335 | 1.65628 | 43.76315 | 31.80992 | 10.69637 |

All entries after retention are µF, including the folded small bypasses in each group total. The 0.85 case has **0.141 µF** of local spare. It needs the combined retention to remain at least 0.847745 on the same assumptions. At 6.46 µF each and 1.28 µF C185, the local group gives only 52.99468 µF. That rejection and the 0.70 sensitivity remain. Characterize actual mounted capacitance over bias, temperature, drive amplitude, frequency, reflow history, fixture load and life. A typical curve and a nominal tolerance do not bound the post-assembly minimum. Guard measurements for the 53 µF local, 38 µF remote and 12 µF socket minimums independently.

The main rounded endpoints use 6.47, 1.29 and 2.01 µF, with separate 6.465, 1.28, 2.00 µF and exact-floor tests. Upper direct charge is 128.388 + 105.988 = 234.376 µF with the original 1.56 factor, 11.872 µF other storage and an extra 1.608 µF pressure. Keep the upper 31.668 µF switched bank and the 34.788 and 54.632 µF additional pressures. [Integration over adjacent bias samples](charges-HOLD.csv) checks the sensitivity to a voltage-dependent direct load.

## Recomputed network

The [18-state construction](basis.py) adds the C185 branch to C155's source-side incidence and C216 to the remote network. All 18 capacitors have individual R, L, return, current and voltage terms in the physical model. The [effective impedance scan](losses-HOLD.csv) includes the 560 kHz ESR as well as 100, 50 and 10 kHz cases. The frequency-domain solve follows the apparent-capacitance curves directly, shifting inverse capacitance at 100 kHz and retaining separate small parallel bypasses. The time-domain approximation uses the rounded sums of both inductances in the [passive models](../k-esl-HOLD.csv), checked to within 0.000001 nH. These are 0.85 nH per 1210, 0.69 nH at C185 and 0.24 nH each at C216 and C801. In particular the shift in C801 apparent capacitance from 100 kHz to 1 MHz alone can be negative at −40 °C. Inferring a physical inductor purely from that shift would incorrectly assign negative inductance. Keep mounting impedance, shared return and package measurements independent.

The [mesh rules](../ten-mesh/README.md) remain the same. Positive local and card meshes use 0.040 and 0.050 mm, remote 0.050 mm with five 0.080 mm checks, the inter-resistor link 0.040 mm and the return plane 0.100 mm. The 45-port common return adds four independent interior probes and checks the U201.1, .40 and .41 assignments. The 24-port positive logic graph includes both U801.1 and C801.1. The measured Kelvin return, controller response, true switching thresholds and solder path remain independent conditions. In the additional line-pressure surrogate C185 is placed at 12.5 mm. The main sheet calculations use its actual pads.

### Independent assignments

The additional [step controls](site-steps-HOLD.csv) and [simultaneous host releases](site-feed-HOLD.csv) move storage between C801 at U801 and C216 at the end of the host bank. Keep the total unchanged for the 0.50, 1.00 and 2.00 µF one-site cases and test each position. Additional cases raise either site to 7.332 µF with the other at 2.01 µF, or reduce C185 to 0.50 µF and distribute its difference equally among the eight local units. These are sensitivity cases. They do not authorize a population with an underperforming component.

The additional `separate` case uses the lowest 25 °C zero-bias capacitance through 100 kHz, multiplied independently by temperature, bias, small-signal AC, tolerance and 0.85 retention. It gives **52.147109 / 37.849260 / 12.739836 µF**. The local and host groups fail. Substituting the 0.85 X7R temperature-rating floor in that same product gives 48.437172 / 35.441331 / 11.838293 µF. Keep these as independent controls on characterization. Do not multiply the temperature response into a second, already joint temperature/bias estimate.

## Delivery and loop response

At 718.3 mA [redistributed on the host](endpoints-HOLD.csv), the R814.1 spare after the separate 5 mV debit from the 3.11605 V test is 2.50618 mV, compared with 2.47768 mV on the issued board. Assigning the whole current to C801 leaves 2.69659 mV at C801. Assigning the same current directly to R814.1 misses by 11.10751 mV. This last check places the whole demand on the sense pickup. The [separate returns](kelvin-HOLD.csv) retain at least 0.26372 mV feedback spare and 1.99529 mV common-return spare up to 720 mA. The maximum [processor return change](processor-grounds-HOLD.csv) is 1.20701 mV. Verify each endpoint with its own reference and measurement error.

The [loop scan](spectral-HOLD.csv) records no misses in 5,044 cases. The rounded lower bank leaves 7.459° of phase and 1.931 dB of gain spare. Low loss at that charge reduces the spares to 6.382° and 1.666 dB. The 1.56 upper and 53, 38 and 12 µF floor cases leave 25.486° and 7.937 dB, and 7.426° and 1.955 dB respectively. A 0.70 retention control passes the controller test with 1.952° and 0.889 dB left while failing all three capacitance limits. The copper solve uses actual electrode geometry. Inductance remains an approximation, with a separate assumed 12.5 mm ladder position for C185 in the simplified sensitivity.

## Socket recharge

The [240 intervals](feed-HOLD.csv) include the same host demand histories as the card interruptions but keep the switch conducting. The host rise charges the socket in addition to its 183.67 mA demand. At 8 µF the largest mismatch is 49.81665 mV with up to 237.04099 mA through the switch. Against a 50 mV prior-drop screen this leaves at most **91.67 µV per channel** if voltage uncertainty is symmetric and every other error is already included. At 8.16 µF that allowance is 130.74 µV per channel. The 50 mV budget is separate from the 300 mV post-cut requirement.

At the 12 µF floor the modeled peak through U801 reaches 252.3102 mA. Under changed losses the 12.97468 µF bank reaches 53.79836 mV and 256.21277 mA. With 34.788 µF charged from the smaller host the largest stress is 62.86745 mV and 299.81821 mA. Keep the 244 mA peak limit. In particular, a small fixture passing the 50 mV and 244 mA checks cannot qualify the fully populated assembly.

[Opening replay](opening-HOLD.csv) retained 344,520 cuts. At 8 µF the worst remaining mismatch budget is **2.96204 mV below 300 mV**, or 0.96204 mV after the additional 2 mV. The earliest 298 mV and 300 mV crossings occur 824.764 ns and 876.279 ns after the differential origin. A further adverse input differential of 190.34 µV at 800 ns or 36.62 µV at 820 ns would exhaust the modeled spare in the limiting case. Require the original 800 ns deadline with all errors included, including crossing-location uncertainty.

All 1,260 groups on the 8 or 8.16 µF fixture meet the combined opening checks. The larger 12.97468 and 31.668 µF groups retain the post-cut voltage and timing limits, yet all 240 stepped groups have a prior peak over 50 mV on at least one interruption. The 480 corresponding static groups pass. The separate current recording is necessary even when the measured post-cut margin appears large.

## Discharge and restart

Of the [36 return paths](bleed-paths-HOLD.csv), the C812.1 branch requires 164.678 mΩ against the original 20 mΩ socket allocation. Preserve that miss. The [split model](bleed-logic-HOLD.csv) assigns its 0.156 µF upper capacitance a dedicated 200 mΩ path. With extracted paths elsewhere and the 1.608 µF overhead, an opening socket gives 58.849, 61.590 and 80.718 mV at 4.2 ms with 31.668, 34.788 and 54.632 µF respectively. Adding 200 mΩ shunt loss still gives 98.071 mV in the last case. The total additional resistance limit there is 221.143 mΩ.

The original fixed path limits combined with the same split still give 103.975 mV in the adverse 54.632 µF and 200 mΩ case. Discharging the entire socket through a 200 mΩ path and applying an additional 200 mΩ shunt loss reaches 106.655 mV, with [retained drive](bleed-support-HOLD.csv) short by 7.204 mV on the source comparison. Keep the 2.738 V retention model floor, direct gate-to-source measurement through the deadline and all restart conditions. Do not credit the remote copper improvement without checking the installed division of current and the actual C812 path.

The [116 launches](starts-HOLD.csv) retain 254.3 mA initial load. The 96 settings at 100 mV include both controller signs, 4.55 and 5.10 V, 570 and 1,090 kHz and C153 at 9.4 and 10.6 nF with 3 and 1 µA. Those 96 all pass with at least 40.108 mV lower and 31.039 mV upper spare, with the modeled inductor current spanning −0.62728 to +1.48945 A. At 234.376 µF total the greatest simulated positive high-side average over a cycle is 0.555374 A. The latest completion is 11.831932 ms, leaving 3.301927 ms in the 930 ms sensor-power sum. The sum depends on the earlier delay assumptions and requires independent timing and upstream current checks under actual F1 conditions.

All four warm starts at 300 mV without waiting exceed 0.75 A in reverse, reaching 0.91436 A. The matching waiting controls peak at 0.27435 A in reverse. Verify prebias, controller wait behavior, reverse current and full magnetic and rail trajectories with the installed components.

## Time resolution at 10 kHz ESR

The cold 10 kHz substitution pairs high effective resistance with very low inductance in the 0805s. The ordinary 10 or 12.5 ns integration steps produced numerical growth for some of those cases. For example, `0AFTC05788` in the high-loss 10 kHz group aborted with an unstable integration at 10 ns. Treating this as a measured controller instability would be incorrect.

The [modal control](integration-HOLD.csv) reads the exact resistive, inductive and capacitive terms sent to the switched solver. For each fixed switch state, write `K` for the branch-to-capacitor current mapping. The fixed-load perturbations satisfy `C dv/dt = K i` and `L di/dt = −R i − Kᵀ v`. The R and L matrices include the transformed component losses and inductances. The source branch adds winding resistance, transistor on-resistance and the coil. For every nonzero pole λ, the test evaluates the fourth-order Runge–Kutta amplification polynomial at `z = λ Δt`. It compares both switch states and excludes disconnected zero modes. This diagnoses whether the integration itself can add energy to a passive mode. Switching, feedback and full-load margins are evaluated separately in the time-domain runs.

In 10 of 99 cases the former step gives a modal gain above unity, with the worst reaching 6.19 per step. The 5 ns cap on all three 10 kHz groups removes the growing mode. No physical stimulus changes. The [halving test](halved-HOLD.csv) retains open-socket and loaded subsets, the prior failure, fast poles, the worst amplification and high frequency. It verifies that the packed commands differ only in their maximum time step, then integrates both 5 and 2.5 ns limits through the switching controller.

All 15 halving controls keep the same passing classification, including the former 10 ns numerical failure. The largest change in a voltage check is 0.057471 mV on the falling-edge comparison for an upper-charge command. Every minimum recorded at either resolution exceeds 2.915 mV in these 15 commands. This is a selected numerical comparison. It cannot establish an error bound for untested phases or electrical accuracy on hardware.

## Independent service histories

The [303 service cases](service-HOLD.csv) distinguish removal of the processor load from simultaneous removal of the card load. With host-only removal, 48 of 64 joint histories exceed both 244 mA and 50 mV. All 32 simultaneous removals satisfy those two comparisons. The [same-temperature cases](service-HOLD.csv) still miss the current check in all 56 histories. Twenty-four cross 50 mV. The largest excesses are 34.395 mA and 4.911 mV.

At 8 µF, 125, 160, 180, 190, 200 and 206.5 mΩ all pass the selected V11960 sweep. At 12.97468 and 34.788 µF none of the 60 through 225 mΩ values pass both limits. The lowest current peak at 12.97468 µF is still 254.046 mA. In the independent timing sweep, only a 25 µs release among 0.09 to 25 µs clears both checks at 12.97468 µF. Even 25 µs fails at 34.788 and 54.632 µF. This sensitivity cannot support a change to the required host release.

The 11 independent allocation trials give 44 successful loop checks and 363 successful voltage steps. Minimum local lower and upper reserves are 3.54135 and 3.02760 mV, respectively. C801, C216 and C185 reach individual modeled peaks of 0.21317, 0.08356 and 0.01281 A across those cases. These are separate branch measurements, and the connected host-fall stress remains applicable. Qualify shielded differential probes against both locally referenced nodes, capture through host release and the entire detection interval and include setup loading, channel skew and uncertainty.

At 8 µF all 22 site-feed assignments satisfy the two preceding screens. At 8.16 µF the rejected multiplicative allocation exceeds 244 mA by 0.408 mA with 125 mΩ, and 50 mV by 0.07785 mV with 206.5 mΩ. The other 20 assignments at 8.16 µF pass. Every assignment at its estimated switched capacitance or at 31.668 µF exceeds 244 mA, regardless of which site receives more capacitance.

## Switched steps

All [3,227 steps](steps-HOLD.csv) meet the voltage criteria. The rounded lower assignment leaves 3.53970 and 2.67705 mV at the local lower and upper guards. At exactly 53, 38 and 12 µF the reserves are 3.26214 and 2.51401 mV. With maximum charge they are 13.13314 and 12.67661 mV. The rejected 70% control leaves 1.52138 and 1.01746 mV. These step conditions include the simultaneous host and card transitions. The asynchronous host release with continued card current is retained separately above.

In the [component screen](loading-HOLD.csv) C179 reaches 246.36 mA peak and 139.13 mA RMS in different cases. The largest series dissipation estimate is 0.03696 mW in the sampled trials. Verify actual impedance against frequency, mounted temperature, loop response, converter and winding current and recovery on the populated board.

## Replay

Run from E920. Supply the canonically sorted JSON from this alternative's [isolated geometry build](../b_native.py) for the full run. The quick audit uses the [record](record-HOLD.csv), stored matrices, model tables and signed checks.

```sh
python3 -B experiments/b-mesh/verify.py
"$CAM" -B experiments/b-mesh/verify.py "$variant/sorted.json" --full --jobs 2
```

Use `--electrical` in place of `--full` to retain the fingerprinted meshes, or `--panel` to isolate a calculation. Choices are `dc`, `reduced`, `spectral`, `starts`, `steps`, `opening`, `feed`, `service`, `recovery`, `sites` and `numerics`. The DC panel and the complete electrical replay also take the sorted geometry. The full replay compiles and solves in temporary directories and compares its outputs with the retained CSV files. All of these commands leave the supplied geometry and experiment unchanged.

