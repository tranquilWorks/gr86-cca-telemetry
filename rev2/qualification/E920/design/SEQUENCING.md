# Reset, excitation and shutdown on issue 256

**Both production lots remain on HOLD.** Use [the schematic](../checks/E920-HOLD.pdf), [test point index](../checks/probe-access-HOLD.csv) and [net assignments](../checks/native.xml). The figures below describe separate electrical clocks and conditional simulations. No instrument trace was collected.

## Sequence from a healthy ignition edge

1. U121 produces the 5 V rail. R128 is 39 mΩ. Keep the X tap at 3V3_ISO_IN, U154.4, distinct from Y at U151. The [TPS22953](https://www.ti.com/lit/ds/symlink/tps22953.pdf#page=24) ISO_PG signal from U152.7 drives U154.3. U154.2 drives RUN. R159, R166 and R167 are 1.13 kΩ, 619 Ω and 2.32 kΩ. Check the high and low loading at U151 and the Q153 discharge control. Both 4.70 Ω arms are fitted at R165 and R184.
2. U1404 separates the U1402 MR input from the weak RUN driver. U1402 requires a valid RUN_OK and qualified logic supply before releasing SENSOR_GOOD. CT is left open. Keep 12, 20 and 28 ms as separate [TPS3808E-Q1](https://www.ti.com/lit/ds/symlink/tps3808e-q1.pdf#page=6) delay points. Test every short MR assertion and contact bounce. A short excursion may fail to reset the timer.
3. SENSOR_GOOD drives U1403.2 and U202.3. The former starts sensor excitation. The latter holds the processor off while excitation starts. Use the actual 180 kΩ/90.9 kΩ divider and three parallel 82 nF C0G parts C210–C212. Keep the [TPS3890-Q1](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf#page=24) timing tests, including 241.08–250.92 nF and the 180–420 ms interval. Check [warm rearm, discharge and master reset](../buck/RECOVERY.md) on the same timebase.
4. U406 drives GPS_EN only when both SUP_RESET_RAW and CORE_RAILS_GOOD permit charging. The [configurable gate](https://assets.nexperia.com/documents/data-sheet/74AUP1G97.pdf#page=3), 3.3 Ω R415 and C408/C411 reduce the earlier step at R128. Check local GPS_VIN under a late pulse throughout the required restoration window. A pre-pulse reading and another after the dip cannot establish the minimum. The 1 MΩ R414 termination, remaining leakage and signed R413 tail require [independent backup evidence](../auxiliary/README.md).
5. An early power warning, a socket event or a loss of permission cuts traffic through the [hardware interlock](../interlock/README.md). The signal cut can truncate a command, payload or final clock. Preserve card busy exposure, a possible unfinished sector, old-file checks and recovery timestamps. A PG pulse must not create another retry on seated failed media. The [worker replay](../recorder/README.md) and [first-article procedure](../bench/first-article/README.md) use the actual logger and require separate timing for BLE, durable recording and pressure.

## Independent shutdown clocks

| Start and end | Limit | Fitted comparison and dependency |
|---|---|---|
| X crosses 4.125 V down to RUN at 0.30 V | 50 µs | [124 traces](../auxiliary/RUN-compare-HOLD.csv) and [opposed histories](../auxiliary/RUN-shelves-HOLD.csv). At 40 µs lag, 2.8 nF gate, 100 pF feedback and 1 mA sink the opposed cases leave +0.991 µs. A 50 µA sink misses by 8.369 µs. The higher gate-charge stress can miss even with 3.2 mA. |
| RUN falling through the guarded 70% threshold to sensor disable | 20 µs | Retain [the full falling waveforms](../auxiliary/RUN-filter-HOLD.csv). Count to sustained 100 mV comparator overdrive, then reserve 2 µs through U1404 and 4.1 µs through U1402 and U1401 EN. Require positive margin after reference offsets and pickup. |
| 100 mV overdrive at U1404.4 to MR low at U1402.3 | 2 µs | [Output loading](../auxiliary/RUN-output-HOLD.csv) requires a verified loaded output at 3–3.46 V and ≤60 pF. The modeled 1.957 µs leaves roughly 43 ns. Neither the 5 V swing point nor the typical 360 ns delay proves this. |
| MR low to U1401 EN ≤0.67 V | 4.1 µs | [Timed RC solution](../buck/sensor-delay-HOLD.csv) uses 0.64 V locally, 1.30 V initial, 1 µs assertion, 0.4 µs flight and 47 pF total including the probe. Result 3.946695 µs, +153.305 ns. At 50 pF it misses by about 9.25 ns. |

The [MAX811M tables](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX811-MAX812.pdf#page=2) give different output loads at different supply conditions. The strong sink at the minimum threshold and 0.40 V cannot establish 1 mA all the way to 0.30 V during supply loss. The delay at 125 mV overdrive is typical. Retain [the higher gate-charge cases](../auxiliary/RUN-limits-HOLD.csv) and measure X, Y, RUN, ISO_PG and both gate voltages. Directly bound the current, propagation and energy integral. U154 high output also carries an [800 µA load limit](../auxiliary/RUN-loadline-HOLD.csv) at the applicable test point. Do not combine independent positive margins across these clocks.

A [TPS3840](https://www.ti.com/lit/ds/symlink/tps3840.pdf#page=6) threshold change alone is insufficient. At the 4.6 V bin a low threshold with ten percent overdrive would require about 4.078 V, below the 4.125 V timing origin. The 4.7 V option with high threshold and 225 mV hysteresis can require 4.9955 V to clear. Neither screen qualifies a replacement. Retain the loaded U154 test.

### U154 pull-up and substitution limits

[The load reconstruction](reset_drive.py) solves the two arms by current balance in 49,152 DC states. It agrees with the independent divider calculation to within 0.01 nA. Oppose seven resistor tolerances and three leakage sources, partial and full logic bias and ±80 mV ground difference. At X = 4.84 V, 3.34 V at RUN takes up to 877.283 µA. At 0.30 V the load itself can drain as little as 66.262 µA. The following are necessary limits on **one additional ideal resistor from X to RUN**. The trials grant no extra source current beyond the specified point. They do not predict the actual transfer curve.

| Candidate | Largest pull-up resistance for pickup | Smallest for a guaranteed low | Reason to withhold |
|---|---:|---:|---|
| [MAX811M](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX811-MAX812.pdf#page=3) with help from X | 19.409 kΩ | 41.287 kΩ | 800 µA at X − 1.5 V. Only 50 µA specified at 0.30 V, also check assertion via MR while X remains at 5.10 V. |
| [STM811M](https://www.st.com/resource/en/datasheet/stm811.pdf#page=14) | 19.409 kΩ | 41.287 kΩ | The improved 0.8 × supply VOH is still a test at 800 µA. Same 50 µA low test. |
| [TPS3808G50-Q1](https://www.ti.com/lit/ds/symlink/tps3808-q1.pdf#page=5) open drain | 1.709 kΩ | 3.196 kΩ | 400 µA sink at 1.79 V bias. |
| [TPS3890-Q1](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf#page=5) open drain | 1.709 kΩ | 5.126 kΩ | 400 µA sink at 2.69 V bias. |

[The signed intervals](../checks/run-drive-HOLD.csv) do not overlap even before pull-up drift. An open-drain change would also require new timing, footprint, MR, leakage and release analysis. The [TPS35-Q1](https://www.ti.com/lit/ds/symlink/tps35-q1.pdf#page=9) has 2 mA push-pull test points at 6 V sourcing and 3.3 V sinking in the high-threshold bin. Those points do not bound this board at 4.84 V pickup or throughout collapse. Retain U154 as a conditional choice. Check the X and Y faults separately and block use on any measured timing or voltage failure.

## Programming connector and RUN_DIV

The first design coupled ESP_EN and UART0_RX into U1404.4. Moving both runs helped. The passive change at C1415 then permitted a lower-resistance divider. R827 is 1 kΩ in RUN_SENSE, R829 is 68.1 kΩ to the input, R830 is 19.6 kΩ to the return and R831 is 470 kΩ to logic bias. The 27 pF C0G part is also used at C816. Verify 26.46–27.54 pF on C1415 and ≤25 pF for **all** other loading at this node, fixture included.

[Field solver](fringe.cpp) · [Geometry and attacks](fringe.py) · [23 solutions](../checks/si/reset-field-HOLD.csv) · [4,680 responses](../checks/si/reset-pickup-HOLD.csv) · [Sensitivity](../checks/si/reset-input-HOLD.json)

| Two simultaneous 3.49 V steps | Fine air | Taller wall | Full dielectric and taller wall |
|---|---:|---:|---:|
| 244, original routes | 33.434 mV | 53.843 mV | 110.522 mV |
| 245, relocated traces without the filter | 9.116 mV | 10.831 mV | 37.336 mV |
| 256, routed and filtered | 0.670 mV | 0.754 mV | 3.558 mV |

The finite-volume screen includes nearby rear and internal copper, via walls, registration, mask and fillet pressures. Increasing the first window changed coupling by −8.534%. Keep this failed convergence control. Successive wider windows changed it by −1.616% and +1.133%, and the extended-window 25 µm mesh changed it by +2.277%. Actual board, cable, probe, resin, assembly and package coupling remain uncharacterized. The static all-aggressor challenge reaches 4.765 mV. It retains +10.887 mV at the raw-zero floor but exceeds the independent 0.4 mV separation between maximum falling and minimum rising limits by 4.365 mV. A stable bias result cannot establish a single crossing.

[The 4,368 edge cases](../checks/si/reset-edges-HOLD.csv) apply both R164 signs, 100 and 157 pF reverse transfer, 53.54 and 78.50 pF total-load stresses, and offsets from −100 ns to +4 µs. The [paired readback](../checks/si/reset-edges-HOLD.json) changes by at most 3.1 ns in 144 finer comparisons. On 245 a held adverse offset loses 0.4201 µs. The earlier 110 kΩ, 31.6 kΩ, 750 kΩ network with the capacitor recovers to +0.7643 µs but missed the 1.75 µs step diagnostic. Issue 253 gives +2.6842 µs for the aligned edge and +2.6802 µs with the held offset in the extended group.

[The retrigger attack](retrigger.py) adds RUN_OK and drives eight simultaneous 2 ns rising edges at 20 MHz with multiple starts around the first trip. [480 simulations](../checks/si/reset-retrigger-HOLD.csv) retain 110 possible recrossings in 288 pulse tests at the independent limits and zero at the typical 20 mV gap. These are input crossings. The [TLV4041](https://www.ti.com/lit/ds/symlink/tlv4041.pdf#page=4) output response and the receiving timer's actual recognition are unresolved.

* The [retrigger summary](../checks/si/reset-retrigger-HOLD.json) leaves +3.3741 µs at the design loads and +2.5845 µs over extended individual pulses. The earliest modeled rearm leaves 11.988758 ms in the latter set **if** assertion has reset the delay. Do not credit that interval on an unrecognized glitch.
* Also apply the entire observed-model peak-to-peak shift positively throughout collapse. Include [the independent return terms](../auxiliary/RUN-hysteresis-HOLD.csv), local supply motion, bias and four observation debits. At 20.426 mV the extended screen has +0.9755 µs. At 41.549 mV it has 48 misses down to −0.9775 µs, while the design load retains +0.2668 µs. The 78.992 mV challenge reaches −5.1125 µs. These are limits on the installation. Verify the actual coupled waveform and disable event including chatter, programmer activity and partial bias.

[Thirteen divider trials](../auxiliary/RUN-divider-choice-HOLD.csv) check coupled startup and shutdown separately. With the additional 5% R831 pressure, 68.1/19.6/470 kΩ leaves +15.763 mV beyond the 610 mV pickup target after opposing 20.425 mV, +2.326 mV in the rising partial-bias test and +10.988 µA at the 3.001 V load point. The 1.7395 µs rising step leaves about 10.5 ns. The 63.4/18/464 kΩ trial recovers the extended held-offset timing to +0.1993 µs, but reduces pickup to +8.017 mV, rising partial-bias reserve to +0.739 mV and veto excess to +0.051 µA. Retain the fitted network for partial bias and qualify the coupling separately. At 3.34 V the fitted model can draw 877.283 µA. Confirm loaded RUN ≥3.34 V with X ≥4.84 V independently of the lower-voltage source test.

### Fixture limit for a sustained disturbance

[The later-voltage calculation](quiet.py) starts at the first 2.523 V downward crossing at RUN. The deadline at U1404.4 is 13.9 µs after this crossing, reserving the full 2 and 4.1 µs for the following stages. At each earlier deadline take the highest subsequent differential sample through 150 µs and include the interpolated left endpoint. Subtract this from the falling 100 mV overdrive target. This permits a positive displacement of at most the following magnitude at **every** later instant. Do not infer the integrity of the earlier crossing from this screen.

| Added timing and trigger uncertainty | 100 pF reverse transfer, ≤52.54 pF installed | All stresses through 157 and 78.5 pF |
|---:|---:|---:|
| 0 ns | 44.616 mV | 31.326 mV |
| 100 ns | 43.474 mV | 30.245 mV |
| 250 ns | 41.744 mV | 28.608 mV |
| 500 ns | 38.818 mV | 25.842 mV |
| 1 µs | 32.795 mV | 20.145 mV |

Use the next longer uncertainty row and include residual probe and ground error **within** that voltage allowance. For example, with 250 ns debited the 41.5492 mV shift leaves only +0.195 mV in the design set and misses by 12.941 mV at the wider stresses. At 1 µs even the 20.4252 mV shift fails the wider set by 0.279 mV. Reject excursions outside the measured limits. The [512 solves](../checks/si/reset-envelope-HOLD.csv) use 10 ns and 2.5 ns steps. [The summary](../checks/si/reset-envelope-HOLD.json) records 1,152 matching signs against the earlier last-crossing measurement and at most 0.121 µV change on refinement. Neither reverse transfer nor the installation limit is a measured maximum. Capture RUN, RUN_DIV, RUN_OK, MR and U1401 EN simultaneously, including programmer and unpowered states.

## Pressure and protected outlets

The old 47 µF ramp could take more than three seconds. C501 plus C533 now total 14.7 µF nominal. The [charge screen](../buck/CHARGE.md) and [port screen](../buck/PORTS.md) keep 11.2–18.4 µF fresh, 9.4 µF as a lower endurance challenge, 100 µF at C507, a larger input bypass and 1 µF per connector C534–C537. R1404 is 14.3 Ω with a 4.99 kΩ, 2 ppm/K upper leg at R1401. A [separate local divider](../auxiliary/oil-divider-HOLD.csv) of 27.4 and 22.6 kΩ controls U501. A card-only interruption need not restart the pressure ramp. Check OIL_ON at R532.1 with respect to TP509 using a differential probe. TP507 is the CORE observation.

The [timing and inrush ledger](../buck/OIL.md) combines a 2,757.082 ms latest FLT release with up to 180 ms for valid acquisition and publication, leaving +62.918 ms at 3 s. Check initial and recovered readiness at the real task rates and across zero pressure, sensor disconnection and a loaded outlet. A high FLT reading below valid U501 bias gives no evidence of valid pressure. Verify the installed timing bank, UVLO overdrive, warm rearm, light-load retention, return lift and maximum current separately. The protected port can be charged long after logic goes dark. Include both amplifier input pins and the analog rail in the dropout capture.
