# U121 issued measurements from numerical runs · HOLD

Native PCB SHA-256 `0f3bb50bfd050eca80fc35454d09e192c7d3ddb82fc44edd05978269dc381d2a`. The normalized [K9 copper digest](../thermal/geometry-HOLD.csv) is `025633215bc1ee65e0c617707af9f0bd4f4acd219ea8cf96c8135f0fdcd16737`. Compare [retained control results](CORE.md) separately.

This report keeps the 90% and 80% width extractions separate. Every column uses its own extremum. The selected envelopes and assumptions are defined in [the engineering record](README.md). Counts represent deterministic tests and repeat some physical conditions. No production measurements are implied.

## Physical transfer

| Width | Study | Selected | Misses | Raw R128 mA | Inclusive mA | Cycle mA | SD mA | Write mA | IL A | P/A/S/T spare mV | X spare mV | Y spare mV |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 90% | [launch](pwm-launch-HOLD.csv) | 106 | 0 | 918.2533 | 918.6464 | 874.9786 | 918.6464 | 901.9597 | 1.1503089 | +1.7221 | +3.4900 | +27.5146 |
| 90% | [storage](pwm-storage-HOLD.csv) | 128 | 0 | 918.2533 | 918.6464 | 874.9474 | 918.6464 | 901.9597 | 1.1503091 | +1.8254 | +3.5045 | +27.5146 |
| 90% | [tps](pwm-tps-HOLD.csv) | 226 | 0 | 915.0984 | 915.4915 | 875.2139 | 915.4915 | 898.8057 | 1.1503069 | +1.7681 | +3.5056 | +27.8124 |
| 90% | [mix](pwm-mix-HOLD.csv) | 112 | 0 | 899.3303 | 899.7234 | 872.4243 | 899.7234 | 883.0425 | 1.1496816 | +3.4587 | +4.6375 | +34.1764 |
| 90% | [recovery](pwm-recovery-HOLD.csv) | 80 | 0 | 915.0984 | 915.4915 | 874.9417 | 915.4915 | 898.8057 | 1.1503069 | +1.7681 | +3.5056 | +27.8124 |
| 90% | [shape](pwm-shape-HOLD.csv) | 96 | 0 | 918.2049 | 918.5980 | 874.8933 | 918.5980 | 901.9597 | 1.1502583 | +1.8281 | +3.5077 | +27.8247 |
| 90% | [ft](pwm-ft-HOLD.csv) | 40 | 0 | 917.5693 | 917.9623 | 874.2582 | 917.9623 | 901.9597 | 1.1496212 | +1.8281 | +3.5360 | +27.9864 |
| 80% | [launch](pwm80-launch-HOLD.csv) | 106 | 0 | 918.2528 | 918.6459 | 875.0144 | 918.6459 | 901.9592 | 1.1503235 | +1.6166 | +3.2827 | +26.4643 |
| 80% | [storage](pwm80-storage-HOLD.csv) | 128 | 0 | 918.2528 | 918.6459 | 874.9846 | 918.6459 | 901.9592 | 1.1503237 | +1.7230 | +3.2986 | +26.6331 |
| 80% | [tps](pwm80-tps-HOLD.csv) | 226 | 0 | 914.6077 | 915.0007 | 875.2846 | 915.0007 | 898.3151 | 1.1503231 | +1.6626 | +3.2986 | +26.6331 |
| 80% | [mix](pwm80-mix-HOLD.csv) | 112 | 0 | 899.3303 | 899.7234 | 872.4688 | 899.7234 | 883.0425 | 1.1496963 | +3.3661 | +4.4153 | +32.9637 |
| 80% | [recovery](pwm80-recovery-HOLD.csv) | 80 | 0 | 914.6077 | 915.0007 | 874.9757 | 915.0007 | 898.3151 | 1.1503231 | +1.6626 | +3.2986 | +26.6331 |
| 80% | [shape](pwm80-shape-HOLD.csv) | 96 | 0 | 918.2043 | 918.5974 | 874.9273 | 918.5974 | 901.9592 | 1.1502745 | +1.7230 | +3.3008 | +26.6455 |
| 80% | [ft](pwm80-ft-HOLD.csv) | 40 | 0 | 917.5687 | 917.9618 | 874.2922 | 917.9618 | 901.9592 | 1.1496374 | +1.7230 | +3.3292 | +26.8082 |

The 1,304 core cases, 192 extra equal-charge cases and 80 production CT cases leave at least +11.35358 mA to 930 mA, +99.67626 mA to 1.25 A and +1.616582 mV on P/A/S/T. The lowest demand X and Y are 4.8732827 and 4.7264643 V. The minimum modeled off-time spare is +144.712 ns.

Y at U151 enable spans 4.9093274–5.0830408 V. Minimum ramp and loaded Y are 4.7120062 and 4.7264643 V. U403 minimum input is 4.868782 V and U1401 minimum input is 4.855491 V. C162 reaches 1.095761 A event peak and 0.272286 A write-window RMS. Confirm with all parasitics, component drift and fixture uncertainty.

## Combined load and resistor ageing

The separate [nominal width](pwm-wear-HOLD.csv) and [80% width](pwm80-wear-HOLD.csv) screens hold 470 µA C162 leakage, 1 mA Y enable demand and 1 or 1.5 mA extra on U405. They cross both secondary frequency endpoints, logic plus 0 or 1 mA above the normal 3 mA allowance, minimum socket CT and a third attempt. These 128 overload challenges leave +10.17632 mA at R128 and +1.719999 mV at P/A/S/T. Keep 171 Ω and the current limits for acceptance.

## Socket startup

With [C802 and C805](ft-life-HOLD.csv) between 9.212 and 9.588 nF combined, the 80 FT tests include a 1 ms delay to stable power and two full-discharge retries. The slowest host ramp is 33.80980 ms against 35 ms. The smallest valid dwell is 32.29600 ms against 20 ms. The largest charge current is 17.34357 mA and R128 retains +12.03766 mA of margin. The 16 front-loaded triple-current controls appear in the rejection table. The older ±6% CT cases remain independently calculated in the core and additional tables. Confirm the capacitance after ageing, the actual U801 waveform and the [host timing](ft-ramp-HOLD.csv) with card, voltage, temperature and measurement allowance.

## Additional socket charge cases

| Fastest coefficient in mV/µs × pF | Rows | Charge peak mA | Fastest host ms | Slowest host ms | Least dwell ms | R128 spare mA | Misses |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 3800 | 96 | 14.8938 | 13.4749 | 22.9736 | 75.9233 | +14.3084 | 0 |
| 4600 | 96 | 18.0293 | 11.1314 | 18.9782 | 80.1209 | +11.4020 | 0 |
| 7000 | 12 | 27.4359 | 10.6681 | 12.4714 | 86.9570 | +2.6832 | 0 |
| 8300 | 12 | 32.5312 | 8.9972 | 10.5180 | 89.0092 | -2.0375 | 6 |
| 9300 | 12 | 36.4506 | 8.0298 | 9.3871 | 90.1974 | -5.6667 | 12 |
| 13840 | 12 | 54.2448 | 5.3957 | 6.3078 | 93.4325 | -22.0159 | 12 |

The 3800 and 4600 rate groups probe twice the typical 3.6 and 5 V coefficient, respectively. Higher rates are deliberate adverse controls. The table includes late and central charge concentration.

## Retained additional cases

Miss counts here use the transfer decision. A case can stay under 930 mA and fail its independent timing or component constraint.

| Width | Study | Extra rows | Transfer misses | R128 spare mA | Winding spare mA | P/A/S/T spare mV |
|---:|---|---:|---:|---:|---:|---:|
| 90% | [launch](pwm-launch-HOLD.csv) | 36 | 8 | -18.7631 | +66.3099 | +1.9158 |
| 90% | [storage](pwm-storage-HOLD.csv) | 112 | 0 | +4.9112 | +90.3891 | +0.5789 |
| 90% | [tps](pwm-tps-HOLD.csv) | 56 | 20 | -381.1369 | -301.3853 | +1.7547 |
| 90% | [recovery](pwm-recovery-HOLD.csv) | 64 | 0 | +14.5085 | +99.6931 | +1.7681 |
| 90% | [shape](pwm-shape-HOLD.csv) | 24 | 15 | -22.0159 | +66.2554 | +1.8281 |
| 90% | [ft](pwm-ft-HOLD.csv) | 8 | 8 | -19.9769 | +68.3197 | +1.8281 |
| 80% | [launch](pwm80-launch-HOLD.csv) | 36 | 8 | -18.2657 | +66.3024 | +1.8127 |
| 80% | [storage](pwm80-storage-HOLD.csv) | 112 | 0 | +5.4011 | +90.3726 | +0.4796 |
| 80% | [tps](pwm80-tps-HOLD.csv) | 56 | 20 | -379.7126 | -300.4972 | +1.6488 |
| 80% | [recovery](pwm80-recovery-HOLD.csv) | 64 | 0 | +14.9993 | +99.6769 | +1.6626 |
| 80% | [shape](pwm80-shape-HOLD.csv) | 24 | 15 | -22.0153 | +66.2484 | +1.7230 |
| 80% | [ft](pwm80-ft-HOLD.csv) | 8 | 8 | -19.9764 | +68.3118 | +1.7230 |

## Stability and route envelope

| Loop sweep | Rows | Misses | Phase min ° | Clockwise gain min dB | Crossover max fraction |
|---|---:|---:|---:|---:|---:|
| base | 6788 | 0 | 46.64411 | 6.81557 | 0.074826 |
| excess-ESR | 428 | 43 | 53.04601 | 5.86804 | 0.110461 |
| old-C139 | 428 | 0 | 47.49381 | 6.39438 | 0.075631 |
| remote-under | 428 | 0 | 46.64411 | 6.81557 | 0.074826 |

| Native path | Unit | Minimum | Maximum | Smallest spare | Misses |
|---|---|---:|---:|---:|---:|
| P to T | mOhm | 0.866174 | 2.408904 | +0.091096 | 0 |
| P bypass 140 | mOhm | 0.615657 | 1.357763 | +0.064262 | 0 |
| P bypass 1401 | mOhm | 0.591462 | 1.279689 | +0.064863 | 0 |
| P bypass shared | mOhm | 0.454400 | 0.919791 | +0.067239 | 0 |
| feedback feed | mOhm | 38.678007 | 100.510860 | +7.373532 | 0 |
| feedback at 400uA | uV | 15.471203 | 40.204344 | +2.949413 | 0 |
| T to X upper | mOhm | 43.799622 | 44.872701 | +0.467299 | 0 |
| T to X lower | mOhm | 37.219622 | 38.292701 | +0.559622 | 0 |
| X mutual | mOhm | 0.077438 | 0.203228 | +0.077438 | 0 |
| X sensor | mOhm | 17.157900 | 49.192405 | +7.157900 | 0 |
| analog plus 0.94 | ohm | 0.947799 | 0.963023 | -0.012201 | 2 |
| analog plus 0.96 | ohm | 0.967799 | 0.983023 | +0.007799 | 0 |
| analog plus 1.06 | ohm | 1.067799 | 1.083023 | +0.016977 | 0 |
| X to GPS | mOhm | 15.975174 | 42.633235 | +12.866765 | 0 |
| U403 to U401 feed | mOhm | 6.686623 | 18.882052 | +6.686623 | 0 |
| U403 to U401 loop | mOhm | 8.298785 | 20.494214 | +8.298785 | 0 |
| U403 DC | V | 4.822263 | 4.825281 | +0.022263 | 0 |
| X to Y plus 141 | mOhm | 152.309335 | 170.252322 | +11.309335 | 0 |
| X to Y plus 182 | mOhm | 193.309335 | 211.252322 | +18.747678 | 0 |
| C131.1 with 44.18 | mOhm | 46.700985 | 48.745449 | +2.520985 | 0 |
| C131.1 with 73.82 | mOhm | 76.340985 | 78.385448 | +19.614552 | 0 |
| C131.1 with 91.0 | mOhm | 93.520985 | 95.565449 | +2.434552 | 0 |
| C131.1 ESR+joints budget | mOhm | 43.614551 | 45.659015 | +19.614552 | 0 |
| C136.1 with 44.18 | mOhm | 47.515696 | 50.047502 | +3.335696 | 0 |
| C136.1 with 73.82 | mOhm | 77.155696 | 79.687502 | +18.312498 | 0 |
| C136.1 with 91.0 | mOhm | 94.335696 | 96.867502 | +1.132498 | 0 |
| C136.1 ESR+joints budget | mOhm | 42.312498 | 44.844304 | +18.312498 | 0 |
| Y remote plus 31.02 | mOhm | 36.585543 | 40.144764 | +1.585543 | 0 |
| Y remote plus 34.98 | mOhm | 40.545543 | 44.104764 | +5.545543 | 0 |
| Y remote plus 55.0 | mOhm | 60.565543 | 64.124764 | +0.875236 | 0 |
| Y remote plus 59.0 | mOhm | 64.565543 | 68.124764 | -3.124764 | 6 |
| C175 ESR+joints budget | mOhm | 20.895236 | 24.454457 | +20.895236 | 0 |
| C162 positive and return | mOhm | 5.841830 | 13.529955 | +5.841830 | 0 |
| Y worst feed U151.1 | mOhm | 192.524618 | 209.200840 | +20.799160 | 0 |
| Y worst feed U151.2 | mOhm | 192.538593 | 209.223557 | +20.776443 | 0 |
| Y worst feed U151.16 | mOhm | 193.309335 | 211.252322 | +18.747678 | 0 |

Measure the final paths, including solder, return and tolerance. The 0.94 Ω and 59 mΩ terms deliberately exceed the installation budgets. Do not infer enclosure, pulse, immunity, procurement or manufacturing approval from any numerical result.
