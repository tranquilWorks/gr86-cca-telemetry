# Oil excitation and time to valid readings

**Both lots stay on HOLD.** A powered board must deliver valid oil data within three seconds of F1 with a healthy source present. The dVdT pin voltage after the port reaches regulation, sink current on disable, low-voltage capacitance and actual hot trip thresholds remain decisive. Neither a nominal charge calculation nor a simulated good boot closes these gates.

## What changed

* The earlier 47 µF timing bank was too slow in the [cold-start replay](sensor-oil-start-HOLD.csv). At 47 µF even the fastest of the seven selected ramps reaches FLT release at 4.263 s. Reducing capacitance alone increases inrush. The issued circuit pairs C501 and C533, retains the 100 µF C507, removes the two surplus 10 µF sites C505 and C506, and adds local 1 µF branches C534 through C537 near J701 through J704. C502 changes from 100 nF to 470 nF to preserve effective U501 input bypass at bias.
* R531 and R532 form the 27.4 kΩ / 22.6 kΩ SHDN drive from SENSOR_REG to U501's private return. U501.7 sees the port supply through this divider even during an isolated card inhibit. A restart of the shared CPU, GNSS and pressure loads at every storage event was unsafe for R128. See [the reset and recharge paths](RECOVERY.md).
* R1404 is 14.3 Ω, 0.05%, 10 ppm/K. R1401 is 4.99 kΩ at 2 ppm/K. The [connector and regulator analysis](PORTS.md) retains the 13.3, 14.0 and 14.3 Ω controls and the previous 5 ppm/K upper resistor. The feedback capacitor is the [KEMET C1210C224J3GACAUTO](https://www.digikey.com/en/products/detail/kemet/C1210C224J3GACAUTO/9925640), a [C0G automotive part](https://content.kemet.com/datasheets/KEM_C1022_C0G_AUTO_SMD.pdf) modeled at 206.8–233.2 nF including drift. The dump path discharges the rail before restart. Measure both the capacitor state and U1401 FB excursion. The [TPS63070](https://www.ti.com/lit/ds/symlink/tps63070.pdf) does not guarantee every assumed startup waveform.
* [Pin and value checks](sensor_map.py) bind the parts to the candidate. U501.12, C501.1 and C533.1 share OIL_DVDT. U501.6, .8 and .17, the two capacitor returns and divider returns share OIL_EFUSE_RTN. Use differential instrumentation at these points. Avoid grounding this return with the instrument or deriving pin voltage by subtracting unrelated acquisitions.

## Start and recovery

The [TPS2660 data sheet](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=7) gives test conditions and typical timing relationships in §§7.5, 7.6 and 9.3. The 24 V, 120 kΩ, 1 µF test setup differs materially from this board. At 5 V, use measured timing through the real threshold, including a low-overdrive start. Keep the enable, 0–100 mV, full ramp and FLT release events distinct.

| Segment | Upper screen | Evidence or assumption |
|---|---:|---|
| F1 to powered sensor regulator and valid port entry | 930 ms | [Timing arithmetic](sensor_port.py) gives 929.646141 ms with 150 ms primary, 721.836141 ms reservoir and supervisor, 14.78 ms logic, 5 ms monitor, 28.010 ms delay, 20 µs settlement and 10 ms sensor supply |
| U501 enable to first 100 mV | 320.460 ms | 1.2 × (0.250 + 14.5 × C), time in ms and C in µF |
| Full ramp including another 100 mV | 1063.97193 ms | 5.15 V differential, gain 23.75, 3.75 µA effective, 18.40 µF |
| Additional FLT delay | 442.650 ms | 1.2 × (0.875 + 20 × C) in ms |
| Latest FLT release from F1 | **2757.08193 ms** | Require ≤2757.082 ms including measurement uncertainty |
| Converter, fresh samples and publication | 180 ms | Start after both FLT release and firmware readiness. Firmware readiness target ≤2 s from F1. |
| Remaining to 3 s | **+62.91807 ms** | The combined F1 clock is binding even on a late boot. Repeat from a fresh valid stimulus after a fault. |

The 1.2 timing multiplier is an engineering test allowance. TI specifies no matching guaranteed maximum. In the upper case the timing ratio that exactly exhausts three seconds is 1.29894. The [1.3, 2.0 and greater leakage controls](sensor-oil-start-HOLD.csv) remain in the record. Any reset, delayed bus, loss of FLT, port fault or ADC interruption can spend this reserve. Run the actual ordered sensor scan and communications at the factory settings and adverse scheduling phases.

## Port current and stored charge

The 550 µA standing load includes a pooled 433 µA for the pressure signal branch and bleed, with 117 µA for other draw. The legacy 380 plus 53 µA split remains a load control. In the fitted 20 kΩ / 499 Ω OIL_5V branch the former 53 µA figure alone cannot cover every R1218 tolerance. The combined trial uses 5.25 V into 19.8 kΩ, another 1 µA of injection and 5.15 V into 95 kΩ. This totals 320.3621 µA rounded upward. The [lighter-load test](../launch_study/lighter-HOLD.csv) includes a 321 µA steady challenge, independently switched loading with C521 and the case with neither load. The full standing and leakage allowances still apply to inrush.

[Charge and current](sensor-oil-charge-HOLD.csv) count 75 mA of sensor load, the existing 550 µA allowance and a separate 300 µA for [C507 leakage](https://industrial.panasonic.com/ww/products/pt/os-con/models/16SVT100M). Delay and inrush use opposite charge extremes. Hold the 79 mA fresh limit, including all port current, to preserve more than 1 mA to 80 mA. At endurance retain the independent 80 mA requirement. Use worst measured peak and total charge with uncertainty. An unmeasured capacitor, leakage path or fixture current must fit inside those totals.

| Case | C downstream, external 100 µF included | Effective timing bank minimum | Fastest assumed pin and gain | Peak load | Signed spare |
|---|---:|---:|---:|---:|---:|
| Fresh | 247.5037 µF | 11.20 µF | 5.55 µA, 25.5 | 78.977497 mA | +22.503 µA to 79 mA |
| Endurance | 268.141513 µF | 9.40 µF | 5.55 µA, 25.5 | 79.887099 mA | +112.901 µA to 80 mA |

Add 390 µA of eFuse operating current, 280 µA for UV and OV, 120 µA for SHDN, 1.2 mA of other leakage and the full feedback load separately. Worst modeled spare to the 85 mA regulator allocation is +2.32152 mA. At 4.65 V and 80% efficiency this differs from the R128 input allocation by +3.18273 mA. Preserve the entire 85 mA in the switched model. The static projection cannot replace the physical shunt result. Check both the initial shunt pulse and later steady load. The [thermal limit](sensor-oil-heat-HOLD.csv) bounds pass-device loss at full VIN × current through the charge ramp. At 125 °C ambient there is no spare junction rise to a 125 °C limit.

The [inherited replay](sensor-oil-inherited-HOLD.csv) reproduces the E9.12 signed capacitance and current criteria on 432 historical rows, including the old correlated polymer factors. Crossing the polymers separately on the new hardware gives 864 rows. **162 miss the earlier current reserve and 306 miss current or time.** The 35% timing fraction gives only 5.145 µF and reaches 82.297 mA before the extra 300 µA. The 147% case gives 21.609 µF and can overrun the deadline by 177.398 ms before the extra leakage correction. Keep these as failed wide challenges. The [window analysis](CHARGE.md) explains the additional physical gates. A nominal BOM value cannot release the timing bank.

## Protection and discharge

With ±150 nA input current, ±50 mV RTN displacement and the earlier installed ±0.92% top and ±0.52% bottom bounds, the [UVLO and OVP screen](sensor-oil-dividers-HOLD.csv) gives latest rising UVLO 4.684234 V and earliest rising OVP 5.323898 V. The reserves against 4.90 and 5.10 V are +215.766 and +223.898 mV. Keep the inherited minimum 150 mV at each edge. The wider ±3.5% and ±1.25% challenges leave only +102.794 and +84.872 mV. An overvoltage interruption can require a full cycle because the falling OVP threshold may be below 5.10 V. Verify release and prevent chatter during a slow droop. At 4.90 V the UVLO input can be only 1.282086 V with the earlier drift budget. A timing test made 100 mV above the highest UVLO threshold cannot establish the delay here.

The SHDN sweep includes either sign of 10 µA. At the wider drift the low pin at 350 mV input stays below 309 mV and the enabled pin spans 2.011–2.512 V. Check both real disable thresholds and the 400 mV discharge condition. R505 remains 115 kΩ. The [current limit screen](sensor-oil-limiter-HOLD.csv) preserves the 120 kΩ maximum and uses ratio estimates only away from the 120 kΩ data-sheet point. Obtain actual overload, fast trip, reverse isolation and recovery with 1 V and 5 V across the switch.

The [warm restart model](sensor-oil-residual-HOLD.csv) follows the coupled rail and feedback states for at least 11 ms with Q1402 actually on. It assumes off-current up to 100 µA, 172.802 µF maximum rail storage, up to 22.5 Ω discharge and a further 100 µs before the pin begins to discharge. If the pin starts at 5.15/23.75 V and has a 10 mA sink clamp followed by 14 Ω, at least 2238.939 µs remain. Predicted pin residual is at most 0.04143 mV. **The 10 mA clamp is hypothetical.** It gives zero current margin. TI §7.1 limits sink current to 10 mA. The typical 14 Ω test is at that current and does not establish what occurs at higher precharge. Without a clamp the linear extrapolation already gives 15.49 mA. A 1 V or 4 V retained voltage also fails the late SHDN stress. Gain during a ramp does not bound the steady voltage at this pin.

* Verify the peak voltage after long dwell, shutdown onset during slow and fast falls, sink current including uncertainty and the ≤3.90 mV residual at restart. Include repeated interruptions, loss of bias before completion of the dump and a partly powered MCU. Confirm the absence of a premature unslewed port step.
* [Stronger pull-down controls](sensor-oil-shunt-HOLD.csv) show the trade with negative FB excursion. At 4 V and 18.40 µF, even a perfect 10 mA sink needs 7352.824 µs. A 400 Ω passive limiter alone needs about 51 ms. The late disable window cannot support it.
* [Series isolation and separate dump controls](sensor-oil-isolator-HOLD.csv) give an ideal independent shunt full credit for all 11 ms. A 430 Ω isolator would add a possible 60.856 mV step through the ramp gain. At 247.5037 µF this step costs 15.062 µC, requiring at least 4.782 ms with no other ramp current. A 100 µs response would miss the fresh peak limit. Local pin capacitance softens the step and again exposes the pin to the direct discharge. None of the 432 tested combinations guarantees both bounds. This hardware is absent from the issued board.

Read [the timing-bank evidence](CHARGE.md), [circuit recovery](RECOVERY.md) and [port impedance study](PORTS.md) together. Run `python3 -B sensor_port.py` and `python3 -B sensor_bank.py` here for the deterministic ledgers. Both are part of `relay_check.py`. The release still requires in-circuit gate, timing, stability and temperature measurements on both lots.
