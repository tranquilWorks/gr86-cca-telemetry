# Discharged startup and the 5 V load step

**Hold both orders.** E4.18 failed the 8 V discharged switching test. The regulator started once and remained enabled, but the delivered voltage fell below 4.90 V. Its 4,768 passing averaged cases used a feedback model that missed this behavior. [Switching waveform](cold-switching.pdf) · [Accepted data](cold-bands.csv.gz) · [Editable E4.18 project](../balanced-divider/editable-project.zip)

| Test | Measured in simulation | Required |
| --- | --- | --- |
| Row 14, 8 V, TP122 from 6 to 8 ms | 4.684686–4.842005 V | 4.90–5.10 V |
| Row 14, 832 complete switching cycles from 7 to 8 ms | 832.93 kHz, 238.65–982.25 ns on, 134.61 ns minimum off | ≤1 MHz, >50 to ≤1,000 ns on, ≥200 ns off |
| Row 14, other observations | 17.50 mVpp minimum FB ripple, 1.512 A peak winding current, 0.449 mA minimum regulated shunt current, one enable and zero stops | ≥12 mVpp, <3.7 A, ≥0.120 mA, one enable and zero stops |
| Row 14, bootstrap | 6.719 V minimum BST–SW | TI characterizes timing at 7 V |
| Row 130, 16 V | 4.692 V after the load step. The solver stopped at 6.085 ms. | 4.90–5.10 V and a complete 7–8 ms timing window |

Both runs start with the main output discharged. The issued rows label the auxiliary bank precharged with a zero bank-resistance field. The issued fixture omits that separate bank branch for these two rows. The main load rises from 0.15 to 0.99 A at 6 ms. The 8 V run continued to 8.001 ms. [Row 14 measurements](14-accepted-summary.json) · [All 832 cycles](14-gate-cycles.csv) · [Row 130 stop](130-accepted-summary.json) · [Matching source and solver decks](fixtures.zip)

## What changed in the model

The original solver stopped at 5.374 ms and 4.599 ms. The replay converts the error amplifier's source and series resistor to the equivalent current source and parallel resistor. It also tabulates the DC soft-start reference branch, keeps its 10 kΩ input load and 10 µA source, and omits 10 ps of diode transit time. At 27 °C the largest checked interpolation error was 0.073 µV. Rail means over 10 µs windows in the common prefix differed by at most 2.28 mV at 8 V and 1.73 mV at 16 V. The comparison covers only the shared interval. [Source comparison and stop times](cold-comparison.json) · [Conversion](../replay/reference_clamp.py)

In the controller macro, a clamp carries current from SS/TRK into its internal feedback input. The earlier averaged model sent this current to ground. Adding the feedback path to the averaged model took row 14 from 4.905386 V to 4.683418 V, within 1.3 mV of the switching result. That identifies the reason the two models disagreed for this voltage minimum. TI describes a typical 10 µA internal soft-start source and recovery clamp in section 8.3.7. [Paired tests](diagnostics.csv) · [Averaged model change](../replay/softstart_screen.py) · [TI datasheet](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=21)

## E4.19 trial

Leave R137 unpopulated and change C137 from 220 nF to 47 nF on its existing 1210 pads. The controller then charges C137 with its internal soft-start current. R138 stays at 30.1 kΩ. All six selected averaged fixtures passed with the feedback path included. The 8 V row gave 4.905380 V and the 16 V row gave 4.931348 V minimum. A separate 39 nF and 24.9 kΩ trial is recorded in the same table. [Candidate project](E4.19-editable-trial.zip) · [Native checks](E4.19-native-check.json) · [Fitted power BOM](E4.19-fitted-power-parts.csv) · [Exact part listing](https://www.lcsc.com/product-detail/C2171829.html)

C137 is KEMET C1210C473JAGACAUTO, 47 nF ±5%, C0G, 250 V, AEC-Q200. LCSC lists it as C2171829. Factory quantity and allocation for both lots remain open. The native project marks R137 DNP in both schematic and PCB, and the fitted BOM excludes it. [Component ratings](https://www.digikey.com/en/products/detail/kemet/C1210C473JAGACAUTO/8109939) · [Netlist](E4.19-netlist.xml.gz) · [Schematic check](E4.19-erc.rpt) · [PCB check](E4.19-drc.json.gz)

## Fitted E4.19 results

All 4,768 issued averaged cases passed and all 16 negative controls failed as expected. The finer repeats gave 4.905420–5.093817 V. The PCB has 16 open connections. [Per-case evidence, waveforms and replay](fitted-checks/README.md) · [Order review](../HUMAN-REVIEW-BEFORE-ORDERING.md)

## Retest after removing the pull-up

The 8 V and 16 V discharged starts passed at 12 ns and 6 ns. A separate 16 V run also passed at 8 ns. The 8 V minimum improved from 4.684686 to 4.913476 V. With both output branches routed, the separate copper model passes the initial 12 TP122 checks. Reopening C131 reproduces undervoltage. [Matched before-and-after waveforms, timing and replay](discharged/README.md) · [Output copper and branch-open controls](fitted-checks/power-distribution.md)
