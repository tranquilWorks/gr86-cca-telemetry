# E4.17 voltage margin and PCB review

**Hold both 25-board orders.** The revised circuit raised the fine-step minimum on the limiting 8 V load step from 4.900759 V to 4.910048 V. The same ten previously limiting cases stayed between 4.910048 V and 5.093292 V. All 4,768 positive issued cases passed and all 16 hard-connected-bank controls produced the expected failure. The issued positive range was 4.910008–5.098849 V. [Every issued result](evidence/issued.csv.gz) · [Independent verdicts](evidence/verdicts.csv.gz) · [Solver retries](evidence/retry-controls.csv) The fine-step positive extremes were 4.910048 V and 5.098657 V. [Fine-step repeats](evidence/issued-fine.csv) [Before and after traces](evidence/voltage-margin.pdf) · [Plotted samples](evidence/voltage-margin.csv.gz) · [Ten fine-step cases](evidence/previous-extremes.csv)

A separate fine-step repeat of the 16 V unload on main row 1654 reached 5.098657 V, leaving 1.34 mV to the upper limit on this case. The 66.5 kΩ divider trial (E4.18) measured 4.905424–5.093839 V over eight selected rows. E4.16 exceeded the upper voltage limit on 64 positive rows and was rejected. Its worst row reached 5.102445 V. [Unload repeats](evidence/unload-fine.csv) · [Five divider values](evidence/setpoint-trials.csv) · [E4.18 fine-step measurements](evidence/E4.18-first-fine.csv)

E4.17 uses 1.69 kΩ at R124, 150 nF at C125, 330 Ω at R133 and 69.8 kΩ at R171. The active high-side and low-side MOSFETs are BUK9M43-100EX and BUK9M120-100EX respectively. All original pin connections and lands are retained. The complete project contains schematics, PCB, project settings, component libraries and models. [Editable KiCad project](editable-project.zip) · [Schematic PDF](evidence/schematic.pdf) · [Fitted parts](evidence/power-parts.csv) · [Six component changes](evidence/fitted-delta.json) · [Native verification](evidence/contract-check.json)

All 132 startup and restart simulations passed. The lowest recovered rail was 4.932079 V in the specified recovery window. All 16 overload-timer simulations recovered with zero trips. The independent DC sweep covered 16,384 component and reference combinations. [Startup and restart results](evidence/startup-restart.csv) · [Overload-timer results](evidence/hiccup.csv) · [DC extremes](evidence/dc-extrema.csv)

All 204,472,320 settled-loop cases met the 45° phase-margin and 6 dB gain-margin criteria, including exactly one unity crossing. The smallest phase margin was 45.66° and the smallest gain margin was 8.97 dB. Each of three modulator gains (0.87×, 1.00× and 1.13×) was checked over the 0.035–0.340 Ω channel-resistance endpoints, 32 compensation corners, 16 ripple-filter corners and the output-stage cases. These are sampled engineering assumptions. E4.15's 2.49 kΩ network failed stability and seven local restart cases. E4.16's 1.50 kΩ network passed the restart cases but reached only 40.31° in the wider loop screen. [Low gain](evidence/loop-low.json) · [Nominal gain](evidence/loop-nominal.json) · [High gain](evidence/loop-high.json) · [Design alternatives](evidence/candidate-loops.csv)

All 302 ground pads now connect to one copper network. The editable board has 35 remaining open connections, zero other KiCad DRC findings, zero schematic-parity findings and zero ERC findings. [Ground continuity by pin](evidence/ground-continuity.json) · [Native board report](evidence/board-drc.json.gz) · [ERC](evidence/ERC.rpt)

The discharged 7–8 ms switching observation, low-bootstrap timing comparison, completed routing and thermal qualification, factory allocation and serial-linked first article still gate release. The position-specific device model uses finite gate resistance and constant capacitances. In the E4.14 powered runs, integrated positive gate-feed current was 17.99–26.90 mA. TI specifies a minimum 40 mA VCC regulator current limit. Total VCC current also includes controller operation and bootstrap losses. The actual bias and temperature dependence still need measurement. [Gate current by cycle](evidence/E4.14-gate-current.csv) · [TI regulator conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=18) · [First-article checklist](../HUMAN-REVIEW-BEFORE-ORDERING.md)

DigiKey listings checked on December 10 showed 1,830 high-side devices and 581 low-side devices. The quoted quantities come from indexed distributor listings. For two lots of 25, JLC needs 50 of each plus the factory loading allowance. Obtain the exact allocation and the PCB stack confirmation before placing either order. [High-side listing](https://www.digikey.com/en/products/detail/nexperia-usa-inc/BUK9M43-100EX/5981251) · [Low-side listing](https://www.digikey.com/en/products/detail/nexperia-usa-inc/BUK9M120-100EX/5981237) · [JLC sourcing terms](https://jlcpcb.com/help/article/pcba-parts-sourcing-instruction)

## Reproduce the results

Extract the project and regenerate the native XML. Apply the E3 component contract with the corrected capacitor labels. Use the issued main and timing CSVs from the original power ECO. The switching tests also require the controller model and ngspice XSPICE modules. [Native XML](evidence/native.xml.gz) · [Fitted contract](power-contract.json) · [Rating corrections](../recovery-clamp/evidence/corrected-capacitors.json) · [Replay scripts](../replay)

```sh
kicad-cli sch export netlist --format kicadxml -o candidate.xml cad/GR86_Rev1.kicad_sch
python3 ../replay/contract.py e3.xml candidate.xml power-contract.json cad checks --rating-corrections ../recovery-clamp/evidence/corrected-capacitors.json
python3 ../replay/issued.py candidate.xml power-contract.json issued_inputs issued
python3 ../replay/resolve_issued.py issued retries
python3 ../replay/case_verdicts.py issued/issued.csv verdicts --retries retries/resolved.csv
python3 ../replay/matrix.py candidate.xml power-contract.json local
for gain in .87 1 1.13; do
    python3 ../replay/sync_loop.py candidate.xml power-contract.json "loop-$gain" --modulator-scale "$gain"
done
```
