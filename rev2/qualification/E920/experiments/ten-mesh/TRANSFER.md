# Host unloading while the card remains active

**Engineering hold on both the 256 and mixed designs.** The card can continue to draw current while a large host load goes away. Current through U801 then supplies the load and charges the socket capacitors. The resulting feed peak exceeds 244 mA in some cases, even when the installed capacitor temperature agrees with the copper temperature. The rail difference sometimes exceeds the distinct 50 mV control. Reducing the switch resistance tends to reduce that drop and **increase** feed current. Moving R816 cannot resolve the effect.

## Which conditions apply

* The [issued simultaneous step](../../interlock/native_tracking.py) checks the positive gap and the current times 206.5 mΩ against 50 mV at switched capacitances of 8, 12, 34.632 and 34.788 µF. Its [load generation](../../auxiliary/experiment.py) switches both host and socket demand together. The [independent host step](../../interlock/socket_boundary.py) holds the socket load through the opening and checks the **immediate** pre-cut difference against 50 mV at 8.00 and 8.16 µF. Both historical checks remain.
* The [U801 supplement](../../inspection/CARD_SAG.md) and its [validator](../../inspection/card_sag.py) require 8.00–8.16 µF effective during the fall, 183.67 mA initial current, the 90–110 ns host transition and an error-inclusive **244 mA peak through U801**. Establish high impedance and low residual upstream current before setting the isolated sink. No 248 mA control runs through U801. The survey records the 50 mV comparison. The independent 300 mV continuous absolute difference, first −5 mV trigger, 800 ns isolation and A08 requirements all apply. Do not use the recipe's 1 mV per channel maximum error if the remaining control margin requires smaller errors.
* The [inrush step](../../auxiliary/pickup.py) applies 244 mA at the U801 input. The [ground and delivery calculations](../../auxiliary/consumer.py) include independent mounting and active write conditions. They do not establish the peak during an asynchronous release. The survey capacitance and uniform voltage swings above target cannot be silently substituted for the larger on-board condition. Keep every excess outside the fixture as a separate unresolved service challenge.
* The [TI TPS22917 data sheet](https://www.ti.com/lit/ds/symlink/tps22917.pdf#page=6), SLVSDW8B section 7.5, gives 160 mΩ maximum at 3.6 V and 200 mΩ at 1.8 V at the extended temperature corner, tested with 200 mA. The 25 °C 3.6 V typical value is 90 mΩ. These are discrete points. The data do not bound a minimum resistance, actual switching inductance, board return or the full joint temperature and current surface. The device has a [2 A continuous rating](https://www.ti.com/lit/ds/symlink/tps22917.pdf#page=1). The much smaller allowed feed in this design controls the electrical budget.
* The [earlier allowance](../../../E919/auxiliary/README.md) is 200 mΩ plus 6.5 mΩ of routing. The eight-port solver uses this bundle without separately extracting the switched output wires. The 17-port solver uses actual routed terminals. It keeps 206.5 mΩ **plus** routing as extra pressure. It also tests 200 mΩ with routing and lower values. RON and the 5 nH switch path are hypotheses for dynamic tests.

## Independent comparison

[Eight-port results](transfer8-HOLD.csv) retain the issued U151 switching equations. The `issued` group uses the original component, step, loss and phase profiles. The four 256 identifiers retain their 53 or 137.436 µF local and 38 µF remote allocations. Shift only the socket load release past the acquisition and keep the initial transition. The supply voltages are sampled at both ends of each solver interval and at interpolated values for all 27 original host-release offsets. The latter samples probe the loaded waveform immediately before a hypothetical cut. The [actual interruption study](README.md) independently applies a break and tests the ensuing veto.

For 256 V11920 at the 1 ms command and 206.5 mΩ, the distinction persists at the actual specified sample offsets. Time above the bound includes linearly interpolated partial intervals over the entire connected record.

| Switched µF | Host and card fall, mA / mV | Only host falls, mA / mV | Maximum at 27 offsets, mA / mV | Above 244 mA / 50 mV, µs |
|---:|---:|---:|---:|---:|
| 8.000 | 187.400 / 38.698 | 238.304 / 49.210 | 236.946 / 48.919 | 0 / 0 |
| 12.000 | 188.655 / 38.957 | 253.405 / 52.328 | 253.255 / 52.299 | 5.662 / 6.338 |
| 34.788 | 225.894 / 46.647 | 303.105 / 62.591 | 302.740 / 62.512 | 21.480 / 22.035 |

The additional [17-port trial](transfer17-HOLD.csv) applies the same capacitor sums as the companion eight-port tests, with actual mixed wiring, lower-loss local parts and separate switched terminals. The [matched pairs](transfer-paired-HOLD.csv) match load magnitudes, temperature settings, capacitor sums, timing and switching conditions. Impedance distribution, package losses and observation points differ, so their differences are joint effects. `minimum` uses 53.61784 and 42.74028 µF direct, `upper` uses 143.676 and 122.524 µF. Both include hot-controller pressure. The `paired` comparisons recover all eight unmodified load allocations from the [feed calculation](feed-HOLD.csv) to within 1 µA and 1 µV. In the remaining `mid` and `independent` comparisons, distributing the capacitance differently between C803 and C817 moves the peaks by less than 0.100 mA and 0.025 mV.

* With 12.62458 µF switched at the lower bank and a nominal 100 ns host release, the peak pair reaches 251.040 mA / 51.841 mV with eight ports and 250.742 mA / 52.660 mV with 17. With 31.668 µF at the matched upper bank, the corresponding pairs reach 244.750 mA / 50.541 mV and 244.451 mA / 51.342 mV. The `independent` case loads the maximum 34.788 µF at the minimum direct capacitance with a 101% host step. This may require different temperatures or histories. The maxima are 298.906 mA / 61.724 mV and 297.835 mA / 62.451 mV.
* During the quiet interval 195–155 µs before the end of the host transition, the 17-port `paired` histories stay within 183.719 mA and 38.754 mV. Releasing the host loads and card demand together also keeps the envelope inside the controls. A quiet snapshot alone misses the mechanism.
* The `same` group uses the same temperature label for capacitor and conductor. At 25 °C with 14.133 µF switched, 90 mΩ and 101% release, the mixed V11960 result reaches 266.174 mA and 24.60 mV. At 125 °C with 12.730 µF and 200 mΩ it reaches 251.799 mA and 51.24 mV. This addresses physical coincidence of the two temperatures. It does not establish that every selected loss, age, bias and controller extreme occurs on a real assembly.
* R816 sits in the 40.7 kΩ / 10 kΩ card monitor. With the 3.46 V limit, replacing 40.2 kΩ by 40.7 kΩ reduces the complete divider current by about 0.680 µA. The `R816` control charges this difference directly. With 17 terminals at `minimum` the shift in peak drop is only −0.143 µV. The monitored threshold still matters after loss. Do not change this component to address the pre-cut transient.

## Service input and matched temperatures

The earlier four controller rows force 4.55 V. [256](transfer-service8-HOLD.csv) and [mixed](transfer-service17-HOLD.csv) also use **4.70, 4.84 and 5.10 V**, the nominal 457.93 mA host change over 100 ns and a 183.67 mA load through the release. Both retain the full 1.25 ms command. The `middle` profile uses 750 kHz, 6.80 µH, zero static sign, 5 mΩ and 0.7 nH grouped ESR and ESL for the reference components. The `slow` sensitivity uses 570 kHz, 8.16 µH and the high reference. Both retain the extra shunts from the route study, and both use the 17-port package loss assumptions on the mixed plate. The sheet resistance scales are 0.542, 0.78 and 1.10 for −40, 25 and 125 °C. Converter switches use the inherited temperature bounds.

For this check, use the 100 kHz, 3.46 V manufacturer model, no additional loss for age, the center capacitance at room temperature and the +10% tolerance sensitivity at the other endpoints. The small bypasses retain their adverse derating. Use 80% of the C801 estimate in [the bank model](../banks/model.py). Evaluate both the associated switched allocation and the independently imposed 8.16 µF survey. Assumed switch resistances are the values in `RON_mOhm`. The 256 representation includes 6.5 mΩ route in the series term. The mixed treats the actual copper separately.

The 24 issued cases and all 36 mixed cases that meet **all three capacitance floors** with their own ceramic totals exceed 244 mA even at the sampled cut offsets. With 8.16 µF forced instead, nine issued cases and zero mixed cases exceed 244 mA in this particular service selection. The lowest headroom at the two observed ports relative to 3.005–3.455 V is 44.16 mV for 256 and 44.19 mV for the mixed model. This is an exposure with ordinary load and in-range input. It does not establish the behavior of a particular lot or verify all supervisor and switch conditions.

At 25 °C, 4.84 V, `middle`, the 256 bank is 61.495 + 38.840 µF direct and the mixed bank is 79.905 + 63.399 µF direct. No additional media storage is used in the ceramic rows.

| Board | Switched µF | Switch mΩ | Maximum mA | At cut offsets mA | Maximum mV |
|---|---:|---:|---:|---:|---:|
| 256 | 15.404 | 90 | 277.933 | 274.542 | 26.822 |
| 256 | 15.404 | 155 | 267.251 | 267.170 | 43.161 |
| 256 | 8.160 | 90 | 248.914 | 248.809 | 24.026 |
| 256 | 8.160 | 155 | 240.452 | 238.143 | 38.833 |
| Mixed | 18.469 | 90 | 262.464 | 262.302 | 24.255 |
| Mixed | 18.469 | 155 | 254.290 | 251.910 | 40.040 |
| Mixed | 8.160 | 90 | 230.579 | 230.545 | 21.378 |
| Mixed | 8.160 | 155 | 224.965 | 223.272 | 35.474 |

## Electrical constraints and counterexamples

[Eight-port](remedy8-HOLD.csv) and [17-port](remedy17-HOLD.csv) sweeps retain a 1.01 × 457.93 mA host increment in the adverse 4.55 V V11960 pressure. They vary one cause at a time. The `actual256` rows additionally force original cold, room and hot capacitances at the same losses and their matching plate temperatures. These can miss the bank minima. Do not give them credit as accepted assembly values. In [the limit table](transfer-limits-HOLD.csv), `first_accepted` is the smallest tested fall time or largest tested capacitance, load or step passing the selected guard. `next_adverse` is the neighboring failure and a blank records absence of a crossing. Read `monotonic` before using a bracket. The `joint` control requires below 244 mA **and** below 50 mV directly. The `historic` column also applies the previous 206.5 mΩ × peak control. `threshold_current_mA` is the setpoint change needed at a fixed calculated charging current. The actual `card` sweep checks the resulting dynamics instead of assuming the charge stays fixed.

At the minimum mixed capacitances on the direct rail, with 90, 200 and 206.5 mΩ imposed in turn, these are the common tested limits for `joint`. The two current columns vary the card load or the host excursion separately at 90 ns. The fall-time column stretches only the end of the host step, retaining the rising edge and target plateau. Every case uses the same continuously clocked controller. The load fall-time examples do **not** meet the survey recipe.

| Solver ports | Switched µF | First common fall µs | Largest card mA | Largest host change mA |
|---:|---:|---:|---:|---:|
| 8 | 12.625 | 15 | 155 | 343.448 |
| 8 | 34.788 | 50 | 90 | 171.724 |
| 17 | 12.625 | 15 | 155 | 343.448 |
| 17 | 34.788 | 80 | 90 | 171.724 |

With 17 ports and 206.5 mΩ plus routing, the 12.625 µF, 10 µs exposure reaches 244.006 mA and 51.263 mV. At 15 µs it reaches 237.397 mA and 49.892 mV. At 34.788 µF, 50 µs still gives 240.358 mA and **50.516 mV**. At 80 µs both clear at 219.596 mA and 46.205 mV. With 8 µF and a 90 ns release, 90 mΩ leaves only 0.205 mA while 60 mΩ exceeds the current limit by 6.648 mA. The largest passing switched capacitances on the 17-port pressure row at 90, 125, 160, 200 and 206.5 mΩ were respectively 8.00, 8.16, 9, 10 and 8.16 µF. None reaches the 12 µF minimum.

## What to measure on the host

Let `H` be the local C801 voltage, `J` the J801 socket voltage and `U` the capacitance-weighted mean of the internal switched storage voltages. Write `D = H − J` and `η = J − U`. The KCL bound for held current `I` and total effective switched `C` is

    C × dU/dt = I_feed − I
    s = (244 − I) / C
    H(t+δ) − H(t) ≤ s δ + 50 − D(t) + η(t+δ) − η(t)

Use mA, µF, µs and mV. The last inequality follows by integrating the first and applying the positive 50 mV limit at the end. The independent continuous absolute-gap test still applies. At 183.67 mA, `s` is 7.541, 7.393, 4.779 or 1.734 mV/µs at 8, 8.16, 12.625 or 34.788 µF. A limit on **internal** slew does not give the same unconditional limit on H. The physical host margin depends on the initial drop and on the change in ESR, ESL and copper voltage. A negative host allowance can mean the available headroom is already exhausted.

[256 slew](transfer-slew8-HOLD.csv) and [mixed slew](transfer-slew17-HOLD.csv) use both endpoints of every integration interval near release. For each elapsed time the delayed value comes from interpolation. The `tight_` fields and margin apply where the inequality is closest to failure or most negative. The maximum positive slew and maximum mean current are separate extrema. The 336 comparisons check 0.1, 1, 4, 10, 20 and 40 µs intervals. Trapezoidal integration of actual feed current minus demand reproduces the capacitor state change to within 0.079 µV in this panel.

In the 17-port pressure at 12.625 µF and 206.5 mΩ, the worst 4 µs interval has 5.522 mV/µs host rise against 4.512 mV/µs allowed by the endpoint budget. The shortfall is 4.037 mV. At 34.788 µF, the adverse 10 µs interval rises 3.604 mV/µs against 1.257 mV/µs, a 23.464 mV shortfall. Conversely, at 25 °C and 4.84 V with the 90 mΩ switch, the 256 model reaches 277.57 mA averaged over 1 µs without exhausting the 50 mV condition. A positive interval margin alone cannot clear the peak current gate.

Acquire the source and socket differentials, U801 feed, load current and actual closed-path impedance before the interruption. Record the signed host transition with the complete timing window and channel uncertainty. Use effective assembled and loaded capacitance and bound the change of `η`, or independently prove the voltage and current limits at the actual terminals. Preserve the higher-capacitance operating cases and the full fixture profile. No change to firmware, pass criteria, switch population or fixture procedure is authorized.

## Replay

From E920 run `python3 -B experiments/ten-mesh/transfer.py`. The [receipt](transfer-record-HOLD.csv) also binds the [mesh and controller inputs](record-HOLD.csv). With the scientific interpreter and C++ compiler, `"$CAM" -B experiments/ten-mesh/transfer.py --full --jobs 2` rebuilds and exercises both controllers and the charge integration. The mixed copper matrices come from the [main replay](README.md). Every output remains **HOLD**.

