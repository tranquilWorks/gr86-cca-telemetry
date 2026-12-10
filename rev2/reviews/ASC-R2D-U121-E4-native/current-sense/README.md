# E4.2 winding-current feedback

**Current engineering revision.** [E4.6 schematic, test results and order hold](../protected-start/README.md)

**Hold both lots.** This engineering schematic corrects the long current-limit interval after a 6 V sag in the reservoir tests. A hard short at the local input drives up to 12.93 A backward through the winding. The complete input circuit also shows repeated enables in the hot parameter profile. The worst positive current in the old report excluded reverse current. The signed audit below supersedes that measurement for E4.2. [Schematic PDF](evidence/power-schematic.pdf) · [Editable delta](schematic-delta.zip) · [Both current directions](evidence/polarity.csv)

## Circuit and results

R142 senses the current between L121 and the output capacitors. U126, an INA240A4-Q1, applies a gain of 200 to the 5 mΩ shunt voltage. U127 compares that voltage with 1.208 V from U128 and the 10.7 kΩ / 10 kΩ divider. D123 and 4.3 kΩ feed the comparator output to FB. R130 is 523 Ω. The native symbol gives R142 separate force and sense connections. Its physical split land is still unassigned. The schematic passes ERC with zero errors or warnings. All 70 references on this sheet and 368 references elsewhere passed the exported connectivity checks. [Parts](evidence/power-parts.csv) · [ERC](evidence/erc.rpt) · [Connectivity](evidence/native-check.json) · [Shunt land, page 3](https://s.resistor.today/shop/products/epdf/PCSR2512.pdf)

| Test | Finding |
| --- | --- |
| Matched control | At 8 V, 0.99 A and with the bank connected, opening only D123 yields 3,533 consecutive clock-equivalents of limiting. Connecting it reduces that to 17. The 9.5 V and 16 V controls agree. [Controls](evidence/controls.csv) |
| 132 local-input tests | All met their voltage windows with protection timeouts disabled. Six exceeded the 128-clock duration screen, down from 46 in E4. All 12 cases with the 16→0 V local short exceeded 3.7 A in reverse. The worst was −12.929 A at 10.112 ms. The lowest rail excursion across the cases was −0.809 V. These are averaged winding values. Switching ripple requires a separate check. [Every case](evidence/averaged.csv) · [Signed extrema](evidence/polarity.csv) · [Worst reverse trace](evidence/worst-reverse.csv.gz) · [Fine-step results](evidence/fine.csv) · [Fine traces](evidence/refined-traces.zip) |
| Explicit retry | All 12 tests with a 6 V floor finished with zero timeouts. At a 0 V floor with the bank isolated, the cold and hot models requested a timeout, and ngspice then aborted. Recovery is unverified for those two runs. [Trip times and solver status](evidence/hiccup.csv) |
| Controlled reservoir | All 24 runs recovered inside 4.90–5.10 V. None reached the limiter in the continuous-duration model. The bank itself ended as low as 4.364 V at 130 ms. [Reservoir voltage and timing](evidence/reservoir.csv) |
| Protected battery input | All 32 145 ms runs reached the final voltage window. The front end prevented the large reverse surge during battery loss. Worst reverse current was −0.583 A. All 16 hot-profile runs enabled repeatedly as the front end ramped, with up to ten starts per run including the return of power. The longest interval of limiting was 362 clock-equivalents. In the representative 9.5 V case EN rose five times on cold start and five on return. [32 results](evidence/main.csv) · [Enable and current waveform](evidence/main-restarts.csv.gz) |
| Loop | All 16,384 small-signal cases exceeded 45° phase and 6 dB gain margin. Minimums were 46.40° and 9.95 dB with both auxiliary limiters inactive. This linear calculation does not test regulation during limiting. [Summary](evidence/loop-summary.json) · [Full grid](evidence/loop-grid.csv.gz) |
| Controller macro | The E4 predecessor's unforced closed-loop restart aborted at 18.701 µs in the vendor macro's internal branch under ngspice KLU. This supplies no cycle-level startup validation for either version. [Deck](evidence/e4-vendor-restart.cir) · [Solver result](evidence/e4-vendor-restart.log) · [TI model](https://www.ti.com/lit/zip/SNVMBL1) |

The local short clamps the source side of R110. The protected battery test shorts MAIN upstream of the protection circuit. The distinction changes the discharge path and the severity of the event. During the modeled hot slow ramp COMP reaches approximately 4.2 V before the first enable. The error amplifier and 3.3 V clock supply are behavioral approximations while the buck is off. Temperature labels identify correlated parameter sets. The operating model assumes a ±45 mA threshold shift. A duration divided by clock period estimates limit events. Silicon implements a valley detector and a proprietary duty limiter. [Controller operation, sections 8.3.10–11](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=24) · [Sense amplifier](https://www.ti.com/lit/ds/symlink/ina240-q1.pdf) · [Comparator](https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf)

## Proposed fixes tested

A series blocking diode prevented the local input short from drawing the reservoir backward. A 1 ms enable delay alone after adding the diode reduced the number of starts in the hot 9.5 V test to two, but still left 383 clock-equivalents of limiting. Applying a small feedback bias while soft start was below 125 mV cleared that same protection indicator in the targeted trial. Three bias resistor values were tested. One alternate 16 V delay trial did not converge. These nine cases per variant use a preliminary diode model. [54 matched trials](evidence/isolation.csv)

## Reproduce

Use KiCad 9.0.9, Python 3.11, awk and ngspice 39. From this directory, extract the original E3 archive into two separate directories. Overlay the E4.2 delta on one. The archive carries no revised PCB.

```sh
mkdir -p work/e3 work/sense
python3 -m zipfile -e ../../ASC-R2D-U121/editable-PWR-E3.zip work/e3
python3 -m zipfile -e ../../ASC-R2D-U121/editable-PWR-E3.zip work/sense
python3 -m zipfile -e schematic-delta.zip work/sense
kicad-cli sch export netlist --format kicadxml -o work/e3.xml work/e3/cad/GR86_Rev1.kicad_sch
kicad-cli sch export netlist --format kicadxml -o work/sense.xml work/sense/cad/GR86_Rev1.kicad_sch
kicad-cli sch erc --exit-code-violations -o work/erc.rpt work/sense/cad/GR86_Rev1.kicad_sch
python3 replay/contract.py work/e3.xml work/sense.xml power-contract.json work/sense/cad work/check
python3 replay/matrix.py work/sense.xml power-contract.json work/matrix
python3 replay/audit.py work/matrix work/audit
python3 replay/main.py work/sense.xml power-contract.json ../../../ASC-R2D/tools/system_models/keycycle.cir work/main
python3 replay/controls.py work/sense.xml power-contract.json work/controls
python3 replay/hiccup.py work/sense.xml power-contract.json work/hiccup
python3 replay/reservoir.py work/sense.xml power-contract.json work/reservoir
python3 replay/stability.py work/sense.xml power-contract.json work/loop
python3 replay/isolation.py work/matrix work/main work/alternatives
```

All 132 local decks regenerated byte-for-byte from the exported Kelvin-connected schematic. The upstream fixture is pinned to Git blob `6152bde63d45bb76eb8c64a859c5c8ec4d1210bb`. [Deck hashes](evidence/deck-identities.csv) · [Upstream model](../../../ASC-R2D/tools/system_models/keycycle.cir) · [Original assignment](../../ASC-R2D-U121-timing.md)
