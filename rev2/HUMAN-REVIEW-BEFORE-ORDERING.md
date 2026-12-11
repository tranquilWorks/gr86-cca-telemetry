# Rev 2 order status

**Hold both 25-board orders.** E4.19 passed both discharged switching tests at a 12 ns maximum step. TP122 reached 4.913476 V at 8 V input and 4.936813 V at 16 V input. Both tests measured 903 complete cycles, one enable and zero shutdowns. Minimum off-times were 257.39 and 718.72 ns. The matched E4.18 tests failed at both voltages. All 4,768 issued averaged cases and 30 precharged switching cases passed with the E4.19 soft-start population. [Discharged waveforms and fixtures](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/discharged/README.md) · [Powered switching tests](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/fitted-checks/powered/README.md)

The editable PCB has 18 open connections. TP122 now connects to the output shunt, and C127 has a routed supply path. Reopening the project reproduced zero other DRC findings, zero ERC messages, matching schematic parity and all 302 grounded pads on one network. C131 still needs its damping branch. With that branch open, the distributed model reached **4.877406 V**. Repair the branch and replay using its extracted impedance. [Copper, voltage and proposed repair](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/fitted-checks/power-distribution.md) · [Editable project](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/E4.19-editable-trial.zip) · [CAD verification](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/E4.19-native-check.json)

The power-sheet sourcing register groups 94 fitted placements into 58 exact MPNs. Forty-six have catalog codes. Factory quantities and loading allowances are open. Qualify the remaining timing and thermal limits and obtain the instrumented first-article measurements before either lot. [Sourcing register](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/fitted-checks/procurement.csv) · [Human review and proposed fixes](reviews/ASC-R2D-U121-E4-native/reset-monitor/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Earlier revisions

**Hold both 25-board orders.** The new E4.9 power schematic corrected the intermittent brownout in eight loaded slow-ramp tests. Each shut down once and restarted once. The lowest regulated voltage before shutdown was 4.958 V. The board files still describe the prior regulator. Cold-start and switching qualification, PCB layout, factory stock and serial-linked first-article measurements remain open. [Current checks and proposed fixes](reviews/ASC-R2D-U121-E4-native/supervised-start/HUMAN-REVIEW-BEFORE-ORDERING.md) · [Schematic and test results](reviews/ASC-R2D-U121-E4-native/supervised-start/README.md)




**Hold both lots. PWR-E2 exceeded 1 MHz, and the PWR-E3 resistor trial still exceeds the pulse-width limit during a brownout. A second low-line test measured 11.057 mV of feedback ripple against a 12 mV minimum. Keeping the 9.5 V loaded-MAIN start requires further regulator design and qualification.** [U121 timing and brownout results](reviews/ASC-R2D-U121/README.md)

**Hold both 25-board orders. The prior routed candidate is GR86 R2D PWR-E2.** The review gives the remaining measurements, who can close each one and the proposed correction if it fails. [Checks before ordering](reviews/ASC-R2D-power-eco/HUMAN-REVIEW-BEFORE-ORDERING.md)

The PWR-E2 films, BOM and CPL identify the historical quote configuration. Match the hashes in that packet before accepting a DFM response. [Current supplier packet](reviews/ASC-R2D-power-eco/RFQ/README.md) · [Editable design and test evidence](reviews/ASC-R2D-power-eco/README.md)

The earlier main regulator restarted in 96 of 128 worst-threshold starts at 8 V. PWR-E2 started once in all 2,048 cases. All 768 sensor load-step cases and all eight powered TI switching runs passed. All four sensor switching simulations from zero passed at a maximum 20 ns time step. They entered 4.90–5.10 V by 4.15 ms and held through the end of each 8 ms run. All four passed again at 5 ns, with settled voltage from 4.95638 to 5.07966 V. The assembled-board test also covers the downstream eFuse, loom and actual sensors. [Cold-start plots](reviews/ASC-R2D-power-eco/voltage-evidence.pdf) · [5 ns check](reviews/ASC-R2D-power-eco/vendor-cold.csv) · [8 V startup results](reviews/ASC-R2D-power-eco/uvlo.csv) · [Sensor load steps](reviews/ASC-R2D-power-eco/sensor.csv) · [Powered TI runs](reviews/ASC-R2D-power-eco/vendor-warm.csv)
