# Before either Rev 2 order

**Hold both 25-board lots.** The C131 repair removed the reproduced TP122 dip in the initial copper replays. The editable board still has 16 open connections. [Copper test and matched fault](cold-regression/fitted-checks/power-distribution.md) · [CAD checks](cold-regression/E4.19-native-check.json)

| Open item | Proposed fix and evidence needed |
| --- | --- |
| Gate transition and heat | The fitted-curve 4.7 Ω high-side trial at 16 V gave 7.01 W and 2.04 W at different time steps. Retain direct drive for characterization, capture the gate/drain transitions and measure both package temperatures. [Measured cycles and incomplete runs](cold-regression/fitted-checks/powered/README.md) |
| Downstream 5 V drop | The operating cases passed at TP122 with actual supply and return copper. The main branch fell to 4.776 V ahead of the isolation switch, and U1401 VIN fell to 4.837 V. Check U151 VIN after the switch and the active GPS load. [Return copper, faults and simultaneous loads](cold-regression/fitted-checks/return-copper/README.md) |
| PCB routing | Finish the 16 open connections. The half-bridge now connects to the winding. Verify the input, gate, bootstrap, feedback and Kelvin loops on the fully routed layout. Preserve all 302 connected ground pads. [Latest native board DRC](cold-regression/E4.19-drc.json.gz) · [Ground network](cold-regression/fitted-checks/ground.json) |
| Cold-start regulation and switching | Both 12 ns runs and the finer 8 V repeat passed. Verify the 16 V fine-step result and repeat on the routed design. [Discharged switching tests](cold-regression/discharged/README.md) |
| Low-bootstrap timing | Minimum simulated BST–SW was 6.319 V. TI specifies timing at 7 V. Request bounds at the measured bias or qualify another bias/controller design. The isolated 8.55/9.05 V auxiliary trial violated timing and rail limits. [Trial results](balanced-divider/evidence/auxiliary-gate.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Feedback and heat | Have the electrical owner confirm the inherited 12 mV FB-ripple criterion for this voltage-mode controller. Check final extracted parasitics and total device losses, then measure temperature at maximum dissipation. [Cycle data and modeled losses](balanced-divider/README.md) |
| Factory allocation | Confirm exact parts, lot quantities, loading allowance, stack, via plating and stencil with the factory. Two precision resistor values have a 5,000-piece packaging MOQ. [Sourcing register](cold-regression/fitted-checks/procurement.csv) |
| First article before the two lots | Capture local VIN, BST–SW, SW, FB, TP122, EN/PG and winding current on common triggers at hot/cold and low/high line. Include startup, brownout, recovery, unload and clock loss. Record scope bandwidth, probe loading, uncertainty, fitted lot, design commit and serial. [FA24 and FA26](../../ASC-R2D-power-eco/first-article.csv) |

Regenerate the production BOM, placement files, fabrication files, drawings and hashes from the fully checked final PCB.
