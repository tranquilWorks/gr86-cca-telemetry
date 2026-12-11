# BASE-1 power results

**The fitted E3 circuit still fails during a brownout.** Running the 16 V to 6.5 V drop through the exported BASE-1 netlist gave a 1,225.04 ns programmed pulse at the 1.25 ns timestep. The limit is 1,000 ns. This test models a temporary collapse of the protected input. [Fitted-board replay](native-brownout.csv) · [Issued regulator requirements](../../ASC-R2D-U121-timing.md)

## Proposed circuit

The proposed change keeps the LM5013-Q1. R121 becomes 16.9 kΩ, C132 becomes 100 pF, and a 24 pF capacitor couples the protected feed ahead of R110 to EN. A separate undervoltage detector senses that feed with modeled falling/rising thresholds of 7.89/7.96 V and a 40 Ω pull-down. The timing trials allow 100 ns for that detector and a separate 100 ns for the regulator to inhibit new switching after its EN threshold is crossed. Both delays require a component-level bound.

After R110, a nominal 22 µH winding feeds local VIN. A nominal 130 mΩ pulse resistor and a small series inductance form a second path across the winding. The screened combination used 15.84 µH effective winding inductance, 57–63 nH in the resistor branch, and 4.7 µF effective at VIN with 6 mΩ ESR and 0.4 nH ESL. A 1 MΩ resistor across R122 lowers the output slightly. The same 1 MΩ part number is already used elsewhere on the board. The switching model uses a 0.75 V freewheel-diode sensitivity. These are electrical assumptions for a proposed circuit. The downloadable BASE-1 board still has the original E3 regulator and input network. [Per-case measurements](power-trials.csv) · [22 µH winding data](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6060/xgl6060-223/) · [TI regulator data](https://www.ti.com/lit/ds/symlink/lm5013-q1.pdf)

| Test on the proposal | Result |
|---|---|
| Switching phase during input collapse | All 20,160 sampled start times in 11 tests of the trimmed circuit met the 1,000 ns limit. The longest pulse was **998.32 ns**, giving **1.68 ns** modeled margin. The finest sampling was 0.625 ns. The most negative VIN was −0.237 V. A measurement of zero pulse length means that no new pulse was observed in the rail-voltage window. |
| Startup, regulation and load changes | Without the feedback trim, one of 73 selected rows reached 5.10024 V against a 5.10000 V limit. With the trim all 73 passed. TP122 ranged from **4.9074 to 5.0924 V** and the highest settled switching rate was 957.73 kHz. |
| Shutdown and recovery | All 36 combinations of input, floor voltage, ramp and load shut down once and restarted once. The model issued zero pulses during the low plateau and recovered to **5.0278–5.0596 V**. |
| Independent passive ngspice test | A resistive load replaced the switching regulator. At 8 V and 20.395 V the 12 abrupt local-short tests gave a worst VIN of **−0.227 V** and up to **95.65 A reverse current** in the pulse-resistor branch. Worst resistor energy was **1.98 mJ** in the first 100 µs. |
| Upstream harness disturbances | All 12 crank, load dump, reverse and negative-pulse cases recovered within 0.25 V on the earlier 15 µH / 22 nH filter trial. That fixture included the vehicle input protection and a steady load. Its largest positive resistor-branch current was 1.84 A. |

The local-short and harness fixtures drive different nodes and impose different impedances. The large reverse-current pulse is a component and layout constraint even though the regulator timing screen passed. The 57–63 nH branch needs an implementation whose resistance, inductance and pulse rating remain within bounds at that current. Select and characterize the rectifier, detector and capacitor bank, obtain a credible chip inhibit-time bound, then replay the full issued matrix on the routed parts. A first article is needed for physical timing, pulse stress and recovery. The cost estimate covers the fitted base board. [Full results and sources](power-replay.zip)

## Replay

Extract the archive in an empty directory. The phase runner uses POSIX process snapshots of the settled circuit to change the incident time without changing the electrical history. The tests preserve the older failing cases alongside the more promising network.

```sh
c++ -O3 -std=c++17 as-drawn/controller.cpp -o as-drawn/controller
python3 as-drawn/replay.py ASC-R2D-U121 base.xml as-drawn
c++ -O3 -std=c++17 power/controller.cpp -o power/dense-controller
python3 power/trim.py ASC-R2D-U121 base.xml power
python3 power/regulate_base.py ASC-R2D-U121 base.xml power 1000000
python3 power/recovery.py ASC-R2D-U121 base.xml power
python3 power/protection/passive_branch.py power/protection "$(command -v ngspice)"
```
