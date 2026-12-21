# E9.18 · 5 V engineering decision

**Keep LM76002-Q1 for the next protected bench review. Both production lots remain on HOLD.** The 14 V electrical write now qualifies. In the service model all 500 starts in that millisecond are eligible, with no current cut or valley inhibit. Confirm the 3.3 V load envelope, physical controller behavior, actual timing and durable telemetry before relying on this result.

[Native bindings](bindings-HOLD.csv) · [Test coverage](comparison-HOLD.csv) · [Recorder and CT](recorder-HOLD.csv) · [Solver investigation](REPLAY.md) · [Required qualification](COUPON.md)

## Design changes

| Circuit | Decision and challenge |
|---|---|
| R123, R122 and R138 | Fit Stackpole [10 kΩ](https://jlcpcb.com/partdetail/SEI_Stackpole_Elec-RNCF0603TKW10K0/C2482678) and [2.49 kΩ](https://www.lcsc.com/product-detail/C6277563.html) TKW parts, each 0.01%, 2 ppm/K. Fit [15.8 Ω](https://www.lcsc.com/product-detail/C2492548.html) 0.1%, 25 ppm/K in series at the bottom. Rebalance after staging U405. The trim study includes 15, 15.4, 16 and 16.2 Ω. Retain the two independent main-leg signs. A matched network would need a documented ratio near 3.99, tracking after assembly and an active sourcing route. No matching credit is assumed. |
| C140 and C139 | Place a second CL32B226KAJNNNE 22 µF capacitor at the output, separate from the C127/C128 pair. The extra ceramic changes the loop. Change C139 to [68 pF C0G](https://jlcpcb.com/partdetail/MurataElectronics-GRM1885C1H680JA01D/C85981), across R123 only. C135 remains 22 pF. |
| U405 | Move EN to CORE_RAILS_GOOD while keeping C408 and VIN on 3V3_VIN. U151 soft start precedes GNSS charge by hardware. At the 500 µs LDO start, concurrent charging gave 942.4 mA and 1.266 A winding peak. Staging gives 875.9 mA and 1.199 A. With 27.72 µC in 58 µs the charge-stage voltage spare improves from −0.157 to +4.179 mV. |
| U123 to U121 | R125 [18 kΩ](https://www.lcsc.com/product-detail/C870475.html) pulls the release down. R126 2.2 kΩ discharges EN. C132 and C134 are 1 nF C0G. [Q121](https://www.lcsc.com/product-detail/C460187.html) uses gate 1 on RELEASE, source 2 at EN and drain 3 on local VIN. Retained supervisor bias can no longer force EN high through a resistive feed. A high gate also permits reverse channel conduction toward collapsing VIN. |
| 3.3 V and SD | Remove the complete C206 charging circuit. Keep C162, U151, RUN and Q152 discharge. Check the [separate 3.3 V evidence](../auxiliary/) before accepting local voltage or decay. Add the U801 SD bleed budget, CT slew and recorder sequencing below. |

## Accuracy and dynamics

The [Stackpole RNCF performance table](https://seielect.com/Catalog/SEI-RNCF.pdf) supplies separate solder and endurance challenges. The [divider calculation](divider-HOLD.csv) uses ±60 nA and opposed errors. For each TKW leg use 100 ppm initial, 250 ppm over 125 K, 500 ppm solder heat and 500 ppm endurance. For the trim use 1,000 + 3,125 + 1,000 + 2,000 ppm respectively. This is an engineering stack for the stated tests. The 70 °C, 1,000 h endurance test cannot establish the vehicle's service life. Additional humidity, high-temperature storage, flex, reflow history and cumulative drift need limits. Confirm exact grades with the supplier.

The resulting forced-PWM DC bracket is **4.914499–5.087306 V** including reference extremes of 0.987 and 1.017 V. Auto-mode offset is a rejection sensitivity. The guarded regulated range remains **4.9005–5.0995 V**. The 32 inherited service cases have the following signed margins in mV during charge, idle, load, write, release and reload.

| Node | Low | High |
|---|---:|---:|
| P at L121.2 | 3.160 | 3.285 |
| A at C127.1 | 3.302 | 4.396 |
| S at R123.1 | 2.986 | 4.273 |
| T before R128 | 2.808 | 4.207 |

Charging in maxLDO and releasing in upperLowC16 now leave +4.179 and +3.285 mV respectively. Crossing the upper leg with the independent minimum P capacitor pair reduces release spare to +2.095 mV. No unmeasured noise, interconnect or calibration uncertainty may consume the remaining margin. The C139 sweep includes ±6%. The lowest spare in that extension is +2.087 mV.

| Opposed main-leg error on the new topology | Cases | Smallest rail spare |
|---|---:|---:|
| Submitted ±1,200 ppm | 32 | +3.961 mV |
| New grade 100 K plus 500 ppm, total 800 ppm | 32 | +7.077 mV |
| Same plus 500 ppm solder | 32 | +3.118 mV |
| New grade 125 K plus 1,000 ppm, total 1,350 ppm | 32 | +2.808 mV |
| Old grade 100 K plus 500 ppm, total 1,500 ppm | 32 | +1.821 mV |
| Old grade 125 K plus 1,000 ppm, total 2,125 ppm | 32 | −3.096 mV |
| New grade with another 500 ppm beyond the combined 1,000 ppm and wider trim | 9 | −2.026 mV |

Retain the failed wider stresses. A life history exceeding the demonstrated stack requires a tighter ratio, a verified component envelope or another design iteration. No claim of unlimited drift tolerance is made.

## What qualifies a write

[Switched model](switched.cpp) · [398 stimuli](stimuli.csv) · [Runs](runs-HOLD.csv) · [All phases](phases-HOLD.csv) · [Transitions](transitions-HOLD.csv) · [Edge samples](edges-HOLD.csv)

The plant and sequencing method derive from the [E9.17 model](../../E917/buck/METHODS.md). Clock the peak-current comparator at 440–560 kHz, integrate the on and off intervals separately, enforce 95 ns on and 130 ns off floors, count every start and apply the separate short-pulse and recurrence guards. Use 11.52–21.6 µH, 13.2/16.5/39.6/97.02/102.96 µF for C127/C128 together, 160–240 µF for the two polymer arms and 15.4–68.64 µF for C140/C1401 together. The two P capacitors share a conservative 5 mΩ equivalent in the time model. The AC model separates the arms. Retain the P–T, T–S, S–A allocations of 1.3, 1.6, 3.2 mΩ, nominal 65%, 1.5× sensitivity, and 25 mΩ to X. This is a routing budget, pending completed copper extraction. Y includes C162 and the switched input bank. Model the local U151 charge at up to 161.945 µF rounded up for CT and C170. The 197.345 µF sensitivity exceeds the current budget.

- The old branch-current and 2 mV mismatch checks applied to a distinct reservoir with a metered path. The [old failure remains](../../E917/buck/README.md). No such node or path exists in the bound circuit. The replacement gate requires RUN, ISO, PG, CORE, CPU reset release, valid 5 V guard, X ≥4.65 V, Y ≥4.60 V, the startup proxy above reset and ≤3.46 V, and ≤0.5 mA positive incremental local charging for 20 continuous ms. The separate rail study must establish each actual load voltage. No tracking equality is synthesized.
- Exercise the full electrical request even if a gate were lost. Count a write only if every substep stays qualified, including transfer ≤930 mA and winding ≤1.25 A. The base 14 V case sees PG at 10.478 ms, guarded rail at 11.406 ms, RUN at 210.608 ms, CORE at 213.538 ms and the electrical traffic gate at 411.504 ms. **PG alone is early.** The first test load arrives before the logger worker can request media.
- The [recorder overlay](recorder.py) checks the frozen [firmware source](../../E9/firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp), waits 150 + 450 ms after CPU release, verifies 30 ms contact, charges U801 and requires the full 20 ms access hold. Repeat the 150 ms failed-mount discharge and 500 ms seated retry branches with the renewed contact and access waits. Use the 240 mA CPU and 230 mA auxiliary challenge, 34.476 µF socket, active sensors and an independent immediate 180 mA card draw control. Assume earliest worker scheduling and zero execution time for mount attempts. At 14 V the first modeled write begins at 1,048.506 ms locally, with 500 eligible clocks per ms. F1 delay, flash, ROM, filesystem failures, BLE and a confirmed durable sync remain in the five-second budget.
- The 8 V dip retains RUN. The loaded 10 → 5 → 10 V case produces one reset. The nominal electrical gate requalifies 354.520 ms after return, up to 1,045.631 ms across the service studies. Chatter and the imposed EN interruption remain separate. Repeat one full loaded millisecond after restoration. The no-discharge control retains over 3 V at 4.2 ms. Confirm actual logic discharge, no backfeed and truthful gaps physically.
- The unprebiased service ramps show no falling non-overlapping 25 µs means and up to 3.355 mV raw reversal. The imposed partial SS interruption still gives 32.708 mV averaged reversal. Full prebias can dissipate before regulation. These remain adverse tests for startup and restart qualification.

The [service budget](load-HOLD.csv) retains 821.142 mA external demand, 22.606 mA backup, 3.422 mA incremental SD at the 5 V input, 8 mA local and 10 mA uncertainty. Total **865.170 mA**. Minimum modeled spares are +64.834 mA phase mean, +60.927 mA 25 µs transfer and +23.576 mA instantaneous transfer. Winding extrema are −0.368 to +1.204 A. Minimum recurrence and off-time excesses are +584.7 and +190.8 ns. The 912 mA inclusive stress consumes the entire static allowance before ripple and yields 944.8 mA peak at 14 V. All five such stress writes are refused. The simulation gates classify evidence. Firmware cannot measure every substep or enforce arbitrary card or radio currents. Bound the simultaneous load and media population before use.

### Socket inrush and retries

U801 TPS22917DBVR has C802 1.0 nF and C805 1.5 nF from CT to VIN. Model ±2% total including the 1% C0G component tolerances. The [TPS22917 timing estimates](https://www.ti.com/lit/ds/symlink/tps22917.pdf) are typical. Sweep a 0.5× edge and 2× t90 using 1.6 and 3.8 µs/pF respectively. Challenge the 16 V low-capacitance case with an immediate 180 mA draw **before commands**, 240 + 230 mA other digital demand and simultaneous sensors.

| CT | Transfer peak | Winding peak | 20 ms less t90 | Screen |
|---|---:|---:|---:|---|
| 1 nF ±5% | 1,015.35 mA | 1.33912 A | 12.02 ms | Current fails |
| 2.2 nF ±6% | 935.75 mA | 1.25920 A | 2.277 ms | Current fails |
| 2.4 nF ±2% | 927.48 mA | 1.25089 A | 1.395 ms | Winding fails |
| **2.5 nF ±2%** | **925.07 mA** | **1.24847 A** | **0.620 ms** | Conditional |
| 2.5 nF ±5% | 926.89 mA | 1.25031 A | 0.050 ms | Winding fails |
| 2.7 nF ±5% | 922.47 mA | 1.24587 A | −1.546 ms | Access too early |

All 24 fitted timing scenarios meet the modeled limits. The three-attempt slow case leaves 2,455 ms in the five-second local budget before accounting for software, actual media and uncertainty. The post-crank electrical traffic gate then returns after 2,421 ms. The numerical 1.53 mA winding and 620 µs timing reserves need physical confirmation. Extra card capacitance, slower t90, or earlier activity could erase them. The test injects the socket current on the EN edge and checks slow timing separately. It cannot predict a card's internal startup waveform.

## Loop, noise and power-good

[Loop sweep](loop-HOLD.csv) · [Fitted grid](loop-selected-HOLD.csv) · [Extrema](loop-extrema-HOLD.csv) · [Logic levels](logic-HOLD.csv)

The old [LM5164](https://www.ti.com/lit/ds/symlink/lm5164.pdf) constant-on-time trigger used FB ripple to determine switch timing. The [LM76002-Q1](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) uses an oscillator and peak-current comparison. The old 12 + 1 mV FB target therefore remains a historical diagnostic. With only 0.541 mV p-p during the 14 V write, it would fail by 12.459 mV. Artificial injection would excite the new loop. No such network is fitted. Preserve noise and jitter testing, current-mode stability, timing and all voltage limits. The 3.3 nF control has 98 nominal-ESR grid cases with unstable closed-loop roots in the modeled band.

The [outer-loop implementation](loop.py) incorporates the two P arms, 100 Hz through half switching frequency, negative and positive 0.15 S and disconnected loads, 20/21 µs compensation, ±20% gain and 0.5/1 period delay. Equation 25 sets the nominal transconductance scale. Retain the switched and averaged approximations separately. Evaluate 14,400 combinations and additional nominal points. With 32.37–57 mΩ modeled legs the old 22 pF gives 44.50° minimum phase. The new 68 pF gives 12.924 kHz and 78.04° nominal. At 63.92–72.08 pF the base grid retains ≥45.496° phase, ≥7.069 dB clockwise gain margin and ≤0.05556 times switching frequency. **65/98 mΩ stress still reaches 4.58 dB**. Verify total links plus [Panasonic 16SVT100M ESR](https://industrial.panasonic.com/sa/products/pt/os-con/models/16SVT100M) over temperature and life. The catalog 24 mΩ maximum at 100 kHz cannot establish that range alone.

Negative incremental conductance gives an open right-half-plane pole in 160/480 cases per grid. Report every negative-axis crossing including reverse crossings near −61 dB. Reverse crossings require checking the lower gain boundary. A missing crossing is unbounded. Separately count open and closed right-half-plane roots by the argument principle on a half disk of radius π·fs shifted +0.001 rad/s off the axis. Traverse the contour clockwise, mirror the upper half and refine large phase increments. No closed unstable root was counted there in the selected grids. The contour omits unsampled high-frequency dynamics, inner-loop and package effects. Measure loop gain, jitter, mode stability and ringing before accepting it.

With the U405 0.3 µA typical pull added to the 10.25 µA challenge, the shared PG low estimates are 74.2/109.9 mV and the 3.116 V released level is 2.508 V, +171 mV to the MCU floor. Retain the 60 µA failure. Confirm both PG sinks, U405 shutdown and no injection in all power orders. U121 UV/OV compares 86–93/106–113% with 2.5% hysteresis. Use 80 and 220 µs response sensitivities and resolve the data-sheet timing discrepancy on the bench.

## Input, EN and thermal limits

[DC superposition](thresholds-HOLD.csv) · [100 collapse and restart cases](slew-HOLD.csv) · [Selected trajectories](slew-trace-HOLD.csv) · [Normal inlet](inlet-HOLD.csv) · [Ceiling challenge](ceiling-HOLD.csv)

- [TPS3701](https://www.ti.com/lit/ds/symlink/tps3701.pdf) needs 1.8–36 V, with 40 V absolute, OUTA ≤25 V operating and ≤28 V absolute. Keep the R139/D122 bias clamp. Allow 12 µA supply and leakage, ±25 nA INA, ±350 nA release, ±200 nA EN and 250 mV low. Pickup spans 6.893–7.294 V and dropout 6.439–6.690 V. [BSS123Q-7 characteristics](https://www.allelcoelec.com/datasheets.40/BSS123Q-7.pdf) specify 0.8–2.0 V at 1 mA, 25 °C and 30 µA zero-gate leakage at 150 °C. With monotone transfer, EN ≥1.714 V on release, ≥2.145 V at 8 V. A +0.4 V threshold stress leaves ≥1.314 V at release and ≥1.916 V at 8 V. Off leakage alone gives 68.1 mV. At EN above a 250 mV OUTA low, Vgs is negative, bounding the static estimate at 250 mV. Confirm actual temperature characteristics and dynamic low levels.
- [Protection model](protection.py) and [inlet deck](inlet.py) use a bilateral level-1 channel with explicit capacitances, 155 µs POR lag, 9.9/20 µs falling and 28.1 µs rising delay sensitivities. The BSS123 model is reconstructed from published points. Its modeled reverse channel, approximate 5/10 mA comparator sink and omitted parasitics need measurement. A retained R139/C133 bias persists during forced collapse. The 16 V, 100 µs trial falls from +0.703/+2.313 V in E9.17 to 0/+0.0793 V above VIN, nominal refined/adverse. Across ≤16 V trials the worst positive excess is +0.192 V and EN minimum −0.219 V. Peak reverse current is 3.36 mA and charge 4.04 nC. The absolute −0.3 to VIN +0.3 V screen passes there. The 5 µs stress exceeds recommended EN ≤VIN by 10.2 mV even while VIN ≥3.5 V. Falling edges also produce down to −1.16 mV in that domain. Resolve physical slew, reference offset and retained supplies before use. Double-capacitance 24–60 V forced local stresses can go below −0.3 V. At 60 V with 30 V imposed bias, gate high bound is 19.29 V, leaving only 0.71 V to 20 V. R126 would exceed its steady power. These are destructive sensitivities, outside the 12–16 V F1 operating contract.
- Keep the old 5.8 W load and repeat 6.02875 W plus 10 mA. With 100 mΩ cable loop, the 12.6 V supply trials leave 261.8 mV minimum at F1. A 12.2 V source can miss 12 V by 148 mV. In the ceiling installation cases the largest D101 drop leaves 25.9 mV to 700 mV before the 20 mV reserve. Loaded peak reaches 716.5 mA and 55–64 ms RMS 550.1 mA. The 24/40/60/−12/−32 V off-product pulses still reach 48.72 A and 105 V reverse in the front end. Preserve this rejection pending harness and fault definition.
- [Thermal and duty](thermal-HOLD.csv) at 865.17 mA, 80% and 10 V predicts 574 mA RMS with a 50 mA ripple allocation, versus 600 mA continuous. Allow at most 9.92% of 800 mA pulses at that baseline. At 8 V it reaches 714 mA RMS. Treat that as a short dip and include pulse duty in the actual fuse calculation. At 930 mA and 10 V the 80% study fails by 14.9 mA. Ambient 60 °C and 43.4 K/W with 200 mW additional heat leave +8.45 K at service or +4.86 K at 930 mA. The 70 K/W study fails. Require thermal vias, actual copper, joint quality and measured enclosure limits.
- [Timing and fault current](timing-HOLD.csv) use the 24 V comparator limit range. At 16 V, 11.52 µH, 5.3 A and 600 ns delay the estimate reaches 6.13 A before nonlinear L loss. The [7443551181](https://www.we-online.com/components/products/datasheet/7443551181.pdf) 3.5/7.5 A figures are typical 10/30% loss points. Obtain minimum hot saturation and delay bounds. [SW stress](SW-HOLD.csv) tests L·di/dt and a 350 mV diode sensitivity. Sustained −0.35 V would violate −0.3 V. The wider −3.5 to +65 V exception applies only below 10 ns. The time-domain model cannot establish physical clamp voltage, dead time or ringing. Keep fault, thermal and switching-node signoff open.
