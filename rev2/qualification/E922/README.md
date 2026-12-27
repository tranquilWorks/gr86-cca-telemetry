# GR86 Rev 2 · E9.22 two-unit pilot

**Routed engineering checkpoint. No fabrication or purchasing.** Open [the native KiCad project](cad/GR86_Rev1.kicad_pro). The earlier issues remain on hold.

The H2 connectors and profile 7 data format carry over. The 7.6 V intermediate bus supplies the 3.3 V buck and a shared linear 5 V regulator. The previous sensor buck-boost, series logic switch and switched bulk store are removed. CAN transmit inputs are strapped recessive. The SD latch now gates the command and data switch and a socket-powered clock gate. GPIO47 reads the latch directly. P7 sinks D605. Use the matching firmware and fresh calibration for the unity buffers and 24.9 kΩ / 100 kΩ dividers.

The six-layer board uses the JLC06161H-7628 stack and two ground planes. KiCad 9.0.9 refill and 10.0.6 recheck gave zero ERC, DRC, parity and open reports. Both exported netlists matched all 1,125 pin assignments and footprints on the reopened PCB. There are 402 electrical sites, six mounting holes and 656 vias. This establishes CAD connectivity. Full electrical margins, CAM, both firmware builds and acceptance evidence are still in work.

[Factory BOM](order/BOM.csv) · [Public material screen](order/material.csv) · 2026-12-27 UTC. The [supplied estimator](../../reviews/B3-E9/1453e99/pick.py) found 139 public matches covering 357 factory sites. For two it models $296.79 in parts including $45.71 excess. Ten through-hole placements require process confirmation. The 25-unit screen indicates $108.70 each in parts with shortages at U101/U1103, U405, R165 and C407. Excludes board fabrication, assembly, U401 PA1616D, delivery and tax. No inventory is reserved.

**QUOTE BLOCKED** pending a local authenticated JLCPCB session and the checked upload package. Nothing uploaded, submitted or approved.
