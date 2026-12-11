# Rev 2 order status

**Hold both 25-board orders.** The 8 V discharged switching test failed. E4.18 reached 4.684686 V at TP122 and a 134.61 ns minimum off-time. The limits are 4.90 V and 200 ns. At 16 V the model also recorded undervoltage before the solver stopped. [Waveforms and measured cycles](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/README.md)

The 4,768 passing averaged cases omitted a soft-start current path into feedback. Adding that path reproduced the 8 V voltage minimum within 1.3 mV. E4.19 leaves R137 unpopulated and fits a 47 nF C137. It passed six targeted averaged tests. Full switching and startup qualification remain open. [Editable proposed fix and fitted BOM](reviews/ASC-R2D-U121-E4-native/reset-monitor/cold-regression/README.md)

The board has 23 open connections. All 302 ground pads connect and the reopened E4.18 project passed ERC, schematic parity and all other native DRC checks. Two copper paths lowered the modeled hot resistance to the 3.3 V converter input from 200.65 to 99.21 mΩ. TP122 still needs a connection to R128. [Per-pin resistance and native board checks](reviews/ASC-R2D-U121-E4-native/reset-monitor/gate-review/README.md)

The engineer and factory still need to confirm the low-bootstrap timing, MOSFET losses, component allocation, stack and first-article measurements. Regenerate production files from the design that passes. [Outstanding work and proposed fixes](reviews/ASC-R2D-U121-E4-native/reset-monitor/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Earlier revisions

**Hold both 25-board orders.** The new E4.9 power schematic corrected the intermittent brownout in eight loaded slow-ramp tests. Each shut down once and restarted once. The lowest regulated voltage before shutdown was 4.958 V. The board files still describe the prior regulator. Cold-start and switching qualification, PCB layout, factory stock and serial-linked first-article measurements remain open. [Current checks and proposed fixes](reviews/ASC-R2D-U121-E4-native/supervised-start/HUMAN-REVIEW-BEFORE-ORDERING.md) · [Schematic and test results](reviews/ASC-R2D-U121-E4-native/supervised-start/README.md)




**Hold both lots. PWR-E2 exceeded 1 MHz, and the PWR-E3 resistor trial still exceeds the pulse-width limit during a brownout. A second low-line test measured 11.057 mV of feedback ripple against a 12 mV minimum. Keeping the 9.5 V loaded-MAIN start requires further regulator design and qualification.** [U121 timing and brownout results](reviews/ASC-R2D-U121/README.md)

**Hold both 25-board orders. The prior routed candidate is GR86 R2D PWR-E2.** The review gives the remaining measurements, who can close each one and the proposed correction if it fails. [Checks before ordering](reviews/ASC-R2D-power-eco/HUMAN-REVIEW-BEFORE-ORDERING.md)

The PWR-E2 films, BOM and CPL identify the historical quote configuration. Match the hashes in that packet before accepting a DFM response. [Current supplier packet](reviews/ASC-R2D-power-eco/RFQ/README.md) · [Editable design and test evidence](reviews/ASC-R2D-power-eco/README.md)

The earlier main regulator restarted in 96 of 128 worst-threshold starts at 8 V. PWR-E2 started once in all 2,048 cases. All 768 sensor load-step cases and all eight powered TI switching runs passed. All four sensor switching simulations from zero passed at a maximum 20 ns time step. They entered 4.90–5.10 V by 4.15 ms and held through the end of each 8 ms run. All four passed again at 5 ns, with settled voltage from 4.95638 to 5.07966 V. The assembled-board test also covers the downstream eFuse, loom and actual sensors. [Cold-start plots](reviews/ASC-R2D-power-eco/voltage-evidence.pdf) · [5 ns check](reviews/ASC-R2D-power-eco/vendor-cold.csv) · [8 V startup results](reviews/ASC-R2D-power-eco/uvlo.csv) · [Sensor load steps](reviews/ASC-R2D-power-eco/sensor.csv) · [Powered TI runs](reviews/ASC-R2D-power-eco/vendor-warm.csv)
