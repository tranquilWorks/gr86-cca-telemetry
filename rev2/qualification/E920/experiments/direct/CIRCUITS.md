# Circuit screens and component assumptions

All calculations refer to an unbuilt branch. Independent signs are used where the data do not establish correlation. A positive result on assumed parameters is a target for measurement. The orderable identifiers below specify electrical examples only.

## LM5165-Q1

The [TI SNVSAJ3C tables](https://www.ti.com/lit/ds/symlink/lm5165-q1.pdf#page=5) distinguish DRC VSON from DGS VSSOP. Use **LM5165QDRCRQ1**, the adjustable DRC. Its operating input is 3–65 V. Apply the electrical limits at the stated conditions, generally 12 V input and −40…125 °C junction. The 150 °C operating ceiling does not extend those limits. The output divider calculation includes ±100 nA as a pressure from the 1 V FB test. Independently sign both resistors. The signed resistor limits are design targets. The 850 ppm screen follows the installed 2 ppm/K precision-resistor allowance on R1401, with 2350 ppm as a wider comparison. Neither sign model establishes tracking over line.

* **PFM.** Ground RT and ILIM. Use the full 220–264 mA peak range, 100 mA output rating and the 1.205–1.246 V outer FB limits. Those already include hysteresis. The nominal 10 mV band corresponds to 40.9 mV at 5 V. A further 4 µs sleep delay at 85 mA costs 1.97 mV for 172.802 µF. [Packet sensitivities](packet-HOLD.csv) distinguish an entire triangular stroke from just the energy remaining in L at turnoff. At 10–16 V the full stroke costs up to 21.91 mV on the large bank, without ESR. These are separate phase tests. At 24.9 kΩ ILIM the 75 mA PFM rating falls short of the 85 mA requirement.
* **COT.** Ground ILIM for 150 mA output. Only the lower 1.205–1.241 V reference applies. The silent case gives the converter perfect ripple cancellation. In the ordinary resistive implementation 20 mV at FB requires about 82 mV p-p at the rail. For a triangular ripple, TI Eq. 15 requires series resistance ≥0.020 × Vout / (1.223 × ΔI). TI's 133 kΩ example quotes 220 kHz in the figure and 230 kHz in the text. Both frequencies are in the [loaded bank screen](bank-HOLD.csv). With 220 µH at 230 kHz, diagonal copper, two 47 µF polymers and C1406/C1407/C502, the in-phase FB estimate is only **0.23–1.65 mV**. This uses the real part of the bank impedance at the fundamental and ignores ESL. A resistor behind bypassed branches will not impose the full ripple. A separate injection network would need its own startup, stability and feedthrough proof. Even a perfect one leaves the hot DC miss. See [TI §§7.3–7.4 and 8.2.1](https://www.ti.com/lit/ds/symlink/lm5165-q1.pdf#page=16).

### Current and magnetics

[Cycle-limit screens](switch-HOLD.csv) use the larger of the zero-start 180 ns minimum pulse and the upper threshold plus VIN × delay / L. TI gives 100 ns comparator delay after leading-edge blanking. Neither a guaranteed maximum total delay nor a warranted blanking interval was found. The blind pressure starts at the threshold and adds another 180 ns before the assumed delay. This deliberately pessimistic COT case differs from PFM, which returns to zero current.

| Example at 16 V | Vin/L peak test | Implication |
|---|---:|---|
| 220 µH reduced to 123.2 µH, 100 ns | 277.0 mA | 300.4 mA with the extra blind interval |
| 47 µH reduced to 26.32 µH, 100 ns | 324.8 mA | 434.2 mA with the extra blind interval |

Both reductions stack −20% tolerance and 30% inductance loss. The [TDK CLF6045NIT-221M-D](https://product.tdk.com/en/search/inductor/inductor/smd/info?part_no=CLF6045NIT-221M-D) lists 864 mΩ maximum DCR and 470 mA at the 30% change criterion. TI's [744053221 example](https://www.ti.com/lit/ds/symlink/lm5165-q1.pdf#page=22) has much less saturation headroom at 290 mA. The [Coilcraft LPS4018-473MRC](https://www.coilcraft.com/en-us/products/power/shielded-inductors/ferrite-drum/lps/lps4018/lps4018-473/) lists 650 mΩ maximum and 560 mA at 30% drop at 25 °C. Require hot L, current and fault energy at the actual frequency. The TI 47 µH example is a different PFM application.

[47 µH trials](compact-HOLD.csv) try RT 57.6 kΩ or 47.5 kΩ for 500 or 600 kHz per TI Table 7-1. At 16 V, 26.32 µH and 600 kHz, nominal CCM ripple approaches 220 mA, putting the 85 mA valley below zero. Negative valleys flag a change of mode. The CCM estimate then cannot certify available current. At the 45.03 V pressure, 600 kHz already asks for less than the typical 180 ns minimum on-time.

[Input charge windows](uptake-HOLD.csv) integrate high-side current in a boundary-mode pulse with immediate retrigger. The peak is the 264 mA endpoint plus the rising-slope delay. The worst 1 µs ends at a ramp tip when the period exceeds 1 µs. In the 8–16 V tests, peak, maximum cycle mean and maximum moving mean reach 430.49, 93.91 and 261.58 mA respectively. These omit gate drive, commutation spikes, parasitics and startup overlap. Review pulses with unphysical peak or saturation separately. They cannot extend the rating.

### Launch and warm return

[Charge accounting](charge-HOLD.csv) preserves the 172.802 µF rail and 5.095 V target. Charge from zero requires 880.426 µC. The [oil timing sequence](../../buck/OIL.md) assigns 10 ms to this stage, including regulator settlement. Deferring most demand until regulation is credible on a clean start with controlled U501 timing. It is unproved after a partial reset. The 2.070 mA external allowance before 3.90 V is separate from the feedback burden.

| Mode | With demand deferred | With 85 mA at 3.90 V | Constant ramp time needed for the latter |
|---|---:|---:|---:|
| PFM at 100 mA | 9.002 ms | 20.657 ms | 58.695 ms |
| COT at 150 mA | 5.957 ms | 7.737 ms | 13.545 ms |
| Tracker at 150 mA | 5.973 ms | 7.749 ms | 13.545 ms |

The first two columns are optimistic piecewise current ceilings. TI's 900 µs floating-SS example would ask 978 mA of displacement current. It must be limited or slowed. With 62 nF ±2% installed and an assumed 8–12 µA spread around 10 µA, [Eq. 8](https://www.ti.com/lit/ds/symlink/lm5165-q1.pdf#page=19) gives 6.251–9.759 ms. A [47 nF C0G](https://www.digikey.com/en/products/detail/kemet/C1206C473F1GECAUTO/16679977) and [15 nF C0G](https://www.digikey.com/en/products/detail/kemet/C0805C153F5GACAUTO/11676413) are possible parts. [CSS sweep](slope-HOLD.csv) leaves 6.95 mA COT spare at the fast corner only with load deferred, and only 241 µs settlement at the slow corner. The [F1 clock](clock-HOLD.csv) preserves the separate 930 ms entry, 2757.082 ms FLT and 3 s validity cuts. The last cut's reserve is not available to extend the first two.

## Linear alternatives

The [TPS7B8250QDGNRQ1](https://www.ti.com/lit/ds/symlink/tps7b82-q1.pdf#page=4) is the simpler 3–40 V, 300 mA fixed path. Its 1–200 µF, 1 mΩ–5 Ω effective range needs a mounted check including U501 connection. The 4.925 V low corner leaves 20 mV for losses. The 310–690 mA current-limit test at 90% output cannot enforce the 480 mA launch bound.

The [TPS7B4254QDDARQ1](https://www.ti.com/lit/ds/symlink/tps7b4254-q1.pdf#page=5) can instead track a [REF3425QDBVRQ1](https://www.ti.com/lit/ds/symlink/ref34-q1.pdf#page=5) supplied from +5V after R128. Set the top to 4.99 kΩ + 49.9 Ω and bottom to 4.99 kΩ. The nominal gain is 2.01. TI requires 47 nF OUT–FB, 10–500 µF output and 1 mΩ–10 Ω ESR with the divider.

* The [signed column](linear-HOLD.csv) adds ±0.05% reference, 6 ppm/K over 165 K by the box method, 15 ppm/V over 2.55 V, 30 ppm/mA over 0.1 mA and 500 or 2000 ppm assumed drift. It extrapolates the tracker's ±4 mV direct-connect accuracy and ±0.5 µA bias pressure to divided feedback. TI specifies the former with FB directly tied to OUT and gives the latter at 5 V. Verify both at 2.5 V and the loaded gain. The wider 2350 ppm arms and 2000 ppm reference drift leave +19.254 mV. At 1.25% arms that becomes −33.067 mV.
* Built-in soft start has no applicable upper peak here. The 151–520 mA limit is at a 5 V reference and a short. Show a controlled 6–10 ms ramp, especially with retained U501 charge. The 260 mV dropout test at 100 mA and ADJ ≥4 V does not establish this divider's dropout. Verify UVLO and all startup and release excursions.
* Reference output needs 0.1–10 µF. Shutdown gives high impedance. Discharging even 0.1 µF from 2.5 V to 0.67 V in the remaining 2.7 µs would need about 20.5 Ω or less. A permanent resistor demands 122 mA against a 10 mA reference. An isolating ADJ switch and active low hold would need their own break timing, bias, injection, ramp and unpowered evidence. Keep the reference off the already constrained 3.3 V budget.
