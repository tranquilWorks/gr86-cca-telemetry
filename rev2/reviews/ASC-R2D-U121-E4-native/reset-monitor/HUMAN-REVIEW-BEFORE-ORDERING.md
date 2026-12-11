# Before either Rev 2 order

**Hold both 25-board lots.** E4.18 passed all issued averaged voltage cases. The timing and PCB gates below remain open. [Current editable project and results](balanced-divider/README.md)

| Open item | Proposed fix and evidence needed |
| --- | --- |
| Gate transition and heat | Keep the 22 Ω trial out. It failed at 7.8 V under heavy load. Check the fitted direct-drive overlap with characterized MOSFETs and measure temperature. [Waveforms and failed trial](gate-review/README.md) |
| Downstream 5 V drop | A 154.1 mm branch supplies U1401. Shorten it or verify the voltage at U1401 pins 12 and 13 at the actual sensor load and hot copper resistance. [Trace extraction](gate-review/README.md) |
| PCB routing | Finish the 28 open connections, including controller feedback, sense and power nets. Preserve all 302 connected ground pads. Refill, run native ERC, DRC and schematic parity, then check the input loop, bootstrap loop, Kelvin returns and compensation routing. [Open nets](balanced-divider/evidence/open-connections.json) |
| Actual switching from a cold start | Obtain complete 7–8 ms captures for the issued discharged cases, including source, bank and initial energy conditions. Two native switching simulations stopped early. Repeat with a characterized model or instrumented first article, then verify frequency, on/off times, ripple and rail limits. [Cold diagnostics and powered tests](balanced-divider/README.md) |
| Low-bootstrap timing | Minimum simulated BST–SW was 6.319 V. TI specifies timing at 7 V. Request bounds at the measured bias or qualify another bias/controller design. The isolated 8.55/9.05 V auxiliary trial violated timing and rail limits. [Trial results](balanced-divider/evidence/auxiliary-gate.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Feedback and heat | Have the electrical owner confirm the inherited 12 mV FB-ripple criterion for this voltage-mode controller. Check final extracted parasitics and total device losses, then measure temperature at maximum dissipation. [Cycle data and modeled losses](balanced-divider/README.md) |
| Factory allocation | Obtain lot coverage for BUK9M43-100EX, BUK9M120-100EX, TPS389001QDSERQ1 (C2066939), WSK25125L000FEA (C1517444) and TNPW060366K5BEEA. Require 50 of each fitted part plus the factory loading allowance. Confirm the stack and stencil with JLC. [Fitted list](balanced-divider/evidence/power-parts.csv) · [Previous availability review](voltage-margin/README.md) |
| First article before the two lots | Capture local VIN, BST–SW, SW, FB, TP122, EN/PG and winding current on common triggers at hot/cold and low/high line. Include startup, brownout, recovery, unload and clock loss. Record scope bandwidth, probe loading, uncertainty, fitted lot, design commit and serial. [FA24 and FA26](../../ASC-R2D-power-eco/first-article.csv) |

Regenerate the production BOM, placement files, fabrication files, drawings and hashes from the fully checked final PCB.
