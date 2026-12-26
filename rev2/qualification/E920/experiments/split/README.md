# U806 handover alternatives

**HOLD for both lots.** Issue 256 fits only the 47 Ω R807. Every tested split leaves a possible edge after the source opens. Keep the [A08 socket measurements](../../operator/INTERLOCK.md), including unexpected withdrawal during a high plateau or transition. All modeled cases clear the separate 80 ns low-level deadline.

### Clock opening

[Peak excursions](overview-HOLD.csv) count upward motion inside 0.25–0.625 of a 3.41 V socket rail. They identify a possible threshold crossing. Actual hysteresis, pulse rejection, switch conductance and charge require measurement. The post-open window runs for 100 ns from source isolation. The late window starts 5 ns after opening and ends at clamp engagement.

| Source + common-side Ω | Post-open mV at 0 / 30 ns gap | Late mV at 30 ns | Setup spare ns at 40 pF / same card |
| --- | ---: | ---: | ---: |
| 47 + 0 | 371.9 / 431.3 | 296.7 | 0.570 / 0.570 |
| 47 + 27 | 109.2 / 159.4 | 19.9 | 0.295 / 0.258 |
| 33 + 39 | 114.7 / 121.4 | 20.2 | 0.246 / 0.208 |
| 36 + 43 | 116.3 / 119.7 | 19.8 | 0.189 / 0.152 |

Table peaks use six edge phases per gap from [302 handovers](cuts-HOLD.csv). [56 receive tests](receive-HOLD.csv) retain the [DIN witnesses](../clock_receiver.py) at two resolutions. Holding the card fixed adds 0.32 pF even if total load exceeds 40 pF. Fixed-total cases instead remove that capacitance from the card model.

**Even a host held high can rebound at the socket.** With DC drive, 30 ns gap, 0.25 ns conductance ramp and 3.75 pF grounded leg, R807 alone gives 436.8 / 438.3 / 438.7 mV at 5 / 2.5 / 1.25 ps. The finest case spends at least 0.521 ns below its 1.87323 V threshold between crossings. In the [48 refinements](held-HOLD.csv), removing feedthrough and leakage leaves 430.9 mV at 2.5 ps. A 4.5 ns ramp suppresses this rebound. The 47 + 27 Ω residue shrinks from 0.389 to 0.011 mV with refinement. Both 33 + 39 and 36 + 43 suppress this static witness.

The 120 relocation cases conserve 46.6894 mm copper, capacitance and via counts. Even a 2 mm socket section leaves 195.3 mV at 30 ns with R807 alone or 45.3 mV with 33 + 39 Ω. Moving all resistance to that section (0.01 + 47 Ω) gives port excursions to −0.412 and +3.877 V. These artificial spans have no routed layout or DIN clearance.

### Constraints

* [Pad charge](pads-HOLD.csv) uses 1.44933 pF minimum savings and 1.25 pF credit. Two 0.16 pF pads lose 0.12067 pF of credit, costing 8.465 µA at 3.49 V and 20.1 MHz. The opposed 5 ppm/K history falls from 21.223 to 12.758 µA spare against 3 mA. Preserving 20 µA allows 0.217 pF extra. Slower trials reuse the 20.1 MHz starting load.
* A [card-powered AND](gate-HOLD.csv) transfers R818 to the switched rail. Even releasing all 50 µA for U806 on top of 144.429 µA spare against 3.6 mA leaves only 1.282 pF at 20.1 MHz after keeping 20 µA. At 10 pF, charging alone consumes 695.46 µA. Host power would require separate backfeed protection.
* [Net additional clock delay](aperture-HOLD.csv) must lie between −1.9381 and +0.5701 ns for opposite APB edges with 2 ns skew. One synchronization stage gives +4.2808 to +6.8515 ns, empty at 5 ns skew. [Waiting for LOW](wait-HOLD.csv) can take 1.710–1.727 µs during identification at 55% duty, exceeding the 800 ns card-only and 1.30 µs held limits. A stopped high has no finite bound.

### Read-only replay

From E920 use the pinned CAM Python and NGSPICE. The first command checks hashes, [circuit descriptions](../clock_cut.py), timings, current and control signs. The second repeats all 406 simulations in temporary directories.

~~~bash
"$CAM" -B experiments/split/verify.py
"$CAM" -B experiments/split/verify.py --full --jobs 3
~~~
