# Before either Rev 2 order

**Hold both 25-board lots.** The E4.18 discharged switching test failed at 8 V. TP122 fell to 4.684686 V. [Current editable project and results](balanced-divider/README.md)

| Open item | Proposed fix and evidence needed |
| --- | --- |
| Gate transition and heat | The 22 Ω trial failed at 7.8 V under heavy load. The 10 Ω high-side trial produced high-side pulses below 50 ns. Keep both out of the fitted project. Check the fitted direct-drive overlap with characterized MOSFETs and measure temperature. [Waveforms and failed trial](gate-review/README.md) |
| Downstream 5 V drop | Complete TP122 to R128. Apply the branch currents to the extracted resistance matrix and verify voltage at the remote loads. [Trace extraction](gate-review/README.md) |
| PCB routing | Finish the 23 open connections, including controller feedback, sense and power nets. Preserve all 302 connected ground pads. Refill, run native ERC, DRC and schematic parity, then check the input loop, bootstrap loop, Kelvin returns and compensation routing. [Open nets](balanced-divider/evidence/open-connections.json) |
| Cold-start regulation and switching | E4.18 failed row 14 at 8 V with 4.684686 V minimum and 134.61 ns minimum off-time. The 16 V solver stopped after recording a second undervoltage. Test removal of R137 and a 47 nF C137 against cold starts, resets, heavy steps and unloads. Confirm with the fitted device model and first article. [Traces, circuit inputs and candidate](cold-regression/README.md) |
| Low-bootstrap timing | Minimum simulated BST–SW was 6.319 V. TI specifies timing at 7 V. Request bounds at the measured bias or qualify another bias/controller design. The isolated 8.55/9.05 V auxiliary trial violated timing and rail limits. [Trial results](balanced-divider/evidence/auxiliary-gate.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Feedback and heat | Have the electrical owner confirm the inherited 12 mV FB-ripple criterion for this voltage-mode controller. Check final extracted parasitics and total device losses, then measure temperature at maximum dissipation. [Cycle data and modeled losses](balanced-divider/README.md) |
| Factory allocation | Obtain lot coverage for BUK9M43-100EX, BUK9M120-100EX, TPS389001QDSERQ1 (C2066939), WSK25125L000FEA (C1517444) and TNPW060366K5BEEA. Require 50 of each fitted part plus the factory loading allowance. Confirm the stack and stencil with JLC. [Fitted list](balanced-divider/evidence/power-parts.csv) · [Previous availability review](voltage-margin/README.md) |
| First article before the two lots | Capture local VIN, BST–SW, SW, FB, TP122, EN/PG and winding current on common triggers at hot/cold and low/high line. Include startup, brownout, recovery, unload and clock loss. Record scope bandwidth, probe loading, uncertainty, fitted lot, design commit and serial. [FA24 and FA26](../../ASC-R2D-power-eco/first-article.csv) |

Regenerate the production BOM, placement files, fabrication files, drawings and hashes from the fully checked final PCB.
