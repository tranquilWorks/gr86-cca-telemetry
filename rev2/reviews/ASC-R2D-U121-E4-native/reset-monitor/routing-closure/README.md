# Rev 2 control routing

**The five open connections on the E4.26 engineering PCB are closed.** KiCad 9.0.9 reopened the archived project and reported zero unconnected items, design-rule violations, schematic-parity findings or ERC findings. All 302 ground pads share one connected copper network. The gate-supply qualification still holds both production lots. [Editable engineering PCB](editable-KiCad.zip) · [DRC](drc.json) · [ERC](erc.rpt) · [Order review](../HUMAN-REVIEW-BEFORE-ORDERING.md)

| Check | Result |
|---|---|
| Startup comparator and enable | C132 moved to the back. U129 pin 1 now reaches the divider through 20.55 mm of trace to R147. U129 pin 4 reaches D125 through 36.46 mm. The U121 VCC-to-C133 path is 15.24 mm with two vias. [Measured terminal paths](pin-paths.csv) |
| Compensation monitor and current amplifier | U125 pin 3 reaches R141 through 163.29 mm and 14 vias. U126 pin 8 reaches R145 through 113.62 mm and nine vias. Their nearest same-layer switch-node edge gaps are 2.34 mm and 0.962 mm, respectively. These are geometric measurements. Analog pickup and switching transients still need qualification. [Path lengths and resistance](pin-paths.csv) · [Same-layer and adjacent-layer proximity](edge-proximity.csv) |
| Power copper | All segment and via identities, coordinates, layers and widths match E4.26 on 12 nets, including the 5 V output, FET source return, switch node, blocked input and Kelvin sense pair. The C186 connections remain 0.747 and 0.768 mm with zero vias. [Copper comparison](copper-check.json) |
| Independent fault controls | Isolating U129 pin 1, U129 pin 4, U125 pin 3, U126 pin 8 or C186 pin 1 on separate copies made KiCad report each intended open. Each copy retained schematic parity. [Cuts and native findings](open-pad-controls.json) |
| Population | The netlist and footprint check verified all 103 power-sheet references and 368 references on the other sheets. The board uses the E4.26 gate circuit. [Contract check](native-check.json) · [Power components](power-parts.csv) |

The six completed discharged damping comparisons each ran to 8.001 ms and delivered 903 complete cycles in the final millisecond. Their 5 V rails met the tested limits. Their minimum settled bootstrap voltages ranged from 2.933 to 5.156 V. The tests cover the earlier 102 pF feedback circuits. The exact circuit on the archived board still requires a passing cold start. [Individual cases](../local-bootstrap/cold-windows.csv) · [Inputs, cycles and accepted samples](../local-bootstrap/completed-cold-replays.zip)
