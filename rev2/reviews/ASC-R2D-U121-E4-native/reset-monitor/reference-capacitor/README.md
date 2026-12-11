# E4.24 reference-current correction

**Hold both production lots.** C130 changes from 10 nF to 100 pF on the existing 0603 land. In the hot thinner-copper unload case, U122 previously reached zero reverse current. The revised board held 0.502221 mA at the finest step against the 0.120 mA requirement. The TP122 minimum was 4.907668 V. The gate network on this board is still direct drive. [Before edge samples](before-edge.csv) · [After edge samples](after-edge.csv) · [Fine comparison](fine-comparison.csv) · [Editable KiCad project](editable-KiCad.zip) · [Schematic PDF](schematics.pdf)

| Hot board, timing row 10 | 10 nF fitted | 100 pF fitted |
| --- | ---: | ---: |
| Minimum U122 current at 0.1875 µs maximum step | 0 mA | 0.499189 mA |
| Time below 0.120 mA at 0.1875 µs maximum step | 10.635 ns | 0 ns |
| Minimum U122 current at 0.046875 µs maximum step | 0 mA | 0.502221 mA |
| Time below 0.120 mA at 0.046875 µs maximum step | 10.367 ns | 0 ns |

The solver shortened its steps at the 8 ms unload edge. The earlier 0.25 µs uniform export skipped the excursion between its samples. The applied load fixture and piecewise reference model set the edge shape. The figures describe the simulation. The 470 pF part also passed this case, and 1 nF failed. At each of six capacitances, the placement and 10 Ω series-resistance controls used the same excitation. [18 matched trials](capacitor-trials.csv) · [Exact simulation decks, logs and edge samples](edge-replays.zip) · [E4.22 full voltage sweep and sampling](../voltage-trim/full-hot-matrix/README.md)

C130 is KEMET C0603C101F5GACAUTO, 100 pF, 50 V, C0G, ±1%, JLC C3839226. TI permits LM4030 operation without an external capacitor and with capacitance up to 10 µF. The issued sweeps cover 98–102 pF. The routing, pads, drill positions, filled copper and ground connectivity match E4.22. The archived 467-component board reopened with zero DRC, ERC or parity findings. Each of the 4,784 issued rows was checked against its previous deck. Only C130 changed in the averaged electrical inputs. [Manufacturer part listing](https://jlcpcb.com/partdetail/KEMET-C0603C101F5GACAUTO/C3839226) · [TI reference](https://www.ti.com/product/LM4030) · [Native identity](identity.json) · [BOM](power-parts.csv) · [Input hashes](issued-inputs.csv.gz) · [ERC](erc.rpt) · [DRC](drc.json) · [Board netlist](schematic-netlist.xml.gz)

All 72 receiver tests and 132 brownout cases passed. The refined regulator margins were 45.657° and 8.971 dB. All 4,768 operating and timing cases passed on every accepted solver step. The regulated TP122 minimum was 4.907469 V, the full-run peak was 5.093181 V and the minimum shunt current in regulation was 0.499180 mA. All 16 fault controls failed as expected. Gate qualification and cold-start qualification remain open. [Complete matrix and matched inputs](full-hot-matrix/README.md) [Electrical tests and proposed fixes](tests/README.md) [Gate and bias trials](../voltage-trim/gate-transitions/README.md) · [Order review](../HUMAN-REVIEW-BEFORE-ORDERING.md)
