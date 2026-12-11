# E4.21 routed Rev 2 board

**The archived four-layer board has zero open connections, zero DRC violations and zero ERC or schematic-parity findings.** KiCad 9.0.9 reopened the archive and checked all 467 components. All 302 ground pads share one connected island. Cutting each of the three repaired nets in a separate copy produced exactly the corresponding open in native DRC. Both 25-board lots remain on hold for electrical and factory qualification. [Editable KiCad archive](editable-KiCad.zip) · [Schematic PDF](schematics.pdf) · [DRC](drc.json) · [ERC](erc.rpt) · [Parts and netlist check](native-check.json) · [Three fault controls](open-fault-controls.zip)

| Connection | Routed length | Through-vias |
| --- | ---: | ---: |
| Bootstrap, U121.17 to C124.1 | 5.04 mm | 1 |
| Switch return, C124.2 to U121.19 | 9.58 mm | 2 |
| Clock sync, U124.6 to U121.8 | 34.72 mm | 4 |
| Shunt sense positive, R142.2 to U126.2 | 8.72 mm | 1 |
| Shunt sense negative, R142.3 to U126.3 | 17.18 mm | 1 |

C124 moves to the front of the board and uses the Murata GCM155R71H104KE02D, 100 nF, 50 V, X7R, ±10%, AEC-Q200, on a 0402 land. C122 and C129 retain their TDK 0805 parts. Reverting any one of the three MPNs independently causes the fitted-part check to fail. The hot bootstrap trace resistance is 13.47 mΩ outbound and 15.26 mΩ on the switch return. The shunt sense leads are 8.46 mm different in length. The compensation route spans 78.95 mm with nine vias. Qualify pickup on both nets during switching. [Extracted paths](signal-paths.csv) · [Fitted parts](power-parts.csv) · [Independent contract](contract.json) · [Netlist](schematic-netlist.xml.gz) · [Murata characterization](https://ds.murata.com/simsurfing/mlcc.html?partnumbers=%5B%22GCM155R71H104KE02%22%5D) · [Assembly part C85858](https://jlcpcb.com/partdetail/MurataElectronics-GCM155R71H104KE02D/C85858)

The board has 34 surface-mount land contacts with 34 distinct through-drills. Specify filled, planarized, copper-capped holes and have the assembler confirm the stencil at the converter and bootstrap capacitor. For the two lots, C122/C129 require 100 of the same TDK part before loading allowance, and C124 requires 50. Confirm actual allocation with the assembler. [Exact affected lands](solder-land-drills.csv) · [Via covering](https://jlcpcb.com/help/article/pcb-via-covering) · [TDK authorized distribution](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA4J1X7R2A225K125AC)

The 8 V and 16 V fine-step startup baselines passed. The 10 Ω gate experiment still predicts a 32.3 A shared-current pulse, and increasing to 15 Ω introduces a pulse at low line. The as-routed PCB retains direct gate drive. [Cold-start waveforms](../cold-regression/discharged/README.md) · [Gate results](../cold-regression/fitted-checks/powered/commutation/low-side/README.md) · [Preorder review](../HUMAN-REVIEW-BEFORE-ORDERING.md)

## Subsequent voltage tests

The later receiver sweep found one undervoltage per copper construction. E4.22 alters R171 on identical copper and repeats the failing case. [36 standard-construction receiver cases](standard/receivers.csv) · [36 thinner-copper receiver cases](wider/receivers.csv) · [E4.22 correction](../voltage-trim/README.md)
