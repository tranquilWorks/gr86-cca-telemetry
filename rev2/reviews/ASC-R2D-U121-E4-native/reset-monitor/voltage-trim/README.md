# E4.22 voltage correction

## Reference-current follow-up

The 4,768 operating voltages passed the full uniform sweep. A finer test found that U122 current drops to zero for about 10 ns at unload on timing row 10. E4.24 changes C130 to 100 pF and holds at least 0.499 mA at both finer resolutions. The E4.22 schematic title blocks have also been corrected. All 224 archive members were compared, with changes only in the root and power-sheet title blocks. [Complete sweep](full-hot-matrix/README.md) · [E4.24 before and after](../reference-capacitor/README.md) · [Revision comparison](revision-check.json)

Changing R171 from 66.5 kΩ to **69.8 kΩ** raised the worst hot receiver test from **4.899619 V to 4.904177 V**. The specification at TP122 is 4.900–5.100 V. This case uses timing row 14, a 64 mA GPS load and the full switched load on the sensor branch. Both copper constructions now pass that previously failing case. [Paired results](receiver-regression.csv) · [Four exact circuits and logs](receiver-regression.zip)

| Hot copper in receiver test | E4.21 minimum | E4.22 minimum |
| --- | ---: | ---: |
| Standard construction | 4.899998 V | 4.904566 V |
| 80% trace width and 18 µm barrel plating | 4.899619 V | 4.904177 V |

R171 is Vishay TNPW060369K8BEEA, 69.8 kΩ, ±0.1%, 25 ppm/°C, on the existing 0603 land. Its BOM entry, board and schematic agree. The 467-component archive reopened with zero DRC, ERC and schematic-parity findings and all 302 ground pads connected. The copper, lands, vias and zone fill compare identically to E4.21. All 4,784 netlist-generated input rows were checked against their E4.21 predecessors. Only the equivalent upper feedback resistance changed. The 16,384 static tolerance corners gave 4.967349–5.056294 V. [Editable KiCad project](editable-KiCad.zip) · [Schematic PDF](schematics.pdf) · [Native checks](native-check.json) · [Copper comparison hashes](geometry-identity.json) · [Parts](power-parts.csv) · [DC extrema](dc-extrema.csv) · [Issued input hashes](issued-inputs.csv.gz) · [Vishay resistor listing](https://www.digikey.com/en/products/detail/vishay-dale/TNPW060369K8BEEA/1606978)

The older five-open board overshot 5.100 V on 144 issued rows. Its worst row, main 4384, reached 5.102402 V. On the fully routed E4.21 it reached about 5.08224 V. In a separate half-load-split screen, increasing R171 improved low-side margin while raising the peak. E4.22 gave 4.907463–5.086975 V in the selected thinner-copper cases. [Historical full sweep](../compact-inputs/full-hot-matrix/README.md) · [Lower resistor trials](lower-trims.csv) · [Higher resistor trials](higher-trims.csv)

## Receiver, sensor and regulator checks

All 72 receiver simulations passed. At 0.1875 µs maximum step the actual solver samples put the worst thin-copper receiver test at 4.899721 V before the trim and 4.904290 V after it. At 0.375 µs they gave 4.899641 V and 4.904212 V. The original standard-width case was within 2 µV of the threshold and changed sign at finer resolution. The thinner-copper failure repeated at every resolution. [Load-step plot](receiver-load-step.pdf) · [Accepted samples before](receiver-step-before.csv) · [After](receiver-step-after.csv) · [Fine comparison](resolution-accepted-thin.csv) · [Standard-width comparison](resolution-standard.csv) · [Thin-copper comparison](resolution-thin.csv) · [Exact decks and logs](receiver-resolution.zip)

| E4.22 simulation | Result | Evidence |
| --- | --- | --- |
| Shared 5 V rail | All 240 operating cases passed, 4.906288–5.092317 V. All 120 deliberately hard-connected banks failed the screen. | [Standard copper](standard/shared.csv) · [Thinner copper](wider/shared.csv) |
| Downstream converter inputs | TP122 stayed within 4.904177–5.086626 V. Minimum local inputs were 4.738170 V at U151, 4.830601 V at U1401 and 4.806105 V at U403. | [Standard copper](standard/receivers.csv) · [Thinner copper](wider/receivers.csv) |
| Sensor power | All 1,536 sensor cases passed their port screens. Connector voltage reached 4.903663 V minimum and estimated remote voltage reached 4.808663 V. | [Standard copper](standard/sensor.csv) · [Thinner copper](wider/sensor.csv) |
| Pressure accuracy | A 0.24 Ω hot loop gave up to 3.052 psi total error against the proposed ±3 psi budget. A 0.20 Ω hot loop gave at most 2.949 psi across both constructions. The loop includes both wires and the contacts. | [Standard copper](standard/pressure.csv) · [Thinner copper](wider/pressure.csv) |
| Brownout and recovery | All 132 local profiles and four fine-step repeats passed the rail, enable and protection screens. All 32 protected-input cases completed with two starts. All 16 hiccup cases recovered without tripping. | [Local profiles](restart/averaged.csv) · [Fine repeats](restart/fine.csv) · [Protected input](restart/main.csv) · [Hiccup](restart/hiccup.csv) · [Circuits](restart/circuits.zip) |
| Small-signal loop | All 204,472,320 modeled profiles met the specified margins across three modulator-gain values. An independent 4,097-frequency calculation found 45.6570° minimum phase margin and 8.9705 dB minimum gain margin in the respective limiting trials. | [Low gain](loop/gain-.87.json) · [Nominal gain](loop/gain-1.json) · [High gain](loop/gain-1.13.json) · [Fine check](loop/refined.json) |

Both 25-board orders remain on hold. At 16 V the active driver with identified diodes reached 62.6 A of simultaneous MOSFET current. A passive trial reduced the peak to 1.53 A over six captured cycles. The board retains direct drive. Cold-start bootstrap voltage and closed-loop switching still require qualification. [Gate trials](gate-transitions/README.md) · [Fabrication inspection](stencil/README.md) · [Electrical and factory review](../HUMAN-REVIEW-BEFORE-ORDERING.md)
