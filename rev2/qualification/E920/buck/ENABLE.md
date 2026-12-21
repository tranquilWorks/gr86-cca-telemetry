# E9.20 · isolated R126 substitution control

**This control reproduces the supplied E9.19 circuit with only R126 changed.** The issued E9.20 circuit uses the R126 correction and a revised U123 network. For acceptance use [the current input evaluation](INPUT.md), [issued R126 replays](gate/independent-EN-HOLD.csv) and [the bench procedure](COUPON.md).

Within this control fit only R126 as [CRCW06032K00FKEA](https://www.lcsc.com/product-detail/Chip-Resistor-Surface-Mount_Vishay-Intertech-CRCW06032K00FKEA_C844924.html), 2.00 kΩ. The control retains R166, R901 and R902 at 2.20 kΩ. R166 is separately changed to 680 Ω for [the different 3.3 V controller](../auxiliary/README.md). The [LM76002-Q1](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) needs EN between 0 V and local VIN during operation. Apply the absolute −0.300 V to VIN + 0.300 V envelope at all times. Evaluate every saved integration point, including the fall below 3.5 V. Absolute and recommended checks remain separate.

## Comparison

[Independent replay](independent-EN-HOLD.csv) rows 0 and 2 use 16 V, 64 µs, 12.5 ns maximum step, C132/C134/C135/C141 of 1530/940/20.68/940 pF, R140 at 663 kΩ, 0.8 V threshold and KP 0.06. Changing only the high R126 corner from 2255 to 2050 Ω reduces EN above VIN from **305.140 to 280.496 mV**. The two legacy controls fail. All 538 candidate rows clear both voltage checks. The **minimum absolute margin is +15.692 mV**, the minimum operating margin +5.697 mV. The [105 imposed dense tails](dense-HOLD.csv) now have +19.497 mV minimum absolute spare. [Shared-solver replay](tail44-HOLD.csv) confirms the four previously failing rows.

These tests cross four capacitor signs independently with both R126 and R140 signs, plus the 0.8–2.4 V Q121 threshold sensitivity, drain leakage through 30 µA, ±200 nA EN loading, KP 0.04–0.10, differential junction charge, deglitch timing, sink current and 1–200 µs retries. They include a ±4% installed resistance allowance in addition to the original ±2.5% study. The [wider slew controls](slew-HOLD.csv) still show an operating violation under faster forced collapse. The imposed local slew contract remains ≤0.25 V/µs fall and ≤0.020 V/µs rise. Installation must also meet the voltage limits directly, since a slew bound alone cannot establish the full waveform.

The [R126-only loaded inlet](r126-only-HOLD.csv) and [plus 1 mA upstream monitor allowance](coupled-HOLD.csv) each cover 18 cases at 6.02875 W converter input demand and 0.9 A display. The latter gives ≤0.202251 V/µs fall, ≤0.018957 V/µs rise, ≥9.658 mV to ground and ≥9.516 mV to local VIN while powered. The worst D101 spare above its 20 mV reserve is +5.823 mV at the 700 mV ceiling. Loaded peak is 718.188 mA and 55–64 ms RMS is 551.759 mA. Preserve the [inlet](inlet-HOLD.csv) and [power ceiling](ceiling-HOLD.csv) controls. The 12.2 V source with assumed wiring fails the F1 installation floor. The 12.6 V source clears the tested installation cases. Spike, reverse and off-product sensitivities remain exclusions pending physical protection evidence.

The [distributed input](vin-route-HOLD.csv) resolves a provisional R812 tap, U121.21, C121/C122/C123/C129 and Q121 gate-drive branches. The added resistance reveals small but very fast local VIN changes when the behavioral source instantaneously changes load. The unchanged absolute and recommended EN limits pass these controls. The pointwise **VIN slew** limits fail. The [finite-current model](vin-transition-HOLD.csv) and [refinements](vin-resolution-HOLD.csv) assess sensitivity only. The [engineering assessment](INPUT.md) retains an open gate on the true waveform.

## DC and temperature

The [±4% DC study](thresholds4-HOLD.csv) bounds pickup at 6.893–7.295 V and falling detection at 6.439–6.690 V. After release, the 2.4 V Q121 sensitivity leaves ≥64.414 mV above 1.25 V. At 16 V, the off-leakage estimate is ≤113.435 mV and the separate supervisor-low bound 250 mV. The 40/60 V controls exceed dissipation limits. No sustained operation is allowed there.

* [Vishay D/CRCW e3](https://www.vishay.com/docs/20035/dcrcwe3.pdf), document 20035, 14 April 2026, lists 125 mW at 70 °C for 0603 and 155 °C maximum film temperature. At a 125 °C local ambient sensitivity a linear derating gives 44.118 mW versus 40.6445 mW at R126. Verify rating, local heating and drift on the installed board. At ±1% initial, 100 ppm/K over 125 K and 1% aging sensitivity, the ±4% sweep leaves 0.75 percentage point for additional changes.
* [Diodes BSS123Q](https://www.diodes.com/datasheet/download/BSS123Q.pdf), DS43455, uses a 417 K/W test board. The 53.676 mW static screen at 16 V raises the junction by 22.4 K there. At 125 °C local ambient this leaves about 2.6 K to 150 °C. Verify actual copper, transient dissipation and leakage. The bounded MOS parameters are sensitivities, without a guaranteed hot transfer curve.

## Replay and remaining gates

From this directory run `python3 -B -c 'import verify as v; v.analog(v.HERE)'`. For a new ngspice 39 run set NGSPICE to the executable and run the following on a scratch volume.

~~~sh
work=$(mktemp -d)
for study in protection enabled dense intermediate pull tolerance inlet coupled
do
    python3 -B "$study.py" "$work" "$work/$study" > "$work/$study.log" || exit 1
done
for table in "$work"/*-HOLD.csv
do
    cmp "$table" "$(basename "$table")" || exit 1
done
~~~

Production remains on HOLD. Measure actual Q121 response, resistor drift, delay, clamp, cable impedance, contact bounce, slow ramps, retries, load discontinuities and shutdown at the pins on a common clock. Include probe error, bandwidth, ground displacement and temperature. The smallest modeled spare is only a few millivolts. The coupled study budgets an upstream load. Board interconnect, transient loading and the circuit that creates that load require independent confirmation. Solver agreement on the enable test cannot establish safe final-command timing, reverse protection or first-article clearance.
