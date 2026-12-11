# Rev 2 order status

**Hold both 25-board orders.** E4.18 passed all 4,768 issued averaged voltage cases. Fine-step repeats at TP122 gave 4.905424–5.093839 V. All 16 negative controls behaved as expected. The reopened editable PCB has 28 open connections, down from 32. All 302 ground pads connect. ERC, schematic parity and all other board checks returned zero findings.

The 22 Ω turn-on trial reduced overlap at 16 V but failed the 4.90 V lower limit at 7.8 V and heavy load. The editable board retains direct gate drive. A 154 mm branch between the 5 V distribution and the sensor converter adds an estimated 95 mΩ at room temperature with nominal copper. Check the voltage at U1401 as well as TP122. Cold-start switching, low-bootstrap timing, final loss and temperature, and factory allocation still require closure.

[Review items and proposed fixes](reviews/ASC-R2D-U121-E4-native/reset-monitor/HUMAN-REVIEW-BEFORE-ORDERING.md) · [Gate waveforms, routing changes and copper resistance](reviews/ASC-R2D-U121-E4-native/reset-monitor/gate-review/README.md) · [Editable project and voltage evidence](reviews/ASC-R2D-U121-E4-native/reset-monitor/balanced-divider/README.md)

## Earlier revisions

**Hold both 25-board orders.** The new E4.9 power schematic corrected the intermittent brownout in eight loaded slow-ramp tests. Each shut down once and restarted once. The lowest regulated voltage before shutdown was 4.958 V. The board files still describe the prior regulator. Cold-start and switching qualification, PCB layout, factory stock and serial-linked first-article measurements remain open. [Current checks and proposed fixes](reviews/ASC-R2D-U121-E4-native/supervised-start/HUMAN-REVIEW-BEFORE-ORDERING.md) · [Schematic and test results](reviews/ASC-R2D-U121-E4-native/supervised-start/README.md)




**Hold both lots. PWR-E2 exceeded 1 MHz, and the PWR-E3 resistor trial still exceeds the pulse-width limit during a brownout. A second low-line test measured 11.057 mV of feedback ripple against a 12 mV minimum. Keeping the 9.5 V loaded-MAIN start requires further regulator design and qualification.** [U121 timing and brownout results](reviews/ASC-R2D-U121/README.md)

**Hold both 25-board orders. The prior routed candidate is GR86 R2D PWR-E2.** The review gives the remaining measurements, who can close each one and the proposed correction if it fails. [Checks before ordering](reviews/ASC-R2D-power-eco/HUMAN-REVIEW-BEFORE-ORDERING.md)

The PWR-E2 films, BOM and CPL identify the historical quote configuration. Match the hashes in that packet before accepting a DFM response. [Current supplier packet](reviews/ASC-R2D-power-eco/RFQ/README.md) · [Editable design and test evidence](reviews/ASC-R2D-power-eco/README.md)

The earlier main regulator restarted in 96 of 128 worst-threshold starts at 8 V. PWR-E2 started once in all 2,048 cases. All 768 sensor load-step cases and all eight powered TI switching runs passed. All four sensor switching simulations from zero passed at a maximum 20 ns time step. They entered 4.90–5.10 V by 4.15 ms and held through the end of each 8 ms run. All four passed again at 5 ns, with settled voltage from 4.95638 to 5.07966 V. The assembled-board test also covers the downstream eFuse, loom and actual sensors. [Cold-start plots](reviews/ASC-R2D-power-eco/voltage-evidence.pdf) · [5 ns check](reviews/ASC-R2D-power-eco/vendor-cold.csv) · [8 V startup results](reviews/ASC-R2D-power-eco/uvlo.csv) · [Sensor load steps](reviews/ASC-R2D-power-eco/sensor.csv) · [Powered TI runs](reviews/ASC-R2D-power-eco/vendor-warm.csv)
