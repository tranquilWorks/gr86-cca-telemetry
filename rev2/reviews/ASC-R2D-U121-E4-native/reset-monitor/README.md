# E4.11 main 5 V regulator

**Hold both 25-board orders.** E4.11 addresses the missed 6 ms startup target and the repeated brownout restart. It replaces the earlier enable-bias capacitors with a TPS389001-Q1 reset supervisor. A second comparator cuts enable independently on a fast input drop. The board in this directory is an engineering layout. [Open checks and proposed fixes](HUMAN-REVIEW-BEFORE-ORDERING.md) · [Power schematic](evidence/power-schematic.pdf) · [Previous trial and failures](../fast-cutoff/README.md)

| Check | Measured in simulation or CAD |
| --- | --- |
| Slow input brownout | All eight weak-source, loaded ramps gave one shutdown and one restart. The lowest enabled sample before shutdown was 4.958 V. [Eight traces summarized](evidence/brownout.csv) |
| Repeated auxiliary interruptions | All 36 cases passed. At 8 V and 16 V the controller enable released after both qualification intervals. At 6 V it stayed off. The test includes 2 and 100 µs interruptions to 0.2, 1.0 and 1.45 V. [Every case and release time](evidence/bias-cycles.csv) |
| Sudden input drop | Each of 24 combinations crossed the disable threshold once when dropping from 16 V to 0, 6 or 6.5 V. These records measure the EN pin. [Cutoff delays](evidence/enable-sag.csv) |
| Initial startup comparison | E4.10 passed 110 of 132. E4.11 passed 132 of 132 with the initial supervisor timing approximation. The lowest regulated sample was 4.913 V. The independent protected-input test restarted in all 32 cases. [Initial local tests](evidence/initial-delay/local.csv) · [Initial protected-input results](evidence/initial-delay/main.csv) |
| Feedback and stability | 16,384 DC combinations gave 4.95775–5.04659 V and at least 0.553 mA shunt current. All 4,259,840 small-signal profiles cleared the selected margins. The limiting cases repeated at 48.653° phase margin and 11.200 dB gain margin. All 133,120 grouped output-stage rows matched E4.8 byte for byte. [DC extrema](evidence/dc-extrema.csv) · [AC results](evidence/loop-summary.json) · [Fine check](evidence/loop-refined.json) · [Full stage matrix](../branch-damping/evidence/loop) |
| Native design | KiCad 9 verified all 95 power references, the 368 electrical references elsewhere, the new DSE0006A pad geometry and schematic ERC. [Connectivity checks](evidence/native-check.json) · [Footprint load results](evidence/lands.csv) · [ERC](evidence/erc.rpt) |

U130 uses a 51.1 kΩ / 10 kΩ sense divider with 133 kΩ hysteresis feedback. U131 compares the same sense node to a separate threshold derived from the 2.5 V reference through 13.3 kΩ / 10 kΩ. The CT pin on U130 is open. R137 is 88.7 kΩ. The netlist specifies every fitted part and pin. [Engineering parts](evidence/power-parts.csv) · [Power contract](power-contract.json) · [TI package land](https://www.ti.com/lit/ml/mpds287a/mpds287a.pdf)

The current delay fixture uses TI's typical 18 µs falling and 25 µs rising sense delays at 3.3 V and 325 µs power-on time. It also exercises 8–40 µs assertion, 15–50 µs release, 100–650 µs power-on and 100–700 ns comparator-delay assumptions. The bounds are sensitivities. The initial-delay files retain the earlier approximation for independent comparison. [Supervisor fixture](replay/supervisor.py) · [TI supervisor timing, Table 7.6](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf#page=5) · [Comparator characteristics](https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf#page=17)

## Replay

Extract the issued E3 archive into a new directory. Overlay the schematic ZIP there. For the layout check, overlay the engineering layout ZIP into the same directory. It includes project settings, copper rules and the candidate board. The plots, order files and supplier package from E3 describe the earlier design. [Baseline source](../../ASC-R2D-U121/editable-PWR-E3.zip) · [Schematic overlay](schematic-delta.zip) · [Engineering layout](engineering-layout.zip)

Run from this directory with KiCad 9.0.9, Python 3, ngspice 39 and the original issued main and timing CSVs.

```sh
kicad-cli sch export netlist --format kicadxml -o candidate.xml work/cad/GR86_Rev1.kicad_sch
kicad-cli sch erc --exit-code-violations -o erc.rpt work/cad/GR86_Rev1.kicad_sch
kicad-cli pcb drc --schematic-parity --exit-code-violations -o drc.rpt work/cad/GR86_Rev1.kicad_pcb
python3 replay/contract.py e3.xml candidate.xml power-contract.json work/cad work/check
python3 replay/bias_cycle.py candidate.xml power-contract.json work/bias
python3 replay/supervisor_edges.py candidate.xml power-contract.json work/sag
python3 replay/enable_window.py candidate.xml power-contract.json work/brownout
python3 replay/matrix.py candidate.xml power-contract.json work/local
python3 replay/issued.py candidate.xml power-contract.json ../../ASC-R2D-power-eco work/issued
python3 replay/issued_refine.py work/issued work/fine
sha256sum -c SHA256SUMS
```
