# Rev 2 gate drive and PCB review

**Hold both orders.** The fitted E4.18 schematic passed all 4,768 issued averaged cases. Its fine-step TP122 range was 4.905424–5.093839 V. The 22 Ω gate-resistor trial failed the 7.8 V heavy-load test. It is excluded from the editable project. [E4.18 schematic, board and voltage results](../balanced-divider/README.md)

## Gate waveforms

At 16 V and 0.15 A, matched 2 ns simulations produced the following results over 19 complete switching cycles. The power integral uses each channel's drain-to-source voltage times its simulated current. The overlap column measures time with both gate-to-source voltages above 2.5 V. [Waveforms](gate-transition.pdf) · [Plotted samples](gate-transition.csv.gz) · [Per-cycle measurements](selected-cycles.csv) · [Range and average](selected-summary.csv)

| Circuit | Maximum overlap | Highest cycle-average channel pair power | Time-weighted mean channel pair power |
| --- | ---: | ---: | ---: |
| Fitted direct drive | 8.81 ns | 8.457 W | 4.303 W |
| 22 Ω trial with bypass diodes | 0.00 ns | 0.113 W | 0.023 W |

The gate network failed at 7.8 V and 0.99 A with the clock stuck high. One completed fixture reached 4.8648 V. The lower rail limit is 4.90 V. Of the 30 powered fixtures, this evidence snapshot contains 22 solver results: 14 passed the numerical screen, 7 failed and 1 stopped early. Some trapezoidal runs also produced implausible switching-node spikes. They cannot establish hardware power or gate stress. [All available 22 Ω results](gate-network-22.json)

The continuous-channel comparison uses a level-one MOS channel with a series resistance fitted to the assumed 5 A, 5 V on-resistance for each case. The low-side plateau sensitivities are 2.7 and 3.1 V. These are typical-curve approximations. The runs retain the original external capacitances. With 2 ns steps the direct model showed elevated losses at light load, while slowing the gates increased modeled losses at 8 V heavy load. Some 22 Ω runs exceeded the expected switch-node voltage range. A characterized device model, extracted parasitics and bench measurements are needed for thermal release. [Continuous model and limits](continuous-2ns.csv) · [Integrated power](continuous-2ns-power.csv) · [Nexperia model description](https://www.nexperia.com/applications/interactive-app-notes/IAN50012_Nexperia_Precision_Electrothermal_models_for_Power_MOSFETs)

## PCB and voltage drop

The editable board now has **28 open connections**. Routing the startup-injection net, connecting two 5 V branches and relocating R129 closed four connections since the previous package. R128 and R129 keep their original part numbers and net assignments. All 302 ground pads still form one network across four layers. I reopened the archive and reran native ERC, board DRC, schematic parity and the pin-map comparison for all 467 parts. [Native replay](archive-replay.json) · [Connectivity at each step](pcb-progress.json) · [Editable project](../balanced-divider/editable-project.zip)

A supply branch serving the sensor converter U1401 and C1408 adds 154.07 mm of 0.8 mm trace and one through via. Its **trace alone** is estimated at 94.7 mΩ with nominal copper at 20 °C and 173.5 mΩ at 125 °C with the specified minimum copper and width. At 0.5 A those estimates give 47.4 and 86.7 mV of drop. This is an illustrative branch current. TP122 senses the upstream 5V_SOURCE net. The routed branch and its downstream load require their own voltage-drop check. Shorten this branch or show sufficient voltage at the U1401 inputs under the actual load and temperature. Include connector, via and component losses in the final extraction. [Copper segments and assumptions](5V-branch.csv) · [Factory stack specification](../../../ASC-R2D-power-eco/RFQ/README.md)

## Replay

The focused archive includes both controller models, SPICE decks and cycle boundaries. Run each deck from its own folder with ngspice and its XSPICE models loaded. Run the analysis in the replay directory with NumPy and ReportLab available. [Focused fixtures](focused-fixtures.zip) · [Analysis code](../replay/overlap_report.py)

```sh
(cd direct && ngspice -b trial.cir > solve.log)
(cd 22ohm && ngspice -b trial.cir > solve.log)
python3 "$REPLAY/overlap_report.py" direct 22ohm output
```
