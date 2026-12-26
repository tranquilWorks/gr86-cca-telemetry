# U151 with fifteen KEMET 1210 capacitors and the 0805 input bypass

**Engineering hold.** This calculation uses the disposable 512-footprint board whose normalized SHA-256 starts with `74ca37d4febb81e9`. The [record](record-HOLD.csv) contains its full geometry fingerprint and the inputs for replay. The 256 logger retains its issued parts, board and qualification requirements. Results below are modeled. They require measurements on the exact assembly under review.

## Charge and life

The 1210 part is C1210C106J3RACAUTO, 10 µF 25 V ±5%. Eight populate C155–157 and C179–183. Five populate C201, C204 and C213–215. Two populate C803 and C817. C801 is C0805C106J8RACAUTO, 10 µF 10 V ±5%. C216 is absent. Each of these 16 parts has an independent positive and return connection. The group budgets retain the earlier small bypass terms, including the diode-fed C806 in the upper switched charge. Do not rely on C806 to hold up a falling socket.

The [catalog reader](../k_model.py) verifies the [Y-SIM responses](../k-model-HOLD.csv) and the [independent circuit comparisons](../k-spice-HOLD.csv). The [storage scan](floors-HOLD.csv) uses the 3.5 V entries, 49 sampled temperatures, 100 kHz and the minimum through 1 MHz, 95% tolerance retention and the extra low AC amplitude pressure. Avoid applying another temperature multiplier to those joint values. For small bypasses the calculation uses the separate 0.80 × 0.85 × 0.60 factors before age. A ten-year pressure of 3% per decade after 48 hours gives `1 − 0.03 log₁₀(87660 / 48)`. An additional set fixes C801 at 2.75104 µF independently of the remote 1210s. The stated age and bias factors are hypotheses to check, as are interpolation and the spread between simultaneous samples.

| Joint KEMET retention | Worst local µF | Worst remote µF | Worst socket µF |
|---|---:|---:|---:|
| Required | 53.000 | 38.000 | 12.000 |
| Ten-year pressure | 55.031 | 39.955 | 13.785 |
| 0.85 | 51.850 | 37.645 | 12.988 |
| 0.70 | 42.700 | 31.002 | 10.696 |

The 0.85 challenge misses two floors and the 0.70 challenge misses all three. The controlling common retention for the sampled populations is 0.86886. Keep the three tests separate on hardware. A satisfactory simulated loop cannot override a capacitance shortfall. The principal rounded lower replay uses 6.86 µF per 1210 and 3.22 µF at C801. The separate exact-floor run reduces the 1210s in each group to meet its own floor with fixed small bypasses and C801.

The independent 1.56 upper charge gives 124.956 µF local and 105.316 µF remote, plus a further 1.608 µF pressure for 231.880 µF direct. The 31.668 µF switched bank is separate. Check total socket capacitance with the installed media. Keep the larger 34.788 and 54.632 µF cases. [Bias integration](charges-HOLD.csv) uses 13 unswitched 1210s and C801 at +5% tolerance, the full 13.480 µF additional direct allowance, and the adjacent tabulated voltages through 3.46 V. The largest endpoint upper sum is 554.546 µC. This sensitivity to ramp shape and bias does not replace the 802.3048 µC upper test.

## Copper and loop

The [same extraction procedure](../ten-mesh/README.md) uses 80% trace widths, 125 °C copper, 20 µm barrels, 15 µm pad recession and 50 µm pour recession. All 11 [port sets](keeper.py) are solved on this geometry. The local and card positives use 0.04 and 0.05 mm, the bridge uses 0.04 mm, and the 23-port positive logic mesh uses 0.05 mm plus five checks at 0.08 mm. The 43-port 0.10 mm ground region spans (10, −8) to (100, 79) mm. Four [interior probes](points-HOLD.csv) read C810.2, C811.2, U201.40 and U201.41 without replacing pads or shorting barrels. Local, card and processor return windows separately use 0.080, 0.075 and 0.100 mm. Test measured drops, local return motion and probe loading together. The plane and barrel approximations cannot establish package induction or the real spread of current outside the clips.

The 16-state [branch construction](basis.py) removes exactly one remote electrode from the [17-port solver](../ten-mesh/integrator.py). It checks that all element currents close against the inductor and that both switched parts draw through C801. In the [reduction test](collapse-HOLD.csv) the eight extra sites are temporarily disconnected and their assigned capacitance and package terms are grouped at the original terminals. The comparison runs the direct eight-state controller separately. In the physical run the full R153 + R177 link includes the short bridge resistance. Card copper and the 5 nH pressure add to the switch bundle. Both sides of the sense divider move with their local terminals.

The [frequency solve](spectral-HOLD.csv) interpolates log ESR and inverse apparent capacitance in log frequency. The latter is shifted to the selected 100 kHz capacitance. Use the closest available endpoint below 100 Hz. Include the retained bypasses in parallel at their group terminals. The independent branch check compares the terminal-current solution with the time integrator's branch equations and probes to 100 pV. The [time-domain laws](plate.py) lump small bypasses with the capacitor at the same node, derive equivalent series inductance from the change in inverse capacitance at 100 kHz and 1 MHz and use constant [loss cases](losses-HOLD.csv). The principal ESR is the 560 kHz value. The 100, 50 and 10 kHz sensitivities, half resistance, twice resistance and added mounting impedance expose dependence on that simplification. The AC and service runs retain +5 pF of instrumentation per compensation node. The [startup model](../banks/ramp.py) keeps its own control settings.


The [resistive assignment](delivery-HOLD.csv) covers 3,234 loads. At the 718.3 mA mount veto the worst reassigned load at R814.1 has 2.488294 mV over 3.11605 V after the 5 mV debit. The issued geometry has 2.477677 mV. The entire load at C801.1 has 2.678859 mV, previously 2.667123 mV. The extreme control routing all current through the R814.1 pickup still fails by 11.125 mV. Probe [each tap](endpoints-HOLD.csv), the [Kelvin returns](kelvin-HOLD.csv) and [all processor ground assignments](processor-grounds-HOLD.csv). At or below 720 mA the remaining feedback and common-return margins are 0.264 and 1.995 mV. Ground choice can move the measured result by 1.207 mV.

The [5,044 loop cases](spectral-HOLD.csv) clear the retained thresholds. Smallest reserves over the required phase and gain margins follow. They need confirmation across the entire switching and compensation range. A positive margin on the controller model cannot resolve an effective-capacitance violation.

| Exposure | Phase spare (°) | Gain spare (dB) |
|---|---:|---:|
| Rounded ten-year lower | 8.565 | 2.174 |
| Simultaneous 1.56 upper | 25.384 | 7.734 |
| 0.85 retention | 7.944 | 2.120 |
| 0.70 retention | 1.080 | 0.739 |
| Exact 53, 38 and 12 µF | 7.473 | 1.969 |

The [116 starts](starts-HOLD.csv) include 96 from 100 mV with the original 9.4 and 10.6 nF soft-start endpoints, 3 and 1 µA, both controller signs, 4.55 and 5.10 V input and 570 and 1,090 kHz. Those 96 clear the model, retaining 31.166 mV of high guard and 40.114 mV after the low crossing. The inductor spans −0.627268 to +1.485429 A and the positive high-side cycle average reaches 0.553563 A. The slowest ends at 11.831932 ms. That leaves 2.948068 ms in the old 14.78 ms allocation and 3.301927 ms in the broader 930 ms [conditional budget](../banks/ramp.py). Preserve the actual end-to-end supply, sensor and reset timing. Compare raw and averaged converter and fuse currents at their own probes, including simultaneous loads and reverse current. The switching-cycle current here does not establish the upstream R128 peak.

All four immediate starts at 300 mV without a prebias wait violate the old −0.75 A reverse-current screen. The worst reaches −0.907680 A. With the wait the worst is −0.274046 A. Keep the prior charge limit and measure the prebias wait and reverse pulse. The four cold, four fine-step and four added-impedance challenges also clear the launch screen.

## Discharge

The [33 discharge paths](bleed-paths-HOLD.csv) preserve separate local, remote and socket allocations. The C812.1 spur at 164.678 mΩ exceeds the old 20 mΩ socket screen. The [four-node bound](bleed-logic-HOLD.csv) therefore puts up to 0.156 µF on a separate 200 mΩ leg, retaining the extra 10% on the remaining extracted paths. At 231.880 µF direct, the late socket opening bound gives 56.940, 59.627 and 78.427 mV after 4.2 ms for 31.668, 34.788 and 54.632 µF switched respectively. The largest crosses 100 mV by 3.933 ms. Preserve the much harder hypothetical of 200 mΩ on all switched charge and another 200 mΩ in common. At 54.632 µF that combination reaches 103.825 mV and the [retained source](bleed-support-HOLD.csv) misses by 2.262 mV. Verify VGS at Q152, Y charge, actual leakage, socket opening, maximum warm capacitance and the 100 mV dwell on hardware.

## A disconnected socket and its prior load

The [344,520 interruptions](opening-HOLD.csv) use the [same event definition and controller cases](../ten-mesh/README.md#a-physical-opening-at-u801) on the new branch networks. They preserve the 800 ns opening criterion, direct 300 mV limit, additional 2 mV guard, 2.7 V socket floor, independent 3.11605 V host floor and 50 mV prehistory. Require one falling marker and the full comparator overdrive. The signed error endpoints already include the held and stepped states and the adverse independent divider histories.

* All 1,260 groups on 8 and 8.16 µF retain positive joint margins. The closest approach to 300 mV leaves 3.875092 mV. That is **1.875092 mV after the separate 2 mV guard**. The earliest 298 mV crossing is at 848.679 ns. The worst extra differential error budgets are 372.61 µV at 800 ns and 219.52 µV at the independent 820 ns check. A finer time step shifts the matched results by at most 0.329 µV. Characterize actual differential pickup, comparator delay and threshold error, host demand, return motion and edge timing together.
* Of the 720 groups at 13.756808 and 31.668 µF, all 480 static groups clear the checks. All 240 stepped groups exceed 50 mV before at least one cut. Those groups contain 116,640 trajectories. This count describes the scope of the group refusals. The largest pre-cut excursion reaches 54.019 mV. The worst post-cut reserve to 300 mV is 17.42247 mV, with 298 mV reached no earlier than 1,422.14 ns. A faster comparator would leave the excessive pre-cut excursion intact.

A second [continuous recording](feed-HOLD.csv) uses the matching command with U801 held closed. The card draws 183.67 mA as the host demand falls. The switch must also recharge the socket capacitance. The 8 and 8.16 µF controls peak below 49.571 mV and 235.882 mA at U801. At the 13.756808 µF lower bank the mounted case reaches 53.752 mV and 256.006 mA. The altered loss case reaches 54.019 mV and 257.294 mA. Even 12 µF reaches 52.702 mV and 250.941 mA. Adding charge up to 34.788 µF on the same lower host reaches 62.512 mV and 298.116 mA. Retain the independent 244 mA ceiling. Admission of the small fixture does not imply clearance of the same pulse on a fully populated board.


For the [256 card survey](../../inspection/CARD_SAG.md) keep the independently enforced 244 mA peak and the measured absolute mismatch within 300 mV including uncertainty. The 50 mV prehistory is a further engineering control in this comparison. At the worst small-fixture endpoint the remaining 429.34 µV supports at most **214.67 µV per channel** if both channels use equal absolute error bounds and all other errors are already included. A 1 mV allowance on each channel would exceed that control. Keep out-of-band capacitance tests separate from the 8.00–8.16 µF loaded fixture. The [prior damping trial](../ten-mesh/WINDOW.md) illustrates why current and absolute voltage must both be checked through the transition, even if steady contact and idle-current drops fit.


### Charging through a closed switch

The [303-case sweep](service-HOLD.csv) retains the same 1.25 ms demand interval and records signed switch current, its timing, host and socket extrema, charging demand and time over the separate limits. All 32 simultaneous host and socket releases in the joint group meet both checks. Releasing the host alone while the socket still draws 183.67 mA exceeds both checks in 48 of 64 cases. All 56 same-temperature examples exceed the current check, including all 16 near 25 °C. At 25 °C with 21.67145 µF switched and 90 mΩ, the peak is 280.438 mA. Keeping loads and releases distinct matters when the rising host recharges the socket.

At V11960 with 1.01× host step and 90 ns fall, the 8 µF fixture meets both checks at the sampled 110, 125, 160, 180, 190, 200 and 206.5 mΩ values. At 90 mΩ, voltage clears but current exceeds the limit by 0.893 mA. At 210 mΩ the 50 mV budget is exceeded by 0.329 mV. At 13.75681 µF every tested resistance from 60 to 225 mΩ exceeds the current ceiling. Holding the switch at 206.5 mΩ and slowing the transition to 5 µs still leaves 10.471 mA and 3.432 mV deficits. A 25 µs transition clears both in this one load case. Neither 34.788 nor 54.632 µF clears both at 25 µs. Keep the original fast-edge tests and the measured peak constraints. The sweep gives no universal permissible resistance or slew, especially under component spread.


## Paired load steps

The [3,227 load steps](steps-HOLD.csv) all clear the controller, switching and pad checks in their prescribed profiles. The [limiting waveforms](corners-HOLD.csv) retain the location and direction of each bound. Voltage spares below are mV, relative to 3.255 and 3.455 V locally, 3.12105 V at the processor and a separate 3 mV warning pickup budget.

| Profile | Local low | Local high | Processor low | Warning spare |
|---|---:|---:|---:|---:|
| Rounded ten-year lower | 4.010 | 3.214 | 40.089 | 2.804 |
| Maximum direct charge | 13.322 | 12.882 | 53.783 | 2.913 |
| Exact 53, 38 and 12 µF | 3.249 | 2.491 | 39.371 | 2.899 |
| Retention 0.85 | 3.588 | 3.041 | 39.923 | 2.900 |
| Retention 0.70 | 1.329 | 0.796 | 37.355 | 2.898 |

Across the 64 groups the loaded processor, reference, supervisor and socket readings retain at least 37.354, 36.210, 37.837 and 113.840 mV respectively, with the socket low threshold at 3.005 V. The largest U801 peak in these paired commands is 224.544 mA. The independent host-only release above has a higher peak and remains required. The [capacitor currents](loading-HOLD.csv) reach 236.32 mA peak at C204 and 129.75 mA RMS at C179. The largest calculated series loss is 0.0332 mW at C179 from another operating point. Check actual ripple heating, dielectric and board temperatures including nearby inductors. The 0.70 retention rows still violate storage requirements.


### Package inductance and the small fixture

The [ESL control](esl-steps-HOLD.csv) uses the [model network sums](../k-esl-HOLD.csv) of 0.85 nH at each 1210 and 0.48 nH at C801. Nominal extra series inductance is 0.50 nH per element, with 2.25 nH in the low-loss stress. Six additional groups of 33 paired steps clear the model. The [separate host release](esl-feed-HOLD.csv) repeats all six with V11960, a 90 ns transition at 1.01× step and 183.67 mA continuing socket demand. At the 8.16 µF fixture, the two different resistances expose opposite sensitivities.

| Host and local condition | Current spare to 244 mA at 125 mΩ | Drop spare to 50 mV at 206.5 mΩ |
|---|---:|---:|
| Rounded lower 10-year | +1.7232 mA | +0.3135 mV |
| Same storage, low loss | −0.4820 mA | +0.0867 mV |
| Exact 53 and 38 µF | −0.3319 mA | −0.0436 mV |
| Joint 0.85 | −0.7234 mA | −0.1205 mV |
| Multiplicative 0.85 | −1.5791 mA | −0.2741 mV |
| Maximum direct charge | +32.1826 mA | +5.9104 mV |

The two 0.85 controls already lack sufficient unswitched charge. The exact floors and low-loss cases independently show why the ordinary 8.16 µF fixture result cannot be guaranteed at all electrical corners. The 300 mV and 800 ns limits still apply during opening. Determine the actual load split, timing, contact and switch temperatures, path losses and uncertainty with the corresponding physical power states.


## Replay

Run from E920. Supply the canonically sorted JSON from this alternative's [isolated geometry build](../k_native.py) for the full run. The quick audit uses the [record](record-HOLD.csv), stored matrices, model tables and signed checks.

```sh
python3 -B experiments/k-mesh/verify.py
"$CAM" -B experiments/k-mesh/verify.py "$variant/sorted.json" --full --jobs 2
```

Use `--electrical` in place of `--full` to retain the fingerprinted meshes, or `--panel` to isolate a calculation. Choices are `dc`, `reduced`, `spectral`, `starts`, `steps`, `opening`, `feed`, `service`, `recovery` and `esl`. The DC panel and the complete electrical replay also take the sorted geometry. The full replay compiles and solves in temporary directories and compares its outputs with the retained CSV files. All of these commands leave the supplied geometry and experiment unchanged.

