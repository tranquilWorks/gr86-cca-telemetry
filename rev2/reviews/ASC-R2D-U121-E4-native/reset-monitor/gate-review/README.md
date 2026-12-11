# Rev 2 gate drive and PCB review

**Hold both orders.** The fitted E4.18 schematic passed all 4,768 issued averaged cases. Its fine-step TP122 range was 4.905424–5.093839 V. The 22 Ω gate-resistor trial failed the 7.8 V heavy-load test. It is excluded from the editable project. [E4.18 schematic, board and voltage results](../balanced-divider/README.md)

## Gate waveforms

At 16 V and 0.15 A, matched 2 ns simulations produced the following results over 19 complete switching cycles. The power integral uses each channel's drain-to-source voltage times its simulated current. The overlap column measures time with both gate-to-source voltages above 2.5 V. [Waveforms](gate-transition.pdf) · [Plotted samples](gate-transition.csv.gz) · [Per-cycle measurements](selected-cycles.csv) · [Range and average](selected-summary.csv)

| Circuit | Maximum overlap | Highest cycle-average channel pair power | Time-weighted mean channel pair power |
| --- | ---: | ---: | ---: |
| Fitted direct drive | 8.81 ns | 8.457 W | 4.303 W |
| 22 Ω trial with bypass diodes | 0.00 ns | 0.113 W | 0.023 W |

The gate network failed at 7.8 V and 0.99 A with the clock stuck high. One completed fixture reached 4.8648 V. The lower rail limit is 4.90 V. Of the 30 powered fixtures, this evidence snapshot contains 30 solver results: 20 passed the numerical screen, 8 failed and 2 stopped early. Some trapezoidal runs also produced implausible switching-node spikes. They cannot establish hardware power or gate stress. [All available 22 Ω results](gate-network-22.json)

The continuous-channel comparison uses a level-one MOS channel with a series resistance fitted to the assumed 5 A, 5 V on-resistance for each case. The low-side plateau sensitivities are 2.7 and 3.1 V. These are typical-curve approximations. The runs retain the original external capacitances. With 2 ns steps the direct model showed elevated losses at light load, while slowing the gates increased modeled losses at 8 V heavy load. Some 22 Ω runs exceeded the expected switch-node voltage range. A characterized device model, extracted parasitics and bench measurements are needed for thermal release. [Continuous model and limits](continuous-2ns.csv) · [Integrated power](continuous-2ns-power.csv) · [Nexperia model description](https://www.nexperia.com/applications/interactive-app-notes/IAN50012_Nexperia_Precision_Electrothermal_models_for_Power_MOSFETs)

The 1 ns Gear repeat completed eight continuous-channel runs. At 16 V light load the direct configuration dissipated 1.95–2.28 W of modeled average combined channel power across the two low-side plateau assumptions. The symmetric 22 Ω configuration gave about 0.02 W, and its low-line regulation failures still apply. A separate 10 Ω high-side-only trial also produced a short 14.2 ns pulse. Of 18 recorded windows, 14 passed, 3 failed and 1 stopped early. Keep both resistor trials out of the fitted project. [Gear run](continuous-gear-1ns.csv) · [Per-cycle power](continuous-gear-1ns-power.csv) · [Unequal gate resistors](asymmetric-gates.csv) · [10 Ω powered windows](high-only-10.json)

## PCB and voltage drop

The editable board has **23 open connections**. R175, the 3.3 V distribution trace, the TP121 5 V branch, the oscillator supply feed and the shunt-reference cathode are now routed. Every stage retained all 302 ground pads on one four-layer network. Reopening the archive reproduced ERC, DRC, schematic parity and the pin map for all 467 parts. [Native replay](archive-replay.json) · [Connectivity by stage](pcb-progress.json) · [Editable project](../balanced-divider/editable-project.zip)

The earlier 154.07 mm figure counted all the added copper. With R128 connected, the path from R128 pin 2 to U1401 pins 12 and 13 is 29.32 mm. Its estimated resistance is 19.23 mΩ at nominal copper and 20 °C or 34.71 mΩ at minimum copper and 125 °C. Two additional paths cut modeled hot DC resistance from R128 to R151 pin 1 from 200.65 to 99.21 mΩ, and to C1401 pin 1 from 452.61 to 137.58 mΩ. The full resistance matrix accounts for current in parallel tracks. For simultaneous loads, multiply each branch current in amperes by its transfer coefficient in mΩ and sum the voltage drops in mV.

TP122 still has no continuous copper path to R128 pin 1. Complete that connection, extract the source and ground paths and apply the actual branch currents. These estimates cover copper and via barrels only. [Each pad and load](dc-transfer.csv) · [Before the two added branches](before-dc-transfer.csv) · [Disconnected pads](unreachable-pads.json) · [Series paths and vias](pin-paths.csv) · [Trace segments](segments.csv.gz) · [Initial branch geometry](5V-branch.csv) · [Factory stack](../../../ASC-R2D-power-eco/RFQ/README.md)

## Replay

The focused archive includes both controller models, SPICE decks and cycle boundaries. Run each deck from its own folder with ngspice and its XSPICE models loaded. Run the analysis in the replay directory with NumPy and ReportLab available. [Focused fixtures](focused-fixtures.zip) · [Analysis code](../replay/overlap_report.py)

```sh
(cd direct && ngspice -b trial.cir > solve.log)
(cd 22ohm && ngspice -b trial.cir > solve.log)
python3 "$REPLAY/overlap_report.py" direct 22ohm output
```
