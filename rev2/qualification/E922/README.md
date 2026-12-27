# GR86 Rev 2 · E9.22 two-unit pilot

**In progress. No fabrication or purchasing.** Start from [the native project](cad/GR86_Rev1.kicad_pro). This checkpoint contains the editable schematic and candidate parts. PCB integration, electrical analysis, firmware, CAM and JLCPCB preview are pending. The earlier issues remain on hold.

The H2 interfaces and profile 7 logger carry over. The 7.6 V internal bus gives headroom to a shared 5 V linear regulator and feeds the synchronous logic buck directly. This removes the previous sensor buck-boost, partially biased series switch and switched bulk store. The card now has a current-limited switch, latched isolation and a clock gate on card power. Both CAN transmitter inputs are strapped recessive. The pressure and excitation dividers use matched ratios and unity buffers. Update the nominal gain, check the new card status on P7 and recalibrate before use.

KiCad 9.0.9 and 10.0.6 each exported 404 electrical references and matched all 1,130 intended pin assignments. Both ERC reports were empty. These are connectivity checks. Operating margins and the board remain under review.

[Factory BOM](order/BOM.csv) · [Public material screen](order/material.csv) · 2026-12-27 UTC. The [supplied estimator](../../reviews/B3-E9/1453e99/pick.py) found 139 exact public matches for 355 factory sites. For two it models $296.78 in parts including $45.71 excess. Six through-hole lines require process confirmation. The 25-unit screen indicates $108.69 each in parts with shortages at U101/U1103, U405, R165 and C407. These subtotals exclude bare boards, assembly, owner-installed U401 PA1616D, delivery and tax. No inventory is reserved.

**QUOTE BLOCKED** pending a local authenticated JLCPCB session and the checked files. Nothing uploaded, submitted or approved.
