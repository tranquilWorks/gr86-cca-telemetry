# U121 operating mode • engineering blocker

**Keep the power stage on HOLD.** A permitted writing load can land at the current comparator boundary with nominal programmed on-time. Both step sizes pass the voltage and timing checks. That result cannot qualify the operating mode. The observed event fraction is sensitive to integration step and the comparator timing is unbounded for this operating point.

## Control and correction

The [issued control](../../../../reviews/B3-E9/918be7e/u121-issued.json) and [E9.13 replay](u121.json) have identical seeds, stimuli and results for all four runs. Both used issued main row 2, a 14 V internal source, the hot regulator corner, 4.8 µH, typical routing, a precharged bank, 0.800 A programmed load and U151 at 400 kHz, 4.8 V, 50 ns and ¼ cycle phase. The solver appends a scratch copy of row 2 for each timing setting. Its temporary line number is 4530.

[The stock solver](../../tools/split_pair.py) remains the control. [The metered diagnostic](../../tools/current_mode.py) compiles a separate scratch executable. It checks every result field against that control before adjusting the load split. Voltages are relative to the converter return. The [full measurements](operating-mode.csv) include the applied-load peak, independent RMS calculation, whole-run peak, pulse timing, thresholds, phase-specific events and extrema at P (L121.2), A (C127.1), S (sense takeoff at 61.56, 35.70) and T (distribution junction at 65.50, 33.85). P, A, S and T extrema include the step and recovery from 5.85 ms onward. Loaded current and event statistics cover [7, 8) ms.

| Downstream allocation in mA | Fixed | GNSS | Excitation input | Digital input | Sum |
|---|---:|---:|---:|---:|---:|
| Issued | 35 | 55 | 115 | 595 | 800 |
| Corrected | 27 | 55 | 115 | 603 | 800 |
| Permitted write | 27 | 55 | 116.532 | 622.610 | 821.142 |

[The distribution budget](../../../E912/tools/distribution.py) reserves 8 mA within its 90 mA standby allowance for the local shunt, feedback and margin. The solver already models those currents at the sense port. Subtract 8 mA from the downstream fixed branch and shift it to the digital input for the requested constant 800 mA comparison. Do not inject another 8 mA. The corrected runs add roughly 2.24–2.25 mA of explicitly solved local current and 0.96 mA of polymer leakage once. Thus 800 mA denotes external demand. Total steady demand is about 803.21 mA. Polymer charging current remains dynamic. The PWM component has zero intended mean.

| Allocation | On-time | Step ns | HS cuts / full periods | Winding peak / RMS A | kHz | FB mV | Four-point span V |
|---|---|---:|---:|---:|---:|---:|---:|
| Issued | Nominal | 2.5 | 0 / 594 | 1.373 / 0.868 | 594.96 | 46.21 | 4.94190–4.97701 |
| Issued | Nominal | 1.25 | 0 / 594 | 1.372 / 0.868 | 595.00 | 46.24 | 4.94137–4.97710 |
| Issued | +15% | 2.5 | 558 / 556 | 1.412 / 0.876 | 557.58 | 49.50 | 4.94156–4.98052 |
| Issued | +15% | 1.25 | 559 / 558 | 1.408 / 0.876 | 558.96 | 49.48 | 4.94168–4.98042 |
| Corrected | Nominal | 2.5 | 0 / 594 | 1.372 / 0.868 | 594.96 | 46.21 | 4.94176–4.97698 |
| Corrected | Nominal | 1.25 | 0 / 594 | 1.372 / 0.868 | 595.00 | 46.25 | 4.94124–4.97704 |
| Corrected | +15% | 2.5 | 557 / 557 | 1.412 / 0.876 | 557.58 | 49.50 | 4.94144–4.98047 |
| Corrected | +15% | 1.25 | 558 / 558 | 1.408 / 0.876 | 558.90 | 49.46 | 4.94155–4.98043 |

A cut is early high-side turnoff after the modeled propagation delay. Count cuts in the window independently from complete intervals between rising edges. A pulse that starts before the window can terminate inside it. This explains counts greater than the number of complete periods. `current_limit_cutoffs` spans the longer regulated interval. `whole_peak_A` includes startup. Neither is the loaded count or peak.

## Limits and timing

* [TI LM5164 Rev D, sections 5.3–5.5](https://www.ti.com/lit/ds/symlink/lm5164.pdf#page=4) specifies 50 ns to 10 µs programmable on-time and 1 MHz maximum frequency. The four tabulated timing examples are typical at other VIN and RON settings. [Equation 11 and section 6.3.6](https://www.ti.com/lit/ds/symlink/lm5164.pdf#page=12) yield 23.7 / (14 × 2.5) = 0.677143 µs. The inherited long-time case applies 1.15 × 1.0092 to that command including its resistor corner. The command becomes 785.88 ns before input droop. Actual sensed switch pulse lengths in the corrected stress runs are 718.75–727.5 ns. The 15% is a sensitivity assumption. TI gives no guaranteed tolerance there.
* TI lists high- and low-side peak thresholds of 1.25 / 1.50 / 1.75 A, valley thresholds of 0.95 / 1.20 / 1.40 A and at least 0.20 A separation. [Figure 6-1 and discussion](https://www.ti.com/lit/ds/symlink/lm5164.pdf#page=13) describe blanking and 100 ns comparator propagation. The solver uses 100 ns each. Delay spread, blanking and correlations are unknown. Its backup low-side check runs on every off edge. TI describes backup action for very short on-times. Treat model latching as diagnostic. No measured blocked demand time occurred in these loaded windows.
* At corrected nominal timing the high-side current reaches 1.25 A on all 595 starts. At most 78.49 ns of the command remains at detection, below the modeled delay. There are no high-side cuts. The backup comparison latches 595 times without delaying a requested pulse. Under stress up to 167.23 ns remains and almost every pulse is cut. The zero-cut control does not prove the threshold is avoided.
* Keep all [existing checks](../../tools/split_pair.py) including the 4.9005–5.0995 V numerical guard, ≥13 mV feedback ripple, minimum period of 1001 ns plus two integration steps, 1 MHz limit, off-time slack, winding limits, downstream voltage and current balance checks. All 14 metered runs and the three finer follow-ups passed these checks. The current-mode decision is separate.

## Normal writing challenge

The [issued permitted service budget](../../../E912/checks/power/load.csv) has a maximum in-profile write row of 829.142 mA with 240 mA CPU, 180 mA card, no renewed charging and 80% conversion efficiency. Only the downstream current allocation is taken from this tied maximum across input voltages. Remove the 8 mA reserve before applying explicit local current and leakage, giving about 824.35 mA total at the 14 V replay. This is below the existing 930 mA ceiling. No change to load limits or sequencing is authorized.

At nominal on-time the hot switch case (1.20 / 0.60 Ω, minimum thresholds) and a room-resistance control (0.725 / 0.33 Ω, typical thresholds) produce zero cuts at both original steps. Pairing the same room resistances with the specified minimum thresholds gives up to 102.22 ns left after detection, very close to the modeled 100 ns delay. It produced 3 / 565 and 138 / 566. This is a credible combination of typical resistance and allowed thresholds. The joint device distribution and comparator delay remain unknown.

[One targeted resolution check](edge-resolution.csv) recompiled the uninstrumented solver with only the two load constants corrected. At 0.625, 0.3125 and 0.15625 ns it produced 303 / 567, 401 / 566 and 428 / 567, respectively. At the finest step the rail stayed within 4.9417–4.9785 V, feedback ripple was 48.54 mV and frequency was 567.68 kHz. Event counts have not converged. The repeatable concern is clipping at normal commanded timing. A failure probability cannot be inferred.

## Thermal and design decision

The [thermal calculation](../../tools/heat121.py) retains a 60 °C ambient, 125 °C junction ceiling, +10 mA guard, high ripple and a 1 MHz switching-loss allowance. For the 800 mA comparison, budget the entire 8 mA local allowance in place of modeled local current, giving 818 mA guarded. For the permitted write, retain 829.142 + 10 = 839.142 mA. Losses at 14 V are 1.096 and 1.134 W. TI's 43.4 °C/W reference gives +17.42 and +15.78 °C margin. An adverse 70 °C/W gives −11.75 and −14.38 °C. The guarded write needs ≤57.3 °C/W in this estimate. Actual board, enclosure and pulse-limit losses are unknown.

[Equation 19](https://www.ti.com/lit/ds/symlink/lm5164.pdf#page=18) motivates an ideal triangular CCM screening calculation. Ignoring resistive drops, use ΔI = (VIN − 4.90) × tON / L and Ipeak ≈ Iload + ΔI / 2. At 16 V with the long-time sensitivity, a minimum effective 9.29 µH is needed for the guarded write and 11.93 µH for 930 mA. This estimate excludes slope asymmetry, transient overshoot, bias, layout parasitics and tolerance beyond the explicitly stated factors.

**Proposed next engineering trial only.** Screen 15 µH with ≥12 µH effective at current and temperature. At 12 µH the ideal 930 mA case reaches 1.248 A, only about 2 mA below the minimum threshold. An 18 µH comparison would provide more theoretical margin but exceeds the current model range and needs a new design decision. Do not change [L121](https://www.we-online.com/components/products/datasheet/7443551600.pdf), approve a substitution, relax the current rule or lower the load rating from this calculation. Validate real inductance, saturation, DCR, footprint, feedback ripple, transient response, stability, thermal behavior and supply before any later change.

After separate authorization, capture VIN at U121, switch pulses, time-aligned winding current and FB with low probe loading, the four rail points, junction estimate, winding and board temperatures, and step/release recovery. Include startup, precharge, writes, light load and crank restart. Resolve command tolerance, cutoff, delay and recovery with device evidence. Stop on sustained limiting or violation of the guarded limits. Keep the no-charge/write-overlap rule. Use [input hashes](reuse.json), [meter details and bounds](diagnosis.json) and [resolution records](edge-resolution.json) when comparing bench evidence.
