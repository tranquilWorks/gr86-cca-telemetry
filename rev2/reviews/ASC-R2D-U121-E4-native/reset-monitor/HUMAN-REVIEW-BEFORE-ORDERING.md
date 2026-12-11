# Before either Rev 2 order

**Hold both 25-board lots.** E4.19 passed all 4,768 issued averaged voltage cases. The failed E4.18 cold-start switching run made a separate full-waveform replay necessary. [Current editable project and checks](cold-regression/fitted-checks/README.md)

| Open item | Proposed fix and evidence needed |
| --- | --- |
| Gate transition and heat | All 30 fitted precharged switching cases passed. A 4.7 Ω high-side trial passed the same 30 but still produced elevated modeled losses. Validate characterized MOSFET switching and temperature on the final layout. [Switching measurements, trials and benchmark](cold-regression/fitted-checks/powered/README.md) |
| Downstream 5 V drop | TP122 now connects to the shunt output. C127 is connected. With the C131 damping branch open, the distributed model still reaches 4.877406 V. Complete that branch, extract actual power and return paths and replay with simultaneous loads. [Per-case results and proposed repair](cold-regression/fitted-checks/power-distribution.md) |
| PCB routing | Finish the 18 open connections. The half-bridge now connects to the winding. Verify the input, gate, bootstrap, feedback and Kelvin loops on the fully routed layout. Preserve all 302 connected ground pads. [Latest native board DRC](cold-regression/E4.19-drc.json.gz) · [Ground network](cold-regression/fitted-checks/ground.json) |
| Cold-start regulation and switching | E4.19 recovered the 8 V heavy-step minimum from 4.684686 to 4.913476 V. Complete fine-step repeats at both input limits and confirm the results on the fully routed board. [Matched switching tests](cold-regression/discharged/README.md) |
| Low-bootstrap timing | Minimum simulated BST–SW was 6.319 V. TI specifies timing at 7 V. Request bounds at the measured bias or qualify another bias/controller design. The isolated 8.55/9.05 V auxiliary trial violated timing and rail limits. [Trial results](balanced-divider/evidence/auxiliary-gate.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Feedback and heat | Have the electrical owner confirm the inherited 12 mV FB-ripple criterion for this voltage-mode controller. Check final extracted parasitics and total device losses, then measure temperature at maximum dissipation. [Cycle data and modeled losses](balanced-divider/README.md) |
| Factory allocation | Confirm exact parts, lot quantities, loading allowance, stack, via plating and stencil with the factory. The two precision resistor values have a manufacturer packaging MOQ of 5,000 pieces. [Power-sheet sourcing register](cold-regression/fitted-checks/procurement.csv) |
| First article before the two lots | Capture local VIN, BST–SW, SW, FB, TP122, EN/PG and winding current on common triggers at hot/cold and low/high line. Include startup, brownout, recovery, unload and clock loss. Record scope bandwidth, probe loading, uncertainty, fitted lot, design commit and serial. [FA24 and FA26](../../ASC-R2D-power-eco/first-article.csv) |

Regenerate the production BOM, placement files, fabrication files, drawings and hashes from the fully checked final PCB.
