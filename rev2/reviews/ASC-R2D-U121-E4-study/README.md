# 100 V regulator study for PWR-E4

**Engineering study. The routed board is still PWR-E3, which failed the sustained brownout test. Both 25-board lots remain on hold.** This study keeps the 9.5 V loaded-MAIN cold start, the existing upstream LTC4367 divider and the four-layer construction. It tests a local enable circuit and feedback divider for the automotive LM5146-Q1 synchronous controller. No native E4 board or factory packet has been issued. [Issued assignment](../ASC-R2D-U121-timing.md) · [PWR-E3 failures and files](../ASC-R2D-U121/README.md)

The [clock and current-limit follow-up](clock-review.md) evaluates the 6.5 V timing failure below and gives the component values for the next trial. The tables on this page preserve the original 900 kHz screen.

The [editable E4 schematic and restart tests](../ASC-R2D-U121-E4-native/README.md) supersede the circuit trial below. The current-limit recovery test still blocks both orders.

## Original circuit trial

| Circuit | Proposed change | Calculated result |
| --- | --- | --- |
| Local undervoltage lockout | Connect 30.1 kΩ from local U121 VIN to EN and 5.76 kΩ from EN to ground. Study a 100 pF C0G capacitor at EN. Keep upstream R103 at 24.3 kΩ. | Static turn-on 7.186–7.760 V, turn-off 6.857–7.488 V. The earlier upstream 9.5 V cold-start fixture settled at or above 8.275 V locally. That gives 0.515 V between the two modeled bounds before allowing for the changed load. |
| Feedback | Keep U122, C130, the 22 kΩ shunt bypass and the 2.49 kΩ upper leg. Use two of the existing 2.34 kΩ resistors in parallel for the lower leg of the new 0.8 V controller. | Calculated settled output 4.9652–5.0403 V. Minimum shunt current 0.5599 mA. Leaving the original lower leg alone gives at most 4.1794 V. |
| Power stage | Use a 900 kHz clock budget with ±1% total error for this screen. Retain the 10 µH winding as a trial. The LM5146-Q1 needs external high-side and low-side MOSFETs. | At the lowest static turn-off voltage, the longest required on-time is 873.3 ns and the shortest off-time is 244.2 ns. At the previously modeled protected surge peak of 20.395 V, the shortest required on-time is 264.3 ns. |

The enable calculation independently crosses ±0.5% total resistance error, the 1.164–1.236 V comparator limits and the 9–11 µA hysteresis current. The feedback calculation includes ±0.06% per precision leg, ±2% on the shunt bypass, 0.792–0.808 V feedback reference, ±0.2 µA input bias and the earlier ±10 mV shunt model with 0.275 Ω dynamic resistance. The two equal parallel lower-leg resistors reach their total extrema when their errors have the same sign. The source for the cold-start comparison used 0.15/0.80 A proxies. Recheck the whole protection chain with the replacement stage drawing its own startup current. [TI electrical limits and enable equations](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf) · [Upstream cutoff sweep](../ASC-R2D-U121/upstream-cutoff.csv) · [Existing shunt circuit](../ASC-R2D-power-eco/README.md)

## Falling input

The program solves the first-order enable filter during a 16 V drop. It checks step drops, 1 ms ramps and 10 ms ramps to eight final voltages. The two assumed upper bounds on total EN capacitance are 120 pF for the new circuit and 10.22 nF when carrying over the old capacitor. The comparator, MOSFETs and stored energy add behavior beyond this filter.

| Test | 100 pF trial | Original 10 nF value on the proposed divider |
| --- | --- | --- |
| 16 V to 0 V in 1 ms | Lowest modeled VIN at the EN crossing was 6.8474 V | Lowest crossing was 6.0635 V |
| Immediate 16 V to 6.5 V step | EN crossed after 1.31–1.91 µs | EN crossed after 111.47–162.72 µs |

The conditional steady-state timing floor is 6.5204 V. The 10 nF option crossed it before disable in the fast ramp. An abrupt drop takes either circuit below this floor immediately. Simulate the individual remaining pulses at multiple clock phases and verify switch-off, rail decay, reset and recovery. Testing only held DC values would miss this interval.

## Replay and boundaries

From this directory, run `node screen.cjs > /tmp/pwr-e4-screen.csv` followed by `diff -u results.csv /tmp/pwr-e4-screen.csv`. The program also checks the unchanged feedback divider, deep brownout, a direct 100 V stress and the original enable capacitor as negative controls. [Source](screen.cjs) · [Full output](results.csv)

The duty calculation uses settled continuous conduction, independent 0–0.20 V drops at each switch and 0–0.035 V across the winding. These are screening assumptions, including the clock range. TI specifies the 60 ns on-time and 200 ns off-time limits with a 7 V bootstrap-to-switch bias. At low input, establish actual gate bias, switching loss, dead time and propagation delay. A direct 100 V feed requires as little as 53.9 ns on, below that 60 ns limit. Keep protected surge testing and voltage withstand testing distinct. TI specifies oscillator tolerance at a 25 kΩ timing resistor. A guarantee at 900 kHz requires a clock implementation with bounded startup, lock, free-run and clock-loss behavior. [TI timing and synchronization specifications](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

## Work before an order packet

1. Select and source the clock, MOSFETs, current sensing and compensation network. Check gate drive at low line, clock startup before enable, switch stress, hot junction temperatures and response to loss of clock. The existing Type-3 injection belonged to the LM5013. Map the new voltage-mode compensation to measured gain and phase margin across load, capacitor, temperature and line. Retain TP122 and shunt limits.
2. Route the two switches, local bypass, current-sense and feedback returns in the native board. Export its netlist and fitted BOM and bind the replacement controller model to them. Replay the full issued rail, inrush, protection, startup, negative-control and recovery cases, with particular attention to abrupt sags and clock faults. Record extrema and raw limiting waveforms at finer timesteps.
3. Regenerate fabrication, assembly and review files from the passing native revision. Carry the existing physical first-article measurements and both lot holds forward until serial-linked evidence is available.
