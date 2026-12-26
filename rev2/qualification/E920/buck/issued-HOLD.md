# U121 issued measurements from numerical runs · HOLD

Native PCB SHA-256 `2ab5be5a64c80f0f2a74e048dee976b81f4850d0efa3d2e983ef08b0670d77a7`. The normalized [K9 copper digest](../thermal/geometry-HOLD.csv) is `07f7dd82a6f01c40bccbe58e2d2933778a47609a17b211fa8491a961577e39eb`. Compare [retained control results](CORE.md) separately.

This report keeps the 90% and 80% width extractions separate. Every column uses its own extremum. The selected envelopes and assumptions are defined in [the engineering record](README.md). Counts represent deterministic tests and repeat some physical conditions. No production measurements are implied.

## Physical transfer

| Width | Study | Selected | Misses | Raw R128 mA | Inclusive mA | Cycle mA | SD mA | Write mA | IL A | P/A/S/T spare mV | X spare mV | Y spare mV |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 90% | [launch](pwm-launch-HOLD.csv) | 110 | 0 | 918.1920 | 918.5851 | 874.8489 | 918.5851 | 902.4847 | 1.1501866 | +5.0203 | +3.4955 | +22.6971 |
| 90% | [storage](pwm-storage-HOLD.csv) | 128 | 0 | 918.1920 | 918.5851 | 874.8364 | 918.5851 | 902.4896 | 1.1501868 | +5.1956 | +3.5102 | +22.6971 |
| 90% | [tps](pwm-tps-HOLD.csv) | 230 | 0 | 914.9227 | 915.3158 | 875.0967 | 915.3158 | 899.2415 | 1.1501854 | +5.1254 | +3.5096 | +22.9487 |
| 90% | [mix](pwm-mix-HOLD.csv) | 112 | 0 | 899.9904 | 900.3835 | 872.6825 | 900.3835 | 884.2942 | 1.1496374 | +4.7243 | +4.5335 | +28.5369 |
| 90% | [recovery](pwm-recovery-HOLD.csv) | 80 | 0 | 914.9227 | 915.3158 | 874.8157 | 915.3158 | 899.2417 | 1.1501854 | +5.1887 | +3.5096 | +22.9487 |
| 90% | [shape](pwm-shape-HOLD.csv) | 96 | 0 | 918.1449 | 918.5380 | 874.7885 | 918.5380 | 902.4896 | 1.1501369 | +5.3070 | +3.5137 | +22.9783 |
| 90% | [ft](pwm-ft-HOLD.csv) | 40 | 0 | 918.1920 | 918.5851 | 874.8356 | 918.5851 | 902.4896 | 1.1501842 | +5.3070 | +3.5116 | +22.9659 |
| 80% | [launch](pwm80-launch-HOLD.csv) | 110 | 0 | 918.1914 | 918.5845 | 874.8839 | 918.5845 | 902.4841 | 1.1502011 | +4.9148 | +3.2885 | +21.6144 |
| 80% | [storage](pwm80-storage-HOLD.csv) | 128 | 0 | 918.1914 | 918.5845 | 874.8534 | 918.5845 | 902.4890 | 1.1502013 | +5.0909 | +3.3050 | +21.7941 |
| 80% | [tps](pwm80-tps-HOLD.csv) | 230 | 0 | 914.4312 | 914.8243 | 875.1664 | 914.8243 | 898.7502 | 1.1502016 | +5.0175 | +3.3030 | +21.7768 |
| 80% | [mix](pwm80-mix-HOLD.csv) | 112 | 0 | 899.9904 | 900.3835 | 872.7328 | 900.3835 | 884.2942 | 1.1496540 | +4.6737 | +4.3106 | +27.3381 |
| 80% | [recovery](pwm80-recovery-HOLD.csv) | 80 | 0 | 914.4312 | 914.8243 | 874.8489 | 914.8243 | 898.7504 | 1.1502016 | +5.0812 | +3.3030 | +21.7768 |
| 80% | [shape](pwm80-shape-HOLD.csv) | 96 | 0 | 918.1443 | 918.5374 | 874.7964 | 918.5374 | 902.4890 | 1.1501531 | +5.2002 | +3.3071 | +21.8066 |
| 80% | [ft](pwm80-ft-HOLD.csv) | 40 | 0 | 918.1914 | 918.5845 | 874.8435 | 918.5845 | 902.4890 | 1.1502004 | +5.2002 | +3.3050 | +21.7941 |

The 1,320 core cases, 192 extra equal-charge cases and 80 production CT cases leave at least +11.41490 mA to 930 mA, +99.79841 mA to 1.25 A and +4.673736 mV on P/A/S/T. The lowest demand X and Y are 4.8732885 and 4.7216144 V. The minimum modeled off-time spare is +144.669 ns.

Y at U151 enable spans 4.9092617–5.0829835 V. Minimum ramp and loaded Y are 4.7310394 and 4.7216144 V. U403 minimum input is 4.868786 V and U1401 minimum input is 4.851857 V. C162 reaches 1.070985 A event peak and 0.261751 A write-window RMS. Confirm with all parasitics, component drift and fixture uncertainty.

## Combined load and resistor ageing

The separate [nominal width](pwm-wear-HOLD.csv) and [80% width](pwm80-wear-HOLD.csv) screens hold 470 µA C162 leakage, 1 mA Y enable demand and 1 or 1.5 mA extra on U405. They cross both secondary frequency endpoints, logic plus 0 or 1 mA above the normal 3 mA allowance, minimum socket CT and a third attempt. These 128 overload challenges leave +9.55352 mA at R128 and +5.197269 mV at P/A/S/T. Keep 171 Ω and the current limits for acceptance.

## Socket startup

With [C802 and C805](ft-life-HOLD.csv) between 9.212 and 9.588 nF combined, the 80 FT tests include a 1 ms delay to stable power and two full-discharge retries. The slowest host ramp is 33.80980 ms against 35 ms. The smallest valid dwell is 32.29600 ms against 20 ms. The largest charge current is 17.42169 mA and R128 retains +11.41490 mA of margin. The 16 front-loaded triple-current controls appear in the rejection table. The older ±6% CT cases remain independently calculated in the core and additional tables. Confirm the capacitance after ageing, the actual U801 waveform and the [host timing](ft-ramp-HOLD.csv) with card, voltage, temperature and measurement allowance.

## Additional socket charge cases

| Fastest coefficient in mV/µs × pF | Rows | Charge peak mA | Fastest host ms | Slowest host ms | Least dwell ms | R128 spare mA | Misses |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 3800 | 96 | 14.3502 | 14.0483 | 23.9512 | 74.4732 | +14.2619 | 0 |
| 4600 | 96 | 17.3713 | 11.6051 | 19.7858 | 78.8494 | +11.4620 | 0 |
| 7000 | 12 | 26.4347 | 11.1221 | 13.0021 | 85.9764 | +3.0728 | 0 |
| 8300 | 12 | 31.3439 | 9.3801 | 10.9656 | 88.1160 | -1.4434 | 6 |
| 9300 | 12 | 35.1203 | 8.3715 | 9.7865 | 89.3547 | -4.9233 | 12 |
| 13840 | 12 | 52.2651 | 5.6253 | 6.5762 | 92.7275 | -20.3692 | 12 |

The 3800 and 4600 rate groups probe twice the typical 3.6 and 5 V coefficient, respectively. Higher rates are deliberate adverse controls. The table includes late and central charge concentration.

## Retained additional cases

Miss counts here use the transfer decision. A case can stay under 930 mA and fail its independent timing or component constraint.

| Width | Study | Extra rows | Transfer misses | R128 spare mA | Winding spare mA | P/A/S/T spare mV |
|---:|---|---:|---:|---:|---:|---:|
| 90% | [launch](pwm-launch-HOLD.csv) | 32 | 8 | -16.8658 | +68.2076 | +5.1956 |
| 90% | [storage](pwm-storage-HOLD.csv) | 112 | 0 | +5.1267 | +90.5117 | +4.2531 |
| 90% | [tps](pwm-tps-HOLD.csv) | 52 | 15 | -191.9725 | -102.3079 | +3.7184 |
| 90% | [recovery](pwm-recovery-HOLD.csv) | 64 | 0 | +14.6842 | +99.8146 | +5.1887 |
| 90% | [shape](pwm-shape-HOLD.csv) | 24 | 15 | -20.3692 | +67.9147 | +5.3070 |
| 90% | [ft](pwm-ft-HOLD.csv) | 8 | 8 | -20.2331 | +68.1192 | +5.3070 |
| 80% | [launch](pwm80-launch-HOLD.csv) | 32 | 8 | -16.3639 | +68.2017 | +5.0909 |
| 80% | [storage](pwm80-storage-HOLD.csv) | 112 | 0 | +5.6178 | +90.4953 | +4.1448 |
| 80% | [tps](pwm80-tps-HOLD.csv) | 52 | 15 | -190.9014 | -101.7777 | +3.5600 |
| 80% | [recovery](pwm80-recovery-HOLD.csv) | 64 | 0 | +15.1757 | +99.7984 | +5.0812 |
| 80% | [shape](pwm80-shape-HOLD.csv) | 24 | 15 | -20.3686 | +67.9149 | +5.2002 |
| 80% | [ft](pwm80-ft-HOLD.csv) | 8 | 8 | -20.2325 | +68.1192 | +5.2002 |

## Stability and route envelope

| Loop sweep | Rows | Misses | Phase min ° | Clockwise gain min dB | Crossover max fraction |
|---|---:|---:|---:|---:|---:|
| base | 6788 | 0 | 46.71004 | 6.75646 | 0.076056 |
| excess-ESR | 428 | 47 | 53.10014 | 5.83399 | 0.111693 |
| old-C139 | 428 | 0 | 47.55995 | 6.34131 | 0.076914 |
| remote-under | 428 | 0 | 46.71004 | 6.75646 | 0.076056 |
| swapped-C408 | 2048 | 0 | 56.61751 | 7.30712 | 0.061925 |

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
| X sensor | mOhm | 17.033516 | 48.724142 | +7.033516 | 0 |
| analog plus 0.94 | ohm | 0.947799 | 0.963023 | -0.012201 | 2 |
| analog plus 0.96 | ohm | 0.967799 | 0.983023 | +0.007799 | 0 |
| analog plus 1.06 | ohm | 1.067799 | 1.083023 | +0.016977 | 0 |
| X to GPS | mOhm | 15.975174 | 42.633235 | +12.866765 | 0 |
| U403 to U401 feed | mOhm | 6.686623 | 18.882052 | +6.686623 | 0 |
| U403 to U401 loop | mOhm | 8.399210 | 20.594660 | +8.399210 | 0 |
| U403 DC | V | 4.822263 | 4.825281 | +0.022263 | 0 |
| X to Y plus 141 | mOhm | 154.939991 | 177.632748 | +13.939991 | 0 |
| X to Y plus 182 | mOhm | 195.939991 | 218.632748 | +11.367252 | 0 |
| C131.1 with 44.18 | mOhm | 47.451079 | 50.809853 | +3.271079 | 0 |
| C131.1 with 73.82 | mOhm | 77.091079 | 80.449853 | +17.550147 | 0 |
| C131.1 with 91.0 | mOhm | 94.271079 | 97.629853 | +0.370147 | 0 |
| C131.1 ESR+joints budget | mOhm | 41.550147 | 44.908921 | +17.550147 | 0 |
| C136.1 with 44.18 | mOhm | 47.459378 | 49.839373 | +3.279377 | 0 |
| C136.1 with 73.82 | mOhm | 77.099378 | 79.479373 | +18.520627 | 0 |
| C136.1 with 91.0 | mOhm | 94.279377 | 96.659373 | +1.340627 | 0 |
| C136.1 ESR+joints budget | mOhm | 42.520627 | 44.900622 | +18.520627 | 0 |
| Y remote plus 31.02 | mOhm | 36.586469 | 40.147176 | +1.586469 | 0 |
| Y remote plus 34.98 | mOhm | 40.546470 | 44.107176 | +5.546469 | 0 |
| Y remote plus 55.0 | mOhm | 60.566469 | 64.127176 | +0.872824 | 0 |
| Y remote plus 59.0 | mOhm | 64.566469 | 68.127176 | -3.127176 | 6 |
| C175 ESR+joints budget | mOhm | 20.892824 | 24.453530 | +20.892824 | 0 |
| C162 positive and return | mOhm | 7.524474 | 19.168810 | +0.831190 | 0 |
| R415 to C408 | ohm | 3.577375 | 3.591136 | +0.108864 | 0 |
| R415 joints to C408 | mOhm | 108.863698 | 122.625050 | +13.374950 | 0 |
| R415 to C411 | ohm | 3.575815 | 3.593049 | +0.106951 | 0 |
| R415 joints to C411 | mOhm | 106.950608 | 124.185489 | +11.814511 | 0 |
| R415 to U405 | ohm | 3.577861 | 3.593147 | +0.106853 | 0 |
| R415 joints to U405 | mOhm | 106.852653 | 122.139124 | +13.860876 | 0 |
| C411 feed and distal return | mOhm | 11.804526 | 19.872173 | +11.804526 | 0 |
| Y worst feed U151.1 | mOhm | 195.155275 | 216.581266 | +13.418734 | 0 |
| Y worst feed U151.2 | mOhm | 195.169246 | 216.603976 | +13.396024 | 0 |
| Y worst feed U151.16 | mOhm | 195.939991 | 218.632748 | +11.367252 | 0 |

Measure the final paths, including solder, return and tolerance. The 0.94 Ω and 59 mΩ terms deliberately exceed the installation budgets. Do not infer enclosure, pulse, immunity, procurement or manufacturing approval from any numerical result.
