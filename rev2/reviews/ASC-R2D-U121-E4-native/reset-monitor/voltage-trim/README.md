# E4.22 voltage correction

Changing R171 from 66.5 kΩ to **69.8 kΩ** raised the worst hot receiver test from **4.899619 V to 4.904177 V**. The specification at TP122 is 4.900–5.100 V. This case uses timing row 14, a 64 mA GPS load and the full switched load on the sensor branch. Both copper constructions now pass that previously failing case. [Paired results](receiver-regression.csv) · [Four exact circuits and logs](receiver-regression.zip)

| Hot copper in receiver test | E4.21 minimum | E4.22 minimum |
| --- | ---: | ---: |
| Standard construction | 4.899998 V | 4.904566 V |
| 80% trace width and 18 µm barrel plating | 4.899619 V | 4.904177 V |

R171 is Vishay TNPW060369K8BEEA, 69.8 kΩ, ±0.1%, 25 ppm/°C, on the existing 0603 land. Its BOM entry, board and schematic agree. The 467-component archive reopened with zero DRC, ERC and schematic-parity findings and all 302 ground pads connected. The copper, lands, vias and zone fill compare identically to E4.21. All 4,784 netlist-generated input rows were checked against their E4.21 predecessors. Only the equivalent upper feedback resistance changed. The 16,384 static tolerance corners gave 4.967349–5.056294 V. [Editable KiCad project](editable-KiCad.zip) · [Schematic PDF](schematics.pdf) · [Native checks](native-check.json) · [Copper comparison hashes](geometry-identity.json) · [Parts](power-parts.csv) · [DC extrema](dc-extrema.csv) · [Issued input hashes](issued-inputs.csv.gz) · [Vishay resistor listing](https://www.digikey.com/en/products/detail/vishay-dale/TNPW060369K8BEEA/1606978)

The older five-open board overshot 5.100 V on 144 issued rows. Its worst row, main 4384, reached 5.102402 V. On the fully routed E4.21 it reached about 5.08224 V. In a separate half-load-split screen, increasing R171 improved low-side margin while raising the peak. E4.22 gave 4.907463–5.086975 V in the selected thinner-copper cases. [Historical full sweep](../compact-inputs/full-hot-matrix/README.md) · [Lower resistor trials](lower-trims.csv) · [Higher resistor trials](higher-trims.csv)

Both 25-board orders remain on hold. A separate gate-driver trial suppressed the modeled 16 V cross-conduction pulse on a captured edge. The editable board retains direct drive pending a qualified full-cycle solution. [Gate trial inputs and results](gate-transitions/README.md) · [Electrical and factory review](../HUMAN-REVIEW-BEFORE-ORDERING.md)
