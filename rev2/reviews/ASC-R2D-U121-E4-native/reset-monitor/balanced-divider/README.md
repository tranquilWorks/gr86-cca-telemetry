# E4.18 divider and order status

[Updated gate-drive tests, PCB routing and downstream voltage drop](../gate-review/README.md)

**Hold both 25-board orders.** The discharged switching test failed at 8 V. TP122 reached 4.684686 V and minimum off-time was 134.61 ns. [Cold regression, waveform and proposed fix](../cold-regression/README.md)

 R171 is now 66.5 kΩ, Vishay TNPW060366K5BEEA, 0603, 0.1%, ±25 ppm/°C. It shares the previous land and pin connections. The complete issued simulation gave 4.905386–5.094041 V. Fine-step repeats gave 4.905424–5.093839 V. E4.17 reached 5.098657 V on the same unload. [Load and unload traces](evidence/voltage-comparison.pdf) · [Plotted samples](evidence/voltage-comparison.csv.gz) · [Fitted change](evidence/change-from-E4.17.json) · [Divider listing](https://www.digikey.com/en/products/detail/vishay-dale/TNPW060366K5BEEA/7355061)

| Check | Result | Evidence |
| --- | --- | --- |
| Issued regulation, enable, shunt, winding and current-limit duration | All 4,768 positive cases passed. All 16 hard-connected controls failed as expected. Two initially incomplete controls were resolved using two completed numerical methods each. | [All rows](evidence/issued.csv.gz) · [Independent verdicts](evidence/verdicts.csv.gz) · [Retries](evidence/issued-retries.csv) · [Fine repeats](evidence/issued-fine.csv) · [Limiting waveforms](evidence/limiting-waveforms.zip) |
| Local startup and brownout | All 132 passed. Lowest recovery-window voltage 4.932140 V. All 16 overload cases recovered with zero trips. All 32 upstream tests met the specified voltage windows. | [Startup and restart](evidence/startup-restart.csv) · [Fine repeats](evidence/startup-restart-fine.csv) · [Overload](evidence/hiccup.csv) · [MAIN](evidence/main.csv) · [DC extremes](evidence/dc-extrema.csv) |
| Settled-loop stability | All 204,472,320 modeled combinations passed. Minimum phase margin 45.64°, minimum gain margin 8.97 dB. | [0.87×](evidence/loop-.87.json) · [1.00×](evidence/loop-1.json) · [1.13×](evidence/loop-1.13.json) |
| Powered switching | 30 of 30 windows completed and met the numerical gates. Minimum FB ripple 15.34 mVpp. Bootstrap fell to 6.319 V. TI specifies its on/off-time tests at 7 V. | [Case results](evidence/powered-windows.json) · [Every complete cycle](evidence/switching-cycles.zip) · [Waveform samples](evidence/switching-traces.zip) · [Positive gate current](evidence/gate-current.csv) · [Simulated channel and winding loss](evidence/channel-energy.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Cold switching | The original discharged KLU fixtures for rows 14 and 130 stopped at 5.3736 and 4.5985 ms, before the required 7–8 ms counter window. | [Row 14 capture](evidence/cold-14-accepted-overview.csv.gz) · [Row 130 capture](evidence/cold-130-accepted-overview.csv.gz) · [Row 14 solver diagnosis](evidence/cold-14-accepted-summary.json) · [Row 130 solver diagnosis](evidence/cold-130-accepted-summary.json) |
| PCB | All 302 GND pads form one continuous network across four layers. 23 connections remain open. ERC, other native DRC and schematic parity each returned zero findings. | [Editable project](editable-project.zip) · [Schematic PDF](evidence/schematic.pdf) · [Open connections by net](evidence/open-connections.json) · [DRC](evidence/board-drc.json.gz) · [ERC](evidence/ERC.rpt) · [Ground by pin](evidence/ground.json) |

## External bias trial

A separate model tested the Figure 8-2 isolated VIN and external VCC connection with an 8.55 V or 9.05 V auxiliary source. It included a 65 mA source limit, reverse-current paths and a 75% conversion-efficiency assumption. On the 7.8 V heavy-load cases, minimum BST–SW rose above 8 V, but TP122 fell to 4.8382 V and 4.8235 V respectively. Both exceeded the 1,000 ns on-time limit and fell below 200 ns off-time. The two 16 V trials did not finish. This auxiliary circuit is rejected. Its simplified driver model and its assumed losses limit what can be inferred about an actual boost regulator. The separate 72-case average power-demand screen passed, including 40 mA at 8.8 V. [Gate timing and voltage](evidence/auxiliary-gate.csv) · [Supply-loading sweep](evidence/auxiliary-load.csv) · [TI external bias circuit](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=18)

## Independent replay

Export the XML from `GR86_Rev1.kicad_sch` in the extracted project using KiCad 9.0.9. The fitted contract checks the original 368 parts outside the power sheet and 99 power-sheet references. For the issued suite, both CSVs must match the source hashes. The powered window measurements use position-specific constant-capacitance switch models and the TI controller macro with the documented dropout model. The reported channel conduction and winding losses exclude MOSFET switching, diode-recovery and magnetic-core losses. [Contract](power-contract.json) · [Native XML](evidence/native.xml.gz) · [Power BOM](evidence/power-parts.csv) · [Native checks](evidence/native-check.json) · [Source and original measurements](../voltage-margin/README.md) · [Exact release gates](../HUMAN-REVIEW-BEFORE-ORDERING.md)

```sh
kicad-cli sch export netlist --format kicadxml -o candidate.xml GR86_Rev1.kicad_sch
python3 "$REPLAY/contract.py" "$E3_XML" candidate.xml power-contract.json . checks --rating-corrections "$RATINGS_JSON"
python3 "$REPLAY/pair_issued.py" candidate.xml power-contract.json "$ISSUED_DIR" issued
python3 "$REPLAY/resolve_issued.py" issued retries
python3 "$REPLAY/case_verdicts.py" issued/issued.csv verdicts --retries retries/resolved.csv
python3 "$REPLAY/issued_refine.py" issued fine --resolved-controls retries/resolved.csv
python3 "$REPLAY/matrix.py" candidate.xml power-contract.json restart
for gain in .87 1 1.13; do
    python3 "$REPLAY/sync_loop.py" candidate.xml power-contract.json "ac-$gain" --modulator-scale "$gain"
done
```
