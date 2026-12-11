# Rev 2 order status

**Hold both 25-board orders.** E4.19 removes the external soft-start pull-up and fits a 47 nF C137. All 4,768 issued averaged voltage cases passed with the corrected feedback model. All 16 adverse controls failed as expected. The limiting fine repeats gave 4.905420–5.093817 V. E4.18 previously fell to 4.684686 V in the discharged switching test at 8 V. E4.19 still needs the full switching result at both input limits. [Failed waveform and correction](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/README.md) · [E4.19 case results and replay](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/fitted-checks/README.md)

The E4.19 board has 22 open connections. The half-bridge now connects to L121, with 0.80 mm copper from the switching via to the winding. Reopening the editable project reproduced zero other DRC findings, zero ERC messages and matching schematic parity. All 302 grounded pads remain connected. [Editable project](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/E4.19-editable-trial.zip) · [Copper extraction](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/fitted-checks/switch-copper.csv) · [Native checks](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/E4.19-native-check.json)

Complete the remaining copper, qualify the switching and thermal limits, confirm factory allocation and construction, and capture the first article. Production files for the two lots are on hold. [Human review and proposed fixes](reviews/ASC-R2D-U121-E4-native/reset-monitor/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Earlier revisions

**Hold both 25-board orders.** The new E4.9 power schematic corrected the intermittent brownout in eight loaded slow-ramp tests. Each shut down once and restarted once. The lowest regulated voltage before shutdown was 4.958 V. The board files still describe the prior regulator. Cold-start and switching qualification, PCB layout, factory stock and serial-linked first-article measurements remain open. [Current checks and proposed fixes](reviews/ASC-R2D-U121-E4-native/supervised-start/HUMAN-REVIEW-BEFORE-ORDERING.md) · [Schematic and test results](reviews/ASC-R2D-U121-E4-native/supervised-start/README.md)




**Hold both lots. PWR-E2 exceeded 1 MHz, and the PWR-E3 resistor trial still exceeds the pulse-width limit during a brownout. A second low-line test measured 11.057 mV of feedback ripple against a 12 mV minimum. Keeping the 9.5 V loaded-MAIN start requires further regulator design and qualification.** [U121 timing and brownout results](reviews/ASC-R2D-U121/README.md)

**Hold both 25-board orders. The prior routed candidate is GR86 R2D PWR-E2.** The review gives the remaining measurements, who can close each one and the proposed correction if it fails. [Checks before ordering](reviews/ASC-R2D-power-eco/HUMAN-REVIEW-BEFORE-ORDERING.md)

The PWR-E2 films, BOM and CPL identify the historical quote configuration. Match the hashes in that packet before accepting a DFM response. [Current supplier packet](reviews/ASC-R2D-power-eco/RFQ/README.md) · [Editable design and test evidence](reviews/ASC-R2D-power-eco/README.md)

The earlier main regulator restarted in 96 of 128 worst-threshold starts at 8 V. PWR-E2 started once in all 2,048 cases. All 768 sensor load-step cases and all eight powered TI switching runs passed. All four sensor switching simulations from zero passed at a maximum 20 ns time step. They entered 4.90–5.10 V by 4.15 ms and held through the end of each 8 ms run. All four passed again at 5 ns, with settled voltage from 4.95638 to 5.07966 V. The assembled-board test also covers the downstream eFuse, loom and actual sensors. [Cold-start plots](reviews/ASC-R2D-power-eco/voltage-evidence.pdf) · [5 ns check](reviews/ASC-R2D-power-eco/vendor-cold.csv) · [8 V startup results](reviews/ASC-R2D-power-eco/uvlo.csv) · [Sensor load steps](reviews/ASC-R2D-power-eco/sensor.csv) · [Powered TI runs](reviews/ASC-R2D-power-eco/vendor-warm.csv)
