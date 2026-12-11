# E4.19 controller layout

Historical E4.19 layout. [Current E4.20 engineering board](../compact-inputs/README.md)

**Hold both 25-board orders.** The reopened four-layer PCB has 10 open connections, zero other KiCad DRC or ERC findings and one ground network containing all 302 pads. R150 and R135 are together on the front at the feedback network. R122 now reaches the shunt anode. The soft-start limiter connects U125 to R140. Its displaced clock and GPS routes are reconnected. R122's routed path to U122 measures 51.9 mm. Keep that trace in the feedback and coupling review. [Editable KiCad board and schematics](editable-KiCad.zip) · [Archive identity and outstanding pins](native-check.json) · [Native signal lengths and path resistance](signal-paths.csv)

R124 and C125 now sit together with a 0.72 mm connection. The SYNCOUT path from U121.7 to R184.1 measures 32.4 mm. The C137-to-R137 soft-start branch measures 48.8 mm with nine vias. U121.3 remains open. Verify coupling and reset behavior on the finished route. Selected low-current signal vias use 0.50 mm lands and 0.20 mm drills. A single return stitch at U126.4 uses the same dimensions. All have 0.15 mm nominal annular rings. The two adjacent 5V_SOURCE segments measure 0.70 mm wide. [Native route measurements](signal-paths.csv) · [Thinner copper and 18 µm plating](copper-tolerance/README.md)

## Voltage and receiver inputs

All 120 of 120 operating cases met the issued voltage, peak-current, shunt-current and enable limits with physical supply and return copper. 60 of 60 hard-bank controls failed the operating screen as expected. Across the operating cases, TP122 against TP123 measured **4.911438–5.097723 V**. The 15 limiting rows ran with nominal and hot copper, both C122 conditions and three main/sensor load splits. The circuit assumes the outstanding controller connections conduct. [All 180 results](shared-loads.csv) · [All test circuits](circuits.zip)

The second test connects the native copper on both sides of U152, both VIN pins of U151, U1401 and the GPS LDO. The bank starts discharged and charges through a slew-limited switch model. Each main/sensor load step occurs after the bank charges. The GPS branch draws an additional 34 mA or 64 mA. The latter adds the external antenna's 30 mA to the manufacturer's typical acquisition current. R151 and R401 each contribute 20 mΩ. The switch uses 14 mΩ nominal or 24 mΩ hot across both pairs of contacts, with 0.1 mΩ additional model resistance. The model represents the enabled switch and its voltage slew. Its turn-on comparator and both receiving regulators' output control loops need separate qualification. [PA1616D current](https://www.cdtop-tech.com/products/pa1616d) · [External antenna specification, p. 13](https://cdn-shop.adafruit.com/product-files/1059/CD%20PA1616D%20Datasheet%20v.05.pdf#page=13) · [U152 on-resistance, p. 6](https://www.ti.com/lit/ds/symlink/tps22953-q1.pdf#page=6)

| Measured terminal | Worst value in the 36 receiver tests |
| --- | ---: |
| TP122 relative to TP123 | 4.910460–5.096499 V |
| U151 VIN pins 12 and 13 relative to their power grounds | 4.750402 V minimum |
| U1401 VIN pin 12 relative to its power ground | 4.831698 V minimum |
| U403 VIN pin 1 relative to its ground | 4.815493 V minimum |

36 of 36 receiver tests passed. These use 3.80 V at the main converter, 2.00 V at the sensor converter and 3.68 V at the GPS regulator as input screens. The TPS63070 and LM63625 regulated output voltages and remote sensor voltages still require their own checks. [Case results](receiver-loads.csv) · [100 µs bins of waveform extrema](receiver-extrema.csv.gz) · [LM63625-Q1](https://www.ti.com/lit/ds/symlink/lm63625-q1.pdf) · [TPS63070](https://www.ti.com/product/TPS63070) · [MIC5504 dropout](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MIC550x-300mA-Single-Output-LDO-in-Small-Packages-DS20006006.pdf#page=3)

## Replay

Use the archived project, the [E4.19 component contract](../cold-regression/E4.19-contract.json) and the [issued input circuits](../cold-regression/fitted-checks/README.md). Independently regenerate the PCB geometry, placement metadata and filled ground polygons. The [return-mesh instructions](../cold-regression/fitted-checks/return-copper/README.md) give the commands. The positive-rail and return matrices below correspond to this board. Use the supplied return matrix for the receiver tests or include U403.2, C151.2, C152.2 and U152.5 in the ground solver ports when rebuilding it. [Positive rails](dc-transfer.csv.gz) · [Ground returns](ground-transfer.csv.gz) · [Receiver feeds](receiver-copper.csv) · [Damper branches](bank-transfer.csv)

```sh
python3 "$replay/load_copper.py" geometry.json pads.json receiver-copper.csv
python3 "$replay/downstream_loads.py" cad-export dc-transfer.csv bank-transfer.csv ground-transfer.csv receiver-copper.csv issued receiver-results
```

The cad-export directory must contain candidate.xml from the reopened schematic and contract.json from the component contract. The earlier four full positive-rail matrices and three ground mesh spacings are retained against their board revision. [Earlier matrix totals](../cold-regression/fitted-checks/distributed-matrix/README.md)
