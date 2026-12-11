# Current through both switching MOSFETs

At 16 V and 0.15 A, the native charge-capacitor model with direct gate drive predicts **1.984 W** of combined MOSFET channel loss. In the same 19 complete cycles, 1.922 W came from current flowing forward through both devices simultaneously. The peak shared current was 57.6 A. With 4.7 Ω added to the high-side turn-on path the same 0.5 ns test gave 2.305 W. At 8 V and 0.99 A, two directly driven devices gave 0.214 W with negligible simultaneous current. These figures are model predictions. [Per-case results](results.csv) · [Current and loss integrals](simultaneous-current.csv) · [Gate-edge samples](gate-edges.csv.gz)

The sweep re-expressed the same fitted charge curves as a native nonlinear capacitor, a scaled controlled source and a source with a 5 ps pole. It tested 8 V and 16 V, direct drive and the 4.7 Ω trial, and 1 ns and 0.5 ns maximum steps. **13 of 24** completed the observation window. The solver log and deck hash are included for every case. The additional loop-inductance trials insert 0.5, 2 or 5 nH in the power loop, and test direct or slowed low-side turn-on. 24 completed solver attempts are included, of which 0 produced a full measurement window. [Loop sensitivity runs](loop-inductance.json) · [Simulation inputs, diagnostics and cycle tables](fixtures.zip)

For each accepted time point the replay takes the smaller positive drain current and multiplies it by the sum of the two drain-to-source voltages. It integrates that power over the same cycles used for total channel loss. The model fits typical device curves. PCB and package inductance, diode recovery and temperature remain material to actual gate timing and heating. Measure both gate-source voltages, the switch node and input current on the same trigger before selecting the gate resistors. [Replay](../../../../replay/common_channel.py) · [TI layout and gate guidance, §11.1.2](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=48)

## Low-side gate resistor

The 10 Ω low-side trial reduced 16 V channel loss to 0.653 W. The remaining simulated shared-current peak was 32.3 A. [All 40 low-side gate trials](low-side/README.md)
