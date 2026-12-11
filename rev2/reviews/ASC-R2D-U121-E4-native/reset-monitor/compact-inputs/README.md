# E4.20 input capacitors and control routing

**Hold both 25-board lots.** Three connections are open on this four-layer engineering board. KiCad 9.0.9 reopened the archived source and found zero other DRC, schematic parity or ERC findings. All 302 ground pads connect. The netlist check covers 99 power-sheet and 368 other components. Independently reverting either changed capacitor to its previous part failed the component check. [Editable KiCad project](editable-KiCad.zip) · [Schematics](schematics.pdf) · [Native checks and open pins](native-check.json) · [ERC](erc.rpt) · [DRC](drc.json) · [Netlist](schematic-netlist.xml.gz)

C122 and C129 moved to 0805 lands on the front. Their fitted TDK CGA4J1X7R2A225K125AC parts retain 2.2 µF, 100 V, X7R and ±10% tolerance. The controller input pin now reaches C129 in 2.44 mm with one via, down from 19.62 mm. The previously open high-side MOSFET drain now reaches C122 in 6.03 mm with two vias. Enable, feedback, compensation and soft start also connect. The compensation path from U121.4 to R124.1 still measures 78.95 mm with nine vias. Its susceptibility to switching noise needs checking. [Actual signal paths](signal-paths.csv) · [Native parts](power-parts.csv) · [Power contract](contract.json)

R121 now connects to the controller timing pin over 21.08 mm and two vias. The amplifier output reaches R145 over 41.58 mm and six vias. R147 and Q152 moved slightly to clear the amplifier route. C141 moved to restore its ground connection. Its supply path to U126 measures 40.71 mm with eight vias. Measure local bypass performance and coupled noise before releasing this layout. The existing shunt positive sense route is 8.72 mm with one via. [Control paths](signal-paths.csv)

The timing via at U121 pin 2 has a 0.50 mm land and 0.20 mm drill. The native audit lists 31 drill intersections with surface-mount lands. Specify filled, planarized and copper-capped holes at these contacts, including the timing pin. Obtain the four-layer factory quote and stencil review. [Drill locations and pad names](solder-land-drills.csv) · [Factory covering options](https://jlcpcb.com/help/article/pcb-via-covering)

| Voltage under load | Standard copper model | Thinner copper sensitivity |
| --- | ---: | ---: |
| TP122 to TP123 across operating and receiver cases | 4.910525–5.097698 V | 4.910525–5.098594 V |
| Minimum main converter input, U151 | 4.750317 V | 4.732571 V |
| Minimum sensor converter input, U1401 | 4.831808 V | 4.825500 V |
| Minimum GPS regulator input, U403 | 4.815409 V | 4.800495 V |
| Worst connector, J701, under a 75 mA load or release | 4.906518–5.091575 V | 4.903664–5.091151 V |
| Conservative remote sensor range including 95 mV loom allowance | 4.811518–5.091575 V | 4.808664–5.091151 V |

Each construction passed all 120 operating and 36 receiver cases. All 60 hard-connected-bank controls failed the operating screen as expected. Both constructions use the released four-layer copper weights. Hot trace width and via plating are 90% / 20 µm and 80% / 18 µm respectively. The tests include extracted positive copper and ground returns, two GPS currents and three main/sensor load splits. The input circuit connects D124, four capacitor pads, Q121's drain and U121's input to their separate copper ports. These simulations assume the outstanding controller connections conduct. U151, U1401 and U403 input screens are 3.80, 2.00 and 3.68 V respectively. [Standard shared loads](standard/shared.csv) · [Standard receivers](standard/receivers.csv) · [Thinner shared loads](wider/shared.csv) · [Thinner receivers](wider/receivers.csv) · [Standard waveform extrema](standard/receiver-waveforms.csv.gz) · [Thinner waveform extrema](wider/receiver-waveforms.csv.gz)

All four sensor paths were extracted. J701 had the highest combined positive and return resistance in both constructions. Each set of 768 load/release simulations uses that limiting connector. They cover effective capacitance, eFuse resistance, compensation and bulk values, series resistance/inductance and assumed regulator bandwidth/damping. Minimum modeled phase margin was 31.96° standard and 31.91° thinner. The remote lower bound subtracts the full 95 mV allowance. The upper bound assumes zero loom loss. PFM, cold startup, saturation, input transients and the actual feedback loop require separate evidence. [Standard sensor copper](standard/sensor-copper.csv) · [Thinner sensor copper](wider/sensor-copper.csv) · [Standard sensor cases](standard/sensor.csv) · [Thinner sensor cases](wider/sensor.csv)

The previous **0.24 Ω hot loom/contact limit** gives a combined pressure-error bound of 3.004 psi standard and 3.052 psi with thinner copper against the proposed ±3 psi budget. **0.20 Ω** brings those bounds to 2.901 and 2.949 psi. This includes the issued 1.5 psi sensor, 0.3 psi electronics and 0.2 psi reference allowances. The 95 mV excitation allowance by itself gives a pressure bound as high as 5.695 psi. Confirm the system pressure requirement and measure positive plus return resistance on each finished hot harness with contacts included. [Standard pressure cases](standard/pressure.csv) · [Thinner pressure cases](wider/pressure.csv) · [FA29 budget method](../replay/pressure_ports.py)

## Sourcing and ordering

The capacitor model sweeps effective capacitance down to 35% of nominal. TDK publishes typical DC-bias curves. A guaranteed lot minimum across bias and temperature still needs supplier confirmation or measurement. The checked JLC listing showed zero stock and a 441-piece preorder minimum. Each 25-board lot needs 50 of this part plus loading allowance. Obtain allocation against the exact MPN or qualify a stocked substitute on the same land and rerun the tests. [TDK specifications](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA4J1X7R2A225K125AC) · [TDK characterization](https://product.tdk.com/system/files/dam/doc/product/capacitor/ceramic/mlcc/charasheet/cga4j1x7r2a225k125ac.pdf) · [JLC listing](https://jlcpcb.com/partdetail/TDK-CGA4J1X7R2A225K125AC/C22420683)

Route bootstrap, clock sync and shunt Kelvin negative. Repeat the extraction on the finished board and check high-line switching loss, cold start, Kelvin pickup and compensation-path coupling before issuing manufacturing files. [Open items and proposed fixes](../HUMAN-REVIEW-BEFORE-ORDERING.md)

## Replay

Unpack the copper archive for the chosen construction. The circuit archive contains each generated ngspice input, including the alternate integration method where needed. Run a shared or receiver deck with ngspice in its own directory. Both write the waveform to wave.dat. The sensor circuits print their measured minimum, maximum and settled voltage in batch mode. The CSVs give the circuit hashes. [Standard copper matrices](standard/copper.zip) · [Thinner copper matrices](wider/copper.zip) · [Standard circuits](standard/circuits.zip) · [Thinner circuits](wider/circuits.zip) · [Numerical summary](measurements.json)

To regenerate from the archived project, export candidate.xml, geometry.json, pads.json and zones.json with the KiCad replay tools and place contract.json beside them. Use copper_sensitivity.py with --include-input. Build a 0.5 mm ground mesh with R131.2 as reference and include U403.2, C151.2, C152.2, U152.5, R1404.2 and J701.2–J704.2 in addition to the default ports. Pass the same hot width and plating to the positive and ground solvers. Use the issued E4.19 source decks and limiting-row list. The E4.20 power contract verifies the fitted capacitor substitution. [Issued rows and fixtures](../cold-regression/fitted-checks/README.md) · [Mesh build](../cold-regression/fitted-checks/return-copper/README.md) · [Replay scripts](../replay)

```sh
python3 "$replay/return_replay.py" board/candidate.xml board/contract.json dc-transfer.csv bank-transfer.csv ground-transfer.csv issued limiting-rows.csv shared --fractions 0 .5 1 --input-matrix input-transfer.csv
python3 "$replay/downstream_loads.py" board dc-transfer.csv bank-transfer.csv ground-transfer.csv downstream.csv issued receivers --input-cap complete --input-matrix input-transfer.csv
python3 "$replay/sensor_ports.py" board ground-transfer.csv sensor --hot-width-fraction .9 --hot-plating-mm .020
python3 "$replay/pressure_ports.py" sensor/copper.csv sensor/sensor.csv pressure.csv
```

## Subsequent voltage tests

The full sweep on the five-open E4.20 board identified 144 startup overshoots outside 5.10 V. [Every row](full-hot-matrix/README.md) · [Latest board and voltage correction](../voltage-trim/README.md)
