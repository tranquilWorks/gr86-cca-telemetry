# Voltage at the test points and converter inputs

TP122 measured against TP123 held **4.908880–5.089109 V** in all 120 operating cases with the actual board return copper. All 60 hard-connected, discharged-bank fault controls failed the operating screen. The minimum was **4.776000 V** at the main-rail isolation jumper R151 pin 1 relative to U151 ground, and **4.836696 V** at sensor converter U1401 pin 12 relative to its power ground. R151 precedes a jumper, switch and more copper before U151 VIN. U1401 accepts 2–16 V at VIN. [Measurements](half-mm-cases.csv) · [Worst waveforms and extrema by 10 µs interval](worst-waveforms.csv.gz) · [TPS63070 operating range](https://www.ti.com/product/TPS63070)

The 15 limiting issued rows were replayed at nominal and hot copper, with 0%, 50% and 100% of each programmed load at R151 and the remainder at U1401. Each case ran with C122 open as drawn and with C122 connected as a sensitivity check. The screen checks 4.90–5.10 V at TP122 after 6 ms, the whole-run maximum, winding current under 3.7 A, at least 0.120 mA of shunt current, one enable and zero shutdowns. It assumes the remaining controller connections work. The GPS capacitor is included. An operating GPS load and the main load switch need separate evaluation. [All 216 SPICE circuits](limiting-circuits.zip) · [Issued row selection](../limiting-rows.csv)

## Copper and refinement

The DC sheet calculation uses copper pours, tracks, pads and through connections from the reopened editable PCB. Current at each terminal is returned to R131 pin 2. The 0.25 mm mesh has 1,016,453 triangles, verifies all 302 ground pads and includes 295 through contacts. The nominal calculation uses 70/35/35/70 µm copper at 20 °C. The hot corner uses 60/30/30/60 µm at 125 °C with 90% sheet conductance and 20 µm barrel plating. The matrices model resistive drop. Switching-loop inductance, package impedance and copper temperature still need characterization. [Board identity](native-inputs.json) · [Residuals at all three meshes](mesh-checks.json) · [1 mm matrix](matrix-1mm.csv.gz) · [0.5 mm matrix](matrix-0.5mm.csv.gz) · [0.25 mm matrix](matrix-0.25mm.csv.gz)

At 0.25 mm, all 36 operating repeats passed. Across the 24 cases present at both 0.5 and 0.25 mm, the largest change in regulated minimum at TP122 was 0.053 mV and the largest change in whole-run peak was 0.050 mV. [Fine-mesh cases](quarter-mm-cases.csv) · [Matched differences](mesh-repeat.json)

## Replay

Unzip the editable KiCad project and generate its netlist and DRC report with KiCad 9.0.9. Set `replay` to the supplied replay directory, `board` to the PCB path and `issued` to the issued fixtures directory containing issued.csv and the content-addressed board.cir files. Use Python with KiCad bindings for the first three exports, then NumPy, Shapely 2.1, SciPy and ngspice with XSPICE. The two transfer inputs come from the positive-rail checks. [Editable project](../../E4.19-editable-trial.zip) · [Issued inputs](../README.md) · [Positive-rail copper](../power-distribution.md)

```sh
python3 "$replay/routing_io.py" export "$board" drc.json geometry.json
python3 "$replay/zone_geometry.py" "$board" zones.json
python3 "$replay/pad_metadata.py" "$board" pads.json
python3 "$replay/return_mesh.py" geometry.json zones.json pads.json mesh --pitch .5
python3 "$replay/return_sheet.py" mesh solved
python3 "$replay/return_replay.py" candidate.xml E4.19-contract.json dc-transfer.csv bank-transfer.csv solved/ground-transfer.csv "$issued" limiting-rows.csv results --fractions 0 .5 1
```

## Full issued matrix

The historical E4.19 16-open board completed all 4,784 issued rows with its extracted hot supply and return copper, C122 open, and an equal main/sensor split. All 4,768 operating rows passed and all 16 hard-connected-bank controls failed as expected. TP122 spanned 4.912138–5.090917 V across operating rows. The table includes the issued and reconstructed circuit hashes and the solver outcome for each case. The PCB and the input-capacitor population are specific to this test. [All rows](full-hot-shared.csv.gz) · [Board identity](native-inputs.json) · [Matrix replay](../../../replay/ground_issued.py)
