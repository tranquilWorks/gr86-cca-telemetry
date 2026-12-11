# Before either Rev 2 order

**Hold both 25-board lots.** The current board has 10 open connections. All 120 operating shared-load and 36 receiver-input tests passed in simulation. [Current native design and measurements](layout-review/README.md)

| Open item | Proposed fix and evidence needed |
| --- | --- |
| Gate transition and heat | Direct gate drive at 16 V gave 1.984 W of channel loss in the 0.5 ns native charge model, including 1.922 W from simultaneous forward current. The high-side resistor trial raised that estimate. Obtain time-aligned gate, switch-node and current traces and both package temperatures. [Current, power and gate-edge evidence](cold-regression/fitted-checks/powered/commutation/README.md) |
| Downstream 5 V drop | The simulated minimum at U151 VIN was 4.750 V with the switch, copper and active GPS included. The wider manufacturing sensitivity reached 4.733 V. Measure the rail and actual receivers on the completed board, including loads and antenna. [Input voltages and test circuits](layout-review/README.md) |
| PCB routing | Finish the 10 reported connections, verify the shunt Kelvin path, bootstrap, feedback and actual gate timing, and preserve the 302-pad ground network. [Reopened board and open pins](layout-review/native-check.json) |
| Cold-start regulation and switching | Both 12 ns runs and the finer 8 V repeat passed. Verify the 16 V fine-step result and repeat on the routed design. [Discharged switching tests](cold-regression/discharged/README.md) |
| Low-bootstrap timing | Minimum simulated BST–SW was 6.319 V. TI specifies timing at 7 V. Request bounds at the measured bias or qualify another bias/controller design. The isolated 8.55/9.05 V auxiliary trial violated timing and rail limits. [Trial results](balanced-divider/evidence/auxiliary-gate.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Feedback and heat | Have the electrical owner confirm the inherited 12 mV FB-ripple criterion for this voltage-mode controller. Check final extracted parasitics and total device losses, then measure temperature at maximum dissipation. [Cycle data and modeled losses](balanced-divider/README.md) |
| Factory allocation | Confirm exact parts, lot quantities, loading allowance, stack, via plating and stencil with the factory. Two precision resistor values have a 5,000-piece packaging MOQ. [Sourcing register](cold-regression/fitted-checks/procurement.csv) |
| First article before the two lots | Capture local VIN, BST–SW, SW, FB, TP122, EN/PG and winding current on common triggers at hot/cold and low/high line. Include startup, brownout, recovery, unload and clock loss. Record scope bandwidth, probe loading, uncertainty, fitted lot, design commit and serial. [FA24 and FA26](../../ASC-R2D-power-eco/first-article.csv) |

Regenerate the production BOM, placement files, fabrication files, drawings and hashes from the fully checked final PCB.
