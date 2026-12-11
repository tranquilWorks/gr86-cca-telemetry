# Discharged switching after the soft-start change

The revised board removes R137 and uses 47 nF at C137. The matched 12 ns circuits differ only at those two elements. Both start with the main output discharged. At 6 ms the load rises from 0.15 to 0.99 A. The regulation window is 6–8 ms. Switching cycles are counted from 7–8 ms. [Circuits, every accepted-sample summary and every measured cycle](fixtures-and-measurements.zip) · [Voltage comparison](cold-load-step.pdf) · [10 µs means and full-resolution extrema](voltage-bands.csv.gz)

| Source and circuit | Regulated TP122 | Frequency | On-time | Minimum off-time | Minimum FB ripple | Outcome |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 8 V, E4.18 at 6 ns | 4.685004–4.842328 V | 831.92 kHz | 248.98–982.23 ns | 134.69 ns | 17.50 mVpp | Fail |
| 8 V, E4.19 at 12 ns | 4.913476–4.985408 V | 904.00 kHz | 841.07–847.24 ns | 257.39 ns | 18.24 mVpp | Pass |
| 8 V, E4.19 at 6 ns | 4.913588–4.985424 V | 904.00 kHz | 840.05–848.50 ns | 257.59 ns | 18.24 mVpp | Pass |
| 16 V, E4.18 at 6 ns | 4.692766–4.916257 V | 784.87 kHz | 13.98–736.34 ns | 369.33 ns | 18.19 mVpp | Fail |
| 16 V, E4.19 at 12 ns | 4.936813–4.982319 V | 904.00 kHz | 381.14–386.23 ns | 718.72 ns | 18.18 mVpp | Pass |
| 16 V, E4.19 at 6 ns | 4.936571–4.982365 V | 904.01 kHz | 382.55–387.71 ns | 718.74 ns | 18.18 mVpp | Pass |
| 16 V, E4.19 at 8 ns | 4.936454–4.982336 V | 904.00 kHz | 382.81–386.26 ns | 719.72 ns | 18.18 mVpp | Pass |

The revised 8 V run had 903 complete cycles, 1 enable and 0 shutdowns. Peak absolute winding current was 1.473 A, regulated shunt current stayed above 0.536 mA and startup peaked at 4.9907 V. Bootstrap bias reached 6.890 V, below TI’s 7 V timing test condition. [Full numerical results](cycle-and-rail-results.json) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

The first 16 V fine-step attempt ended without a completion record. Its deck and solver log are in the archive. The 6 ns retry and the separate 8 ns run both completed. The switching fixtures assume the control and capacitor connections are complete. The editable PCB now connects both output capacitors. Reopening the C131 branch in the copper model reproduces the fault. Both orders remain on hold. [Board-level regression](../fitted-checks/power-distribution.md)
