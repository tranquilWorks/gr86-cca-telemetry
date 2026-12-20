# Leakage, isolation and recovery • HOLD

**Replace U121.** At the normal 14 V command the issued regulator cuts 187 of 566 complete write periods short. Two additional cuts fall inside the measurement window on periods crossing its boundaries. The 18 µH alternative still fails the startup and period rules. Crank dropout permission leaves the service result unchanged.

[Matched cases](comparison-HOLD.csv) · [Timing and final rail range](timing-HOLD.csv) · [Charge and transitions](audit-HOLD.csv) · [Budget challenges](allowances-HOLD.csv) · [Raw evidence by case](pulses) · [Reproduction](../../VERIFICATION.md#leakage-and-recovery-recheck)

## What changed

The [first state model](../README.md#stateful-experiment) included an 11 µA allowance at C206 and 300 µA plus the feedback path at C162. Neither modeled the fitted capacitors' leakage separately. These ten experiments supersede matching rows for the leakage assessment. The seven reference runs remain unchanged.

* Add 428.4 µA for [Panasonic 6TPE680MI](https://na.industrial.panasonic.com/products/capacitors/polymer-capacitors/lineup/poscap-tantalum-polymer/series/13064/model/13142) in addition to 11 µA. Use 997.5 Ω for R168, the low side of the inherited 0.25% resistance allowance. Add 470 µA at C162 using [PXTE010M477E040STU catalog data](https://www.lcsc.com/pl/product-detail/C2690546.html). Confirm C162 with the manufacturer. These specified or listed currents are sensitivity inputs. Neither establishes leakage at the board's bias, early after reflow, at temperature or after aging. Taper both sinks linearly to zero voltage below 100 mV.
* Preserve each original waveform, geometry, time step, load command, auxiliary allocation and uncertainty. Keep the C162 floor and divider inside digital idle and the C206 branch inside the 655 mA budget. Add positive charging separately. Test the dependence on this allocation below. No early C162 precharge or reset of stored voltage.
* Extend U153 conduction through a conditional 5 µs deglitch plus 10 µs reverse-block response. Use the [TI TPS22953](https://www.ti.com/lit/ds/symlink/tps22953.pdf) as the timing reference. These are test values. Actual delay at falling VBIAS and partially charged CT needs capture. After the slew window use the 0.33 Ω bidirectional on-state path. Model both signs on the disabled local rail and allow 78.1 µs before crediting discharge. Preserve the original CT, PG, RUN, CORE and CPU timing sensitivities.
* Require actual switch conduction and less than 2 mV bank mismatch in addition to the original readiness conditions. Record the total and net charging current whenever electrical activity is requested with U151 and the CPU up, including return after a reset. The simulator controls demand. Hardware must independently demonstrate zero media traffic during charging.

## Results

| Condition | Result | Disposition |
|---|---|---|
| Issued, 14 V, 821.142 mA external, 1.25 ns | 204 startup cuts, −270.066 mA to the 1.25 A floor. During write −169.266 mA and 189 early ends vs 192 in the first state model. The two boundary cuts end 0.029 and 999.739 µs into the 1 ms window. | Recurrent normal limiting. |
| 18 µH, 21.5 kΩ, 10 µF C131 and C136, C507 retained. 16 V stress, 912 mA external | Step reserve +5.701 mA at 1.25 ns and +5.942 mA at 0.3125 ns. Slow ramp falls 7.400 mV on the 25 µs means at 0.625 ns. | Residual uncertainty unbounded. Monotonicity fails. |
| Idle return, 10 → 5 → 10 V | 408 periods below 1 µs. 37 after PG5, 13 after voltage guard. | Timing fails. Counts overlap. |
| Loaded return, same line, activity through CORE loss | 515 at 1.25 ns and 516 of 2,669 pairs at 0.625 ns. Refined run has 37 after PG5, 14 after voltage guard, zero with CORE high. Shortest 775 ns, longest consecutive run one. | Worst project slack −228.5 ns. Last short pair ends 29.213 µs after guard at 0.625 ns. No inference of sustained frequency. |
| Loaded 8 V control | No reset, no short return intervals, +234 ns to the period rule. | Control only. |
| 5 V interruption followed by restoration | One modeled disable per case. With early release the loaded model is ready again 323.270 ms from start of line return. Longer release gives 1,001.773 ms. | Electrical readiness precedes recording and BLE evidence. |

The lowest feedback ripple was 22.26 mV. Modeled minimum off-time slack approaches zero at this resolution. Minimum non-outage four-node range margin was +31.066 mV. The 5 V dip reaches −1,349.567 mV relative to the regulation band in the loaded fine case. Retain that event and require actual controlled reset and automatic recovery. Read the inherited phase checks and limit flags in each archive. The [A01 inspection](../../operator/SEQUENCE.md#timestamped-recovery) starts its five-second clock at each qualifying F1 crossing.

## Separate current and discharge gates

At 3.36 V the simulated branch reached 3.807 mA during activity. Net positive charging stayed below 0.5 nA at the integration resolution. At 3.46 V, the independent upper estimate is 3.908 mA bleed plus leakage. Reserving all 0.500 mA of allowable charging leaves **+0.592 mA** before remaining error and +0.164 mA at twice catalog leakage. Three times leakage gives **−0.265 mA**. With that same charge reserve require actual capacitor leakage plus any extra error ≤1.020 mA. Verify this under hot initial charge, write and every reconnect. Keep the prohibition on renewed charge.

If the X divider, standing loss and C162 leakage are *additional* to the command, the 5.0995 V static charge-free penalty is 1.471 mA. Service then has +89.387 mA to 930 including the existing 18 mA overhead and uncertainty. Stress has **−1.471 mA**. Reconcile those simultaneous loads at the pins. This arithmetic cannot estimate the peak switching response.

The largest reverse flow was −538.854 mA through U153 and −152.580 mA through U152. The early 127.5 µF local case reached 0.30 V in 2.785 ms. The large 312 µF local stress took **5.183 ms**, −0.983 ms spare. This large bank exceeds the fitted sum. The [separate near-fitted upper screen](../README.md#isolation-and-discharge) still misses by 1.420 ms when turnoff is slow. Force isolation before discharge and verify overlap, rebound, repetition and Q152/R165 energy with the actual hardware.

The [independent calculation](../../tools/charge_report.py) starts at recorded opening. For the isolated C206 tail it computes `(Vopen + I·R) exp(−t/RC) − I·R` through the tick preceding reconnection. For the local rail it uses `4.8 C ln(Vopen / 0.30)`. Retained charge corresponds to 1.655–1.792 V. The differences are below 1 nV and 1.6 ns respectively. The highest network, C206 and off-rail residuals are below 6 fA, 0.49 nA and 0.10 nA. This checks bookkeeping for the assumed circuit laws. Physical leakage, release timing and installed behavior remain open.
