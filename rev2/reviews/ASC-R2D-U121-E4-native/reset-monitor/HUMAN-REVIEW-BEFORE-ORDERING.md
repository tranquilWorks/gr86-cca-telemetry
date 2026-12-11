# Before either Rev 2 order

**Hold both 25-board lots.** E4.19 passed all 4,768 issued averaged voltage cases. The failed E4.18 cold-start switching run made a separate full-waveform replay necessary. [Current editable project and checks](cold-regression/fitted-checks/README.md)

| Open item | Proposed fix and evidence needed |
| --- | --- |
| Gate transition and heat | The 22 Ω trial failed at 7.8 V under heavy load. The 10 Ω high-side trial produced high-side pulses below 50 ns. Keep both out of the fitted project. Check the fitted direct-drive overlap with characterized MOSFETs and measure temperature. [Waveforms and failed trial](gate-review/README.md) |
| Downstream 5 V drop | Complete TP122 to R128. Apply the branch currents to the extracted resistance matrix and verify voltage at the remote loads. [Trace extraction](gate-review/README.md) |
| PCB routing | Finish the 22 open connections. The half-bridge now connects to the winding. Verify the input, gate, bootstrap, feedback and Kelvin loops on the fully routed layout. Preserve all 302 connected ground pads. [Latest native board DRC](cold-regression/E4.19-drc.json.gz) · [Ground network](cold-regression/fitted-checks/ground.json) |
| Cold-start regulation and switching | E4.18 fell to 4.684686 V at 8 V. E4.19 removes R137 and uses a 47 nF C137. Finish discharged switching validation on timing rows 14 and 130, verify the limiting cases, then obtain first-article measurements. [Failed waveform and proposed correction](cold-regression/README.md) · [E4.19 averaged tests](cold-regression/fitted-checks/README.md) |
| Low-bootstrap timing | Minimum simulated BST–SW was 6.319 V. TI specifies timing at 7 V. Request bounds at the measured bias or qualify another bias/controller design. The isolated 8.55/9.05 V auxiliary trial violated timing and rail limits. [Trial results](balanced-divider/evidence/auxiliary-gate.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9) |
| Feedback and heat | Have the electrical owner confirm the inherited 12 mV FB-ripple criterion for this voltage-mode controller. Check final extracted parasitics and total device losses, then measure temperature at maximum dissipation. [Cycle data and modeled losses](balanced-divider/README.md) |
| Factory allocation | Obtain lot quantities and loading allowance for the fitted parts, including the 47 nF C137, mixed MOSFET pair, U130 and R142. Confirm stack, via plating and stencil with the factory. [Fitted list](cold-regression/E4.19-fitted-power-parts.csv) · [C137 listing](https://www.lcsc.com/product-detail/C2171829.html) |
| First article before the two lots | Capture local VIN, BST–SW, SW, FB, TP122, EN/PG and winding current on common triggers at hot/cold and low/high line. Include startup, brownout, recovery, unload and clock loss. Record scope bandwidth, probe loading, uncertainty, fitted lot, design commit and serial. [FA24 and FA26](../../ASC-R2D-power-eco/first-article.csv) |

Regenerate the production BOM, placement files, fabrication files, drawings and hashes from the fully checked final PCB.
