# BASE-2 regression checks

Each row applies the same stimulus and tolerance settings to the earlier circuit and the released KiCad design. Values shown are simulated.

## 5 V overshoot

Acceptance limit at TP122 is 5.100 V. The earlier board used a 33 µF output ceramic.

| Timing row | Corner | C131 branch | Peak / valley limit | Earlier peak | Revised peak |
| --- | --- | --- | --- | ---: | ---: |
| 231 | fast | 80 mΩ | issued row | 5.101101 V | 5.085861 V |
| 231 | fast | 100 mΩ | issued row | 5.100965 V | 5.077870 V |
| 230 | room | issued row | 1.5 / 1.2 A | 5.100657 V | 5.079076 V |
| 254 | hot | issued row | 1.5 / 1.2 A | 5.100548 V | 5.084806 V |

## Light-load switching

Timing row 133 uses the hot switch-resistance corner, 1.75 A peak, 1.40 A valley and 100 ns delay. The limit for each settled phase is 1,000 kHz.

| Simulation step | Earlier maximum | Revised maximum |
| ---: | ---: | ---: |
| 5 ns | 1,129.94 kHz | 671.74 kHz |
| 2.5 ns | 1,131.54 kHz | 673.36 kHz |
| 1.25 ns | 1,133.14 kHz | 671.03 kHz |
| 0.625 ns | 1,133.75 kHz | 677.08 kHz |

## Low-input shutdown

The earlier 47 µF design kept switching through a region with less than 12 mV of continuous-conduction feedback ripple. All 15 original failing cases passed on the revised board. The CSV records whether the revised regulator shut down or stayed in regulation in each case. [15 matched cases](low-line-comparison.csv)

The 22 µF revision also exceeded 5.100 V on a rapid load release. The paired waveform shows that stimulus on both revisions. [Paired waveforms](load-release.pdf) · [Numerical verification](verification.json) · [Replay instructions](REPLAY.md)

## Lower-cost divider trial

A 47 µF trial with a conventional enable divider, 25.5 kΩ timing resistor, 4.02 kΩ ripple resistor and 110 pF coupling capacitor cleared the original four frequency replays. Six other issued operating cases still exceeded 1 MHz, reaching 1.034 MHz. The released circuit passed the same six cases. [Matched results](divider-trial.csv)
