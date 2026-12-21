# E9.20 · 5 V regulator and recorder supply

**Engineering candidate. Both 25-board lots stay on HOLD.** The proposed circuit corrects the known R126 tail and R128 startup failures in the specified numerical tests. The smallest voltage margins are millivolts. The instantaneous inlet slew, severe fault pulses, installed impedances, chip behavior and heat transfer require further evidence. A test that reproduces an old failure provides a control, never a release decision.

[Issued margins](issued-HOLD.md) · [Netlist bindings](bindings-HOLD.csv) · [Input and shutdown](INPUT.md) · [Thermal and fuse study](../thermal/README.md) · [3.3 V controller](../auxiliary/README.md) · [Media isolation](../interlock/README.md) · [Bench gates](COUPON.md) · [Replay](REPLAY.md)

## Circuit

| Item | Fitted change and purpose |
|---|---|
| U121 | Keep the [LM76002-Q1](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) in forced PWM with C138 = 22 nF and the 10 kΩ to 2490 Ω + 15.8 Ω precision ratio. Check 440–560 kHz. Retain the wider historical clock stresses. |
| Enable | Use 2.00 kΩ at R126. Alter the [supervisor feed, divider, hysteresis and timing](INPUT.md) so that the independent SD inhibit can act before loss of regulation. |
| L121 | [Würth 7443551221](https://www.we-online.com/components/products/datasheet/7443551221.pdf), 22 µH, in the existing HCI1365 outline. This reduces winding ripple and transfer excursions. The application restrictions need written manufacturer disposition or a qualified replacement before ordering. |
| C139 | [CGA3E2C0G1H390JT0Y0N](https://www.lcsc.com/product-detail/C445758.html), 39 pF C0G. The retained comparison shows that 68 pF can miss the gain floor. |
| C131 and C136 returns | [WSLP0603R0470FEA](https://www.vishay.com/docs/30122/wslp.pdf), 47 mΩ at R131 and R136. Preserve both polymer reservoirs with independent returns. |
| T to X | [WSL1206R0390FEA](https://www.vishay.com/docs/30100/wsl.pdf), 39 mΩ at R128. Split supplies to R151, R401 and the sensor and analog taps. Recheck voltage after the increase in DC loss. |
| Y bypass | Add 22 µF [MCAST32MSB7226KPNA01](https://ds.yuden.co.jp/TYCOMPAS/ap/detail?pn=MCAST32MSB7226KPNA01&u=M) at C175 and 33 mΩ WSLP0603R0330FEA at R176. Keep C151 and C162. The added damped branch reduces ripple coupled back through R128. |
| U151 | [TPS57112C-Q1](https://www.ti.com/lit/ds/symlink/tps57112c-q1.pdf), 232 kΩ at R175, 10 nF soft-start, C179 and the revised compensation and ratio. Check 570–1090 kHz, including startup frequency division. The former [external clock study](../controls/117/auxiliary/CONTROL.md) is archived. The fitted controller has no U156. |
| Sensor excitation | [TPS3808E-Q1](https://www.ti.com/lit/ds/symlink/tps3808e-q1.pdf) at U1402 with R1405 and R1406, each 180 kΩ. Delay U1401 by 12–28 ms after valid core power and sense. Every eligible restart must re-arm. This separates a 428.7 mA excitation from initial rail charging. |
| Power shed | Retain the 4.70 Ω R165. Add R184 in parallel. Isolate the card bus through the independent monitor and inhibit path. Check [reset, discharge and clock handoff](../auxiliary/README.md) separately. |
| SD | Fit two 4.7 nF KEMET ±1% automotive flexible-termination capacitors at C802/C805. Keep the 110 ms worker delay and a requested 320 kHz initialization clock. Preserve the 180 mA immediate card load during the full voltage ramp. |

## Fault reproduced and corrected

The [unchanged independent E9.19 probe](independent-R128-HOLD.csv) places 22 mΩ between T and X, 16.44 µF at X and 28 µF at P. At 16 V and 5 ns steps it records 932.422 mA raw and **932.815 mA inclusive**. The write interval alone peaks at 917.171 mA. The 10 ns and 15.713 V alternatives also fail. A 35 µF P-only change leaves 1.67 mA. The new circuit instead combines the larger winding, physical shunt, return damping, routing, Y storage and sensor timing.

[The switched solver](switched.cpp) and the [issued circuit overlay](input_tps.py) put the 10 mA uncertainty once into the physical demand. The shunt decision uses the absolute instantaneous current, including local bypass displacement, plus the separate divider current. The write-window channel, complete cycle average, SD peak and core peak retain separate limits. The [acceptance checks](recorder.py) keep the original demand channel too.

* Require every transfer channel ≤930 mA, winding ≤1.25 A, P/A/S/T within 4.9005–5.0995 V, no unqualified pulses and no rejected switch pairs. Keep the signed current, startup, shutdown, KCL, timing and prebias checks.
* During loaded CORE operation require X ≥4.84 V and Y ≥4.67 V, each plus 30 mV. Require the independent SD floors of X ≥4.65 V and Y ≥4.60 V. Verify U403 ≥4.83 V and U1401 ≥4.68 V. At U151 require Y ≥4.67 V at enable, ≥4.58 V through charging, ≥4.70 V in loaded service and ≤5.10 V.
* The 64-row [mixed design](input_mix.py) exercises every pair of its two-level factors in all four combinations. An additional 48 cases per width reinject the independent P/X values, two line voltages, hot/cold copper, both phases, both secondary clock extremes and one through three attempts. A pairwise design cannot exhaust higher-order interactions.
* The [controller startup sweep](pwm80-tps-HOLD.csv) includes both published 2 and 2.2 µA SS values, 1–3 µA installed hypotheses and 4 and 6 µA abuse. It reconstructs charge from positive voltage increments and uses the higher endpoint voltage in each energy step. The 0.4 V track and 1.1 V handoff interpolation, absence of early PWRGD filtering, mode changes and ripple are assumptions. Use the separate [secondary evidence](../auxiliary/README.md) for regulation, stability and current-limit behavior. An interpolated demand waveform cannot qualify the silicon.
* The [recovery sweep](pwm80-recovery-HOLD.csv) checks interruptions, restoration, chatter, retained storage, timer restart and extra shutdown delay. It preserves the previous 5.15 Ω stress alongside the 2.162–3.410 Ω paired shunt. Keep 30 µs handoff and 295 µs combined delay and demagnetization stresses. Direct off-rail and I/O rebound checks remain separate.

## Loads and capacitance

The [arithmetic comparison](load-HOLD.csv) retains 868.026 mA alongside the revised 869.026 mA and 870.696 mA stacked upper load. That comparison cannot bound transients. The issued time-domain tests separately include +3 mA logic plus the socket bleed, 240 mA processor/radio, 235 mA other logic, 180 mA card and 85 mA sensor demand. In addition to the base backup allowance they impose 1 mA Y enable burden, 470 µA C162 leakage and 600 µA R413 lifetime sensitivity. The extra 4 µA bleed remains. The 253 mA startup case includes 3 mA more Y loss. At 4 and 20 mA startup use 35 mA extra, and at 71 mA use 23 mA extra. Use 23 mA during CPU idle before access. Measure actual minimum efficiencies at the real load points, particularly the forced-PWM no-load and charge intervals. Retain the [adverse forced-current controls](CORE.md).

Verify **differential** capacitance for dynamic regulation and **integrated charge** for startup. Preserve 197.056, 207.682 and 232.456 µF secondary upper challenges, timing and independent charge failures. The initial slope, prebias, actual crossover, load timing and peak demand must fit the waveforms. An unbounded slope or simultaneous demand outside the witnesses requires a new test.

* Keep the C127/C128 TDK pair with 16.5, 39.6 and 97.02 µF combined and the extended 13.2–102.96 µF controls. The [C140/C1401](https://product.samsungsem.com/mlcc/CL32B226KAJNNN.do) pair needs 28–68.64 µF effective. At 0.90 initial, 0.85 temperature and 0.90 aging multipliers, 28 µF needs 92.43% DC-bias retention. The [15.4 µF stress](envelope-HOLD.csv) retains 32 misses. Obtain bounded lot and environmental data.
* The [Panasonic 16SVT100M](https://industrial.panasonic.com/ww/products/pt/os-con/models/16SVT100M) pair spans 160–240 µF initially and 128–288 µF in the extended study. Keep each complete arm ≤98 mΩ, including the 44.18–49.82 mΩ return, polymer ESR, tracks, solder and ground. A 24 mΩ catalog point at 100 kHz cannot guarantee the full temperature and frequency domain.
* Test independent Y bulk 376–564 µF, ceramic 8.127–36.2232 µF and C175 7.7–34.32 µF. Use C162 component ESR ≤80 mΩ across the sampled application envelope. Preserve the 100 and 120 mΩ sensitivities, +1 and +10 mA logic controls and internal terminal-current checks. Verify the C175 arm at 2–16 nH and 35–65 mΩ total, including 31.02–34.98 mΩ R176.

## Native copper and loop checks

The [positive terminal matrix](pwm80-terminals-HOLD.csv), [ground matrix](pwm80-returns-HOLD.csv) and [direct branch budget](pwm80-budgets-HOLD.csv) test the issued artwork at the alternate width limit. See [both widths and measured minima](issued-HOLD.md). The ground calculation merges electrically contiguous pours before applying process erosion. The [seam controls](pwm80-seam-HOLD.csv) show the false gaps that arise if those fills are eroded separately. No DC mesh proves AC impedance or current crowding at a switch edge.

* P is the L121 output, A and S are the two ceramic stations, S carries the feedback pickoff, T is the upstream R128 pad, X the load side and Y the isolated U151 input. Require P-to-T ≤2.5 mΩ, R128 plus joints ≤43.24 mΩ and the modeled T–X link within 36.66–45.34 mΩ. Include the shared drop once. Require ≤1.5 mΩ X mutual, ≤55.5 mΩ GPS feed, ≤35 mΩ U403–U401 feed and 141–230 mΩ for X–Y.
* Require 10–110 mΩ for the sensor branch and 0.96–1.10 Ω for the analog arm. The 0.94 Ω component sensitivity can miss the lower bound on cold copper. A 59 mΩ C175 local term can exceed the 65 mΩ total. Keep those controls, including AC and switched overlays. Require a substantiated installation with ≥0.96 Ω and ≤55 mΩ for the respective local terms, with a separate check of both complete branches.
* [The AC solver](input_network.py) includes connected and isolated rails, divider pickup, copper and return transfer. Its control model uses estimated delay, compensation and transconductance. Require one unity crossing, ≥45° phase margin, ≥6 dB gain margin, crossover ≤0.10 of switching frequency, zero unstable closed-loop poles and stability at +6 dB. Negative-axis and absent crossings remain explicit. High arm ESR still fails. Qualify U121 and U151 injection response on the actual assembly.

## SD host ramp and recorder timing

The [TPS22917 table, SLVSDW8B p. 7](https://www.ti.com/lit/ds/symlink/tps22917.pdf#page=7) characterizes a 1 µF, 10 Ω fixture at 25 °C. Its footnote defines SRON as the fastest turn-on slope. The typical 3.6 V value of 1900 mV/µs × pF, doubled at 8836 pF, produces 14.894 mA at 34.632 µF. The separate, deliberately stacked 1.8 V timing coefficient at full 3.46 V gives 18.081594 mA over 6.627 ms. Neither estimate is a device guarantee.

Use [C0603X472F5GACAUTO](https://jlcpcb.com/partdetail/KEMET-C0603X472F5GACAUTO/C2404500) at both positions. The [KEMET C1062 specification](https://yageogroup.com/content/datasheet/asset/file/KEM_C1062_C0G_FT-CAP_SMD#page=4) identifies AUTO, ±30 ppm/K, zero aging rate and 0.3% post-environment limits. [Signed material bounds](ft-life-HOLD.csv) at ±1%, 125 K and one combined ±0.30% environmental allowance with 25 pF additional positive capacitance yield 9243–9583.2 pF. Track the **installed total of 9212–9588 pF** at actual temperature and voltage. Multiple independent excursions can violate the proposed ±2% budget. Qualify the lot, parasitic and drift sum. The distributor listing establishes identity only.

[Issued timing](ft-ramp-HOLD.csv) yields ≤72.8688 ms to 90%, ≤32.809804 ms from 0.5 V to stable in the linear test and ≤33.809804 ms with a further 1 ms tail. An added 3 ms tail fails. The upper 1.8 V coefficient applied at 3.46 V draws ≤17.34357 mA for the charging capacitance in this conditional timing model. The [cold and hot switched cases](pwm80-ft-HOLD.csv) preserve independent three-attempt tests and a sharpest pulse control. A post-charge stability delay counts against access timing without providing current relief. Each broader case below also remains in force.

[The ±6% comparison](sd-ramp-HOLD.csv) crosses 9.4 nF ±6%, the 1.8 and 3.6 V coefficients, 0.5–2× duration and 3.11605–3.46 V. Use the [SD host power-on requirement](https://www.sdcard.org/downloads/pls/) independently of the switch's 10–90% specification.

| Quantity | Linear timing estimate | Required check |
|---|---:|---|
| Enable to 90% | 15.9048–75.7264 ms | ≤75.7264 ms |
| 10–90% | 5.3016–31.8848 ms | Confirm the entire waveform and load |
| 0.5 V to stable | 5.5636–34.0965 ms | 0.1–35 ms. A further 1 ms tail misses by 0.0965 ms |
| Enable to stable | 16.5675–79.7120 ms | 110 ms wait with ≥20 ms continuously valid before access |
| Initial clock | 320 kHz and 80 cycles requested | At least 74 actual clocks at ≤400 kHz before first command |

[Nonuniform charge tests](input_shape.py) preserve the full 34.632 µF and immediate 180 mA demand while moving twice or three times the **mean** rate through the first, center or final tenth of the ramp. They cross 3800 and 4600 mV/µs × pF peak coefficients, both clocks, cold and hot paths and both width assumptions. The earlier tests also concentrate two or three times the **already fastest** 6.627 ms ramp. This can exceed 930 mA and remains disqualifying if observed. A measured integrated charge, peak or timing outside these assumptions needs replay.

[The worker overlay](recorder.py) checks the [firmware](../firmware-source/firmware/rev1/cca_telemetry/src/recording/media_gate.h) and deliberately failed 90 ms, 73-clock and 401 kHz controls. It tests the first enable at 630 ms after CPU release, then independent 150 + 30 and 500 + 30 ms intervals. Require fresh eligibility and actual powered dwell after any dropout. The five-second limits start at F1 and apply separately to BLE and first durable telemetry. Use [the recorder tests](../recorder/README.md) and actual card timing, isolation and post-crank logging evidence.

## Evidence boundary

[Earlier circuit comparisons](CORE.md), the [isolated R126 study](ENABLE.md), [superseded controls](../controls/117/buck/) and [E9.19 evidence](../../E919/buck/README.md) remain available. Their current, control and startup values are tied to those circuits. The issued results require independent validation of uncertainty, media behavior, source impedance, effective capacitance, device curves, temperature, layout and EMI. No purchasing or manufacturing release follows.
