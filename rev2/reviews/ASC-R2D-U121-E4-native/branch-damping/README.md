# Rev 2 E4.8 main 5 V regulator

**Hold both production lots.** Each polymer capacitor now has its own damping resistor. The preceding common resistor could leave the two filter branches resonating against each other. With separate resistors, every one of **4,259,840** modeled loop cases met the 45° phase and 6 dB gain requirements. The actual board still carries the E3 power stage. [Human review and remaining work](HUMAN-REVIEW-BEFORE-ORDERING.md) · [Editable schematic](schematic-delta.zip) · [Power sheet PDF](evidence/power-schematic.pdf)

**Later brownout result.** E4.8 failed 4 of 132 abrupt local-input cases. At a 6.5 V floor the controller could remain enabled with only 4.71 V on the output. On a loaded slow ramp the divider alone could also restart repeatedly. E4.9 adds a supervisor with separate off and restart thresholds. [Abrupt cases](evidence/local.csv) · [Divider sweep](evidence/divider-sweep.csv) · [E4.9](../supervised-start/README.md)

The issued averaged sweep completed all 4,512 main and 256 timing rows. The 16 deliberate hard-connection controls failed the voltage screen as expected. The separate forced-COMP switching fixture measured edges in 237 of 256 rows. Its lowest sampled rail was 4.831 V. The feedback-connected warm runs reached 350 µs at two nominal points. The unforced trapezoidal cold start stopped at 0.288 ms. [Issued voltages](evidence/issued.csv.gz) · [Switching rows](evidence/clock.csv) · [Warm traces](evidence/closed-loop-350us) · [Cold result](evidence/cold-trap.json)

## Design changes

R174 and R175 are 56 mΩ Vishay WSL1206R0560FEA resistors. Each feeds one 220 µF Panasonic 10SVPE220M. Four 22 µF ceramic capacitors remain directly connected to the rail. The alternate feedback divider uses two 2.34 kΩ parts in series, paralleled by 63.4 kΩ, and three 2.49 kΩ parts in parallel to ground. R130 is 620 Ω, R140 is 2.2 kΩ, the current-monitor divider uses two 10 kΩ resistors, and R125 is 27.4 kΩ. The 620 Ω current-limit setting cleared a prolonged limiting interval. A loaded slow ramp later exposed repeated starts with this divider. [Parts and lands](evidence/power-parts.csv) · [Earlier enable trials](../damped-output/evidence/enable-before.csv) · [Vishay damper](https://www.vishay.com/docs/30100/wsl.pdf)

| Check | Result |
| --- | --- |
| Loop response | At 321 sampled frequencies, the worst phase and gain margins were 48.654° and 11.2003 dB with independent capacitor and damper variations. The 4,097-frequency replay gave 48.653° and 11.2003 dB. The shared 22 mΩ predecessor failed 16,130 of 1,114,112 cases after extending the polymer ESR range down to zero. [E4.8 extrema](evidence/loop-summary.json) · [All stage summaries](evidence/loop) · [Fine phase and gain](evidence/loop-refined.json) · [Common damper](../damped-output/evidence/extended-loop.json) |
| DC regulation | All 16,384 resistance, bias and leakage combinations gave 4.95775–5.04659 V with at least 0.553 mA in the precision shunt. [Static extrema](evidence/dc-extrema.csv) |
| Native CAD | The overlay passed a fresh KiCad export and ERC with zero errors or warnings. The native connectivity check covers 86 power-sheet components, the separate damper connections and Vishay lands, and the values, footprints and pins of all 368 components outside the power sheet. [ERC](evidence/erc.rpt) · [Netlist checks](evidence/native-check.json) · [Repeated export](REPLAY.md) |
| Feedback-connected switching at 8 and 16 V | With a precharged rail, both 64 µs vendor runs completed. In the final 24 µs, each had 21 gate rising edges at approximately 846 kHz. These short windows include discharge of the precharged bank. See the winding current and feedback traces when interpreting the rail extrema. [Measured windows and raw traces](evidence/closed-loop) |

The PCB and manufacturing package still describe PWR-E3. Use the new files for engineering review. [Issued acceptance](../../ASC-R2D-U121-timing.md)
