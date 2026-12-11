# Rev 2 order status

**Order hold, December 11.** Independent replay reproduced repeated regulator restarts on BASE-2 and a load-release peak above 5.100 V. The previous first-article recommendation is withdrawn. [Current remediation and evidence](reviews/ASC-R2D-U121-E4-native/base-logger/base-3/README.md).

## Historical assessment before independent replay

**BASE-2 is ready for independent review and an instrumented first article.** The display-free H2 logger passed all 13,632 operating cases and all 2,048 brownout cases. The smallest modeled 5 V margin was 1.93 mV. Production still requires physical measurements and supplier acceptance. [Current engineering package](reviews/ASC-R2D-U121-E4-native/base-logger/base-2/README.md) · [Human review and proposed fixes](reviews/ASC-R2D-U121-E4-native/base-logger/base-2/HUMAN-REVIEW.md) · [35 physical checks](reviews/ASC-R2D-U121-E4-native/base-logger/base-2/first-article.csv)

## Earlier E4.30 order review

**Hold the prototype and both 25-board lots.** E4.30 hit 71.18 V on its 60 V auxiliary switch during cold startup and has 26 open connections. Additional clamps either exceeded switch voltage or the 3.6 A current limit. At 25 units, the full-feature E4.30 subtotal is $189.76 and the simpler E3 subtotal is $147.97 before bare PCBs, enclosure or loom. With the project loom, just its ASC housing and six MAIN sockets put E3 at $150.53. The E3 timing problem is reproducible at specific brownout phases. The optional-display calculation is a product decision and has not been applied to CAD. Production order files are on hold pending a passing design. [Voltage tests, fixes and replay](reviews/ASC-R2D-U121-E4-native/product-cost/voltage-trials.md) · [Pilot costs and Hachi/GJP compatibility](reviews/ASC-R2D-U121-E4-native/product-cost/README.md) · [Review before ordering](reviews/ASC-R2D-U121-E4-native/reset-monitor/HUMAN-REVIEW-BEFORE-ORDERING.md)

## Earlier revisions

**Hold both 25-board orders.** The new E4.9 power schematic corrected the intermittent brownout in eight loaded slow-ramp tests. Each shut down once and restarted once. The lowest regulated voltage before shutdown was 4.958 V. The board files still describe the prior regulator. Cold-start and switching qualification, PCB layout, factory stock and serial-linked first-article measurements remain open. [Current checks and proposed fixes](reviews/ASC-R2D-U121-E4-native/supervised-start/HUMAN-REVIEW-BEFORE-ORDERING.md) · [Schematic and test results](reviews/ASC-R2D-U121-E4-native/supervised-start/README.md)




**Hold both lots. PWR-E2 exceeded 1 MHz, and the PWR-E3 resistor trial still exceeds the pulse-width limit during a brownout. A second low-line test measured 11.057 mV of feedback ripple against a 12 mV minimum. Keeping the 9.5 V loaded-MAIN start requires further regulator design and qualification.** [U121 timing and brownout results](reviews/ASC-R2D-U121/README.md)

**Hold both 25-board orders. The prior routed candidate is GR86 R2D PWR-E2.** The review gives the remaining measurements, who can close each one and the proposed correction if it fails. [Checks before ordering](reviews/ASC-R2D-power-eco/HUMAN-REVIEW-BEFORE-ORDERING.md)

The PWR-E2 films, BOM and CPL identify the historical quote configuration. Match the hashes in that packet before accepting a DFM response. [Current supplier packet](reviews/ASC-R2D-power-eco/RFQ/README.md) · [Editable design and test evidence](reviews/ASC-R2D-power-eco/README.md)

The earlier main regulator restarted in 96 of 128 worst-threshold starts at 8 V. PWR-E2 started once in all 2,048 cases. All 768 sensor load-step cases and all eight powered TI switching runs passed. All four sensor switching simulations from zero passed at a maximum 20 ns time step. They entered 4.90–5.10 V by 4.15 ms and held through the end of each 8 ms run. All four passed again at 5 ns, with settled voltage from 4.95638 to 5.07966 V. The assembled-board test also covers the downstream eFuse, loom and actual sensors. [Cold-start plots](reviews/ASC-R2D-power-eco/voltage-evidence.pdf) · [5 ns check](reviews/ASC-R2D-power-eco/vendor-cold.csv) · [8 V startup results](reviews/ASC-R2D-power-eco/uvlo.csv) · [Sensor load steps](reviews/ASC-R2D-power-eco/sensor.csv) · [Powered TI runs](reviews/ASC-R2D-power-eco/vendor-warm.csv)

