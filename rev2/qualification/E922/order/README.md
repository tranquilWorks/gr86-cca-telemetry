# E9.22 · Two-board quote handoff

**QUOTE BLOCKED** · No signed-in, authorized interactive JLCPCB browser was available. No design submitted, draft saved, placement approved, parts reserved or money spent. These are private quote inputs for the owner. The pilot is unreleased.

The lowest-cost next step is to open a signed-in JLCPCB browser on the authorized host and resume at the [private preview](https://jlcpcb.com/quote) using the files below. Start with direct library matching. Do not buy inventory to resolve an unknown. If the factory declines a through-hole operation, the line remains open. PA1616D is the only owner installation allowed.

## Exact files

[Native board with C812](../cad/GR86_Rev1.kicad_pcb) · [Local two-face drawing](../Assembly.pdf) · [Schematic](../Schematic.pdf) · [First power and harness](../BENCH.md)

The checked files were reopened from [f7843595](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/f7843595ae6853c0e46adb3272e1dc95347f677e/rev2/qualification/E922/order). Use the BOM with **R153 = PMR03EZPFU10L0**. Earlier BOMs are obsolete. Only the three files below may go to JLCPCB for this private quote. Use ordinary file downloads. A GitHub directory ZIP includes other files. Compare SHA-256 before starting.

| Upload | SHA-256 |
|---|---|
| [E922-CAM.zip](E922-CAM.zip) | `ad28959fc0bba5ed2d003f6ec7c904a4e832341214aff121b23fe1da8d0f9256` |
| [BOM.csv](BOM.csv) | `ff18e67e20ed1056da988456da3e4d3816496d02c6541ecedaed343764119fcc` |
| [CPL.csv](CPL.csv) | `090fb2629c2abeb8497f2459f28138bee99577c7c05443b6bfe0200177dbcf93` |

The ZIP has six copper layers, two masks, two legends, two pastes, one outline and separate plated and unplated drill files. **Keep the PDFs, other CSVs, schematics, board, software and evidence off the supplier site.**

## Quote settings and match

1. Start a private [Standard PCBA](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) preview. Use **5 bare, 2 double-sided assemblies**, one design. Check the recognized 120.8 × 99.0 mm extents, cutouts, ears and notches against the drawing. Do not fill the RF recess or route through the mating edges. Standard FR-4 TG135–140, six layers, 1.6 mm class, JLC06161H-7628, 1 oz outer / 0.5 oz inner, green mask, white print, ENIG, remove mark, electrical test, regular ±0.2 mm outline. Match the actual build with the project stack. Require the agreed USB impedance range. Keep [epoxy fill and copper caps](https://jlcpcb.com/help/article/pcb-via-covering) on 0.30 and 0.40 mm vias including those in SMT lands. Leave component holes and slots open.
2. Upload the BOM and CPL. Compare every [fitted site](population.csv) and [catalogue identity](material.csv) to the **selected** manufacturer, exact suffix, code, quantity and process. Require **152 MPNs, 372 placements per board**, 148 top and 214 bottom SMT plus nine top and one bottom through-hole. For two, require 744 placements. The only owner fit is **U401 PA1616D**. Leave SJ301 open, R306 absent, J201 bare and all 42 probes bare. The six MH holes have no component. Those are the entire exclusions. Reject substitutions, alternate packaging without review, unmatched or unchecked rows, extra omissions and requests to finish a factory part by hand.
3. Check [rotation and position](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2) visually, on **both** faces. Use common KiCad origin, millimetres, +Y up and front coordinate frame for the CPL. Negative coordinates are intentional. The rear drawing flips X to look directly at the fitted face. A red dot is pin 1 or A1, including diodes where that pin can be an anode. Verify machine rotation against the actual package, particularly U121, U122, U151, U201, U403, U501, U1101, U1301, U1401, D101, D151, D802–804, Q101, Q1103 and all LEDs. D101 pads 1 and 2 are anodes. D105 and D1101 are bidirectional. D1401 and D1402 share a cathode net. C407 pin 1 is positive.
4. Verify U201 antenna beyond its cutout, J801 mouth right, J1201 rear opening up and J401 signal pad facing the routed RF line. Align J401 at (65.775, −8.8) with signal pad at (64.25, −8.8). F1 and J706 open left. J701–705 open down. The header CPL uses body centers, while their native pad origins mark pin 1. Require JLC to handle all secondary joints, hardware location, fixture support and any panel rails without fouling the plugs or antenna.
5. Resolve the [parts matches](https://jlcpcb.com/help/article/component-matching-guidelines-for-pcba-orders), stock, factory exceptions and placement discrepancies below before relying on a draft. Check both actual PCB and assembly quantities, exclusions, build times, fee items, currency, shipping and tax. Retain the private draft location and time outside Git. Stop before any acceptance, checkout or paid step. A changed upload invalidates all three-file comparisons.

## Fabrication checks to keep with the quote

KiCad 9.0.9 and 10.0.6 independently exported the saved routing. Each readback subtracts actual drills and follows all six copper layers through the plating. Both gave 283 nets with zero unmatched contacts, floating copper groups, opens or shorts after resolving [16 probe locations](via-probes.csv). Those IPC centers hit via bores on the correct pads. The comparison moved only the virtual probes to adjacent copper on those pads. No geometry or net names were changed. Leave all 644 × 0.30 and 14 × 0.40 mm vias capped. There are 710 plated holes including the 52 contacts, plus 21 nonplated holes.

**Stencil and mask.** Both exports show 471 distinct front and 598 rear openings for 148 and 214 factory parts. Four pairs of common VBUS and ground pads on J1201 have coincident artwork, accounting for four extra logical flashes. No paste on plated contacts or owner sites. Minimum stencil separation is 0.11 mm at U122. Minimum aperture area divided by wall area is 0.790 at U151 for 100 µm foil. Keep this local thickness or verify actual cut dimensions and release. Minimum separate mask web is 0.15 mm. Different-net pad spacing within U202 and U1401 is now 0.35 and 0.25 mm respectively. Silkscreen clears mask by at least 0.150 front and 0.155 mm rear. D1201 now has 0.025 mm of [mask relief](https://jlcpcb.com/blog/basic-design-of-solder-mask) per side. This removed the 0.53% nominal overhang at three rounded apertures. Both exports show all paste within the openings. Check mask and stencil registration on actual process artwork, plus thermal pad coverage, via cap flatness and voids.

**Mechanical checks.** Added 0.060 mm radial copper to 50 connector lands without moving a single contact, drill, slot or component. Nominal radial copper is **0.485 mm**. Both Gerber sets show ≥0.4849 mm around the finished drill profiles on all six layers. Paste is unchanged. The minimum local USB pair gap at the adjusted exit remains 0.202 mm. With 0.05 mm bore growth and 0.070 mm total radial error and loss the remaining ring is 0.390 mm. The independent stress of 0.130 mm bore growth, 0.075 mm on each axis and 0.050 mm copper loss formerly left 0.204 mm. The revised minimum is **0.2638 mm** after subtracting 0.065 + √2 × 0.075 + 0.050 from the measured artwork lower bound, above 0.254 mm. C407 retains at least 0.3288 mm in this stress. Verify [finished holes](https://jlcpcb.com/help/article/difference-and-tolerance-explanation-between-via-and-pad-holes), [actual annulus](https://jlcpcb.com/capabilities/pcb-capabilities) and fit through the stack, with all leads and locks centered together. A loose pin in one nominal hole is insufficient.

| Site | Nominal land and opening in mm | Confirm with factory and actual parts |
|---|---|---|
| F1, J701–706 | 1.99 over 1.02 | [Molex](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43045/430450600_sd.pdf) finished 1.000–1.070, diagonal ≤0.910, total residual ≤0.030 gives 0.015 radial spare. Check 3.00 ±0.05 locks and 10.16 edge datum with actual panel trim and mating hardware. |
| J202, J203 | 2.17 over 1.20 | [Würth](https://www.we-online.com/components/products/datasheet/61300211121.pdf) finished 1.20 ±0.05, measured square ≤0.70, residual ≤0.065. The maximum square and opposed pitch extremes do not guarantee insertion. |
| J1201 | 1.57 × 2.37 or 2.67 over 0.60 × 1.40 or 1.70 | [GCT](https://gct.co/files/drawings/usb4105.pdf) confirm exact -060 suffix, ±0.05 finished slots and 0.65 ±0.05 locating holes. Check 1.00 × 1.80 or 2.10 mask openings over extended lands. Gauge shell and both posts in one fixture before approving fit. |
| C407 | 2.60 over 1.50 | [Eaton](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf) 0.50 ±0.02 leads on 11.8 ±0.5 pitch. Check fill, restraint, vent and 17.3 × 9.0 × 14.5 maximum body. |

## Public parts screen

All 152 exact MPNs and codes matched anonymous part-page captures on **2026-12-27 UTC**. The final screen uses 147 captures from 15:44–15:50, C407, U405, U101/U1103 and J1201 refreshed at 16:48, and the [10 mΩ R153](https://jlcpcb.com/partdetail/C308571) at 16:55. R153 showed 733 units and a five-piece assembly minimum. This adds $0.90 to the model for two boards, with the same land pattern, side and placement. The manufacturer's public brand text and package are alongside our maker for review, including Vishay Intertech, ROHM Semicon, HRS (Hirose), Murata Electronics, Samwha Capacitor and Espressif Systems. The structured availability tag was InStock on 152, with purchasing enabled. Two boards fit both public counters including modeled per-start loss and the priced quantities. The counters differ on 146 lines. We use the lower `canPresaleNumber` for sizing. Neither field establishes usable private inventory, reservation or assembly approval. **All 372 factory placements still need live confirmation.**

| Factory process requiring confirmation | Contacts per board | Exact part and public lead |
|---|---:|---|
| F1, front | 12 | 430451202 · [C476815](https://jlcpcb.com/partdetail/C476815) |
| J701–J704, front | 16 | 430450400 · [C122413](https://jlcpcb.com/partdetail/C122413) |
| J705, front | 6 | 430450602 · [C587577](https://jlcpcb.com/partdetail/C587577) |
| J706, front | 8 | 430450802 · [C505074](https://jlcpcb.com/partdetail/C505074) |
| J202 and J203, front | 4 | 61300211121 · [C2915055](https://jlcpcb.com/partdetail/C2915055) |
| C407, rear | 2 | PHV-5R4V474-R · [C2620686](https://jlcpcb.com/partdetail/C2620686). Confirm factory secondary installation, case height, vent and shipment. |
| J1201, rear SMT plus shell | 4 shell slots | USB4105-GF-A-060 · [C3025063](https://jlcpcb.com/partdetail/C3025063). Confirm secondary fill of recessed tabs. |

The first six lines are flagged `manualWeld`. J1201 is listed as SMT. Its four stakes have no stencil opening. For a seated 0.60 ±0.15 mm stake on the 1.5544 mm nominal stack at ±10%, expect about 0.649–1.260 mm recess. Verify actual connector, approved slot fill, ground continuity, sectioning, retention and plug cycling. A bare SMT-only quote or an owner-installed C407 fails this pilot.

The old shortage list is superseded. U101/U1103 use the H-grade non-`-1` MSOP in tubes. U1201 is now a fixed supervisor, U1202 an open-drain TLV3011B. R165 is 3.30 Ω, R503 is 36 kΩ and R184 is gone. U1102 uses SN65HVD1781DR. L121 uses SRP1265A-220M with purchasing enabled. F1101 is 04511.25MRL listed SMT. U151 is TPS62903RPJR. The old C1404/5 pair is gone. C1404 shares the Taiyo Yuden MCAST32MSB7226KPNA01 used at 14 other sites. Review the exact USB and header suffixes above.

## Planning cash in USD

The [public calculator](https://jlcpcb.com/quote) was exercised by dimensions and options only. It returned $91.88 for five bare boards ($33 engineering, $33.08 stack, $18 finish, $7.80 boards) and $128.18 for 25 ($33, $33.08, $23.50, $38.60), both with a 7–8 day PCB estimate. All assembly amounts below use [published rates](https://jlcpcb.com/help/article/pcb-assembly-price) and engineering assumptions. No board file, part list or placement file went to the calculator.

| Planning item | 2 built | 5 built | 25 built |
|---|---:|---:|---:|
| Bare boards purchased | 5 | 5 | 25 |
| Bare cost | 91.88 | 91.88 | 128.18 |
| Factory material, including excess | 304.84 | 647.72 | 2,796.20 |
| Of that, setup, loss and excess | 49.87 | 32.31 | 24.69 |
| Setup + stencil | 67.54 | 67.54 | 67.54 |
| Load 146 SMT codes | 223.38 | 223.38 | 223.38 |
| SMT joints | 3.37 | 8.42 | 42.08 |
| Secondary joints + labor | 5.29 | 7.84 | 24.90 |
| Fixture allowance | 16.42 | 16.42 | 16.42 |
| X-ray allowance | 14.76 | 36.90 | 74.25 |
| Packing allowance | 0.51 | 0.52 | 0.59 |
| **Factory estimate** | **727.98** | **1,100.62** | **3,373.54** |
| Owner PA1616D | 39.90 | 99.75 | 449.00 |
| **Complete logger parts and build** | **767.88** | **1,200.37** | **3,822.54** |
| **Each, before delivery** | **383.94** | **240.07** | **152.90** |

Totals use unrounded values. The assumed placement basis is 1,052 numbered SMT lands at $0.0016, 52 secondary contacts at $0.0164 plus $3.58 per order, two fixtures, and nine candidate hidden-joint sites per board (U121, U122, U151, U201, U403, U501, U1101, U1301, U1401). Only U1301 explicitly flagged X-ray in the public feed. If that flag alone applies and no fixture is billed, the two-unit estimate including modules becomes $739.98. Charging 79 + 95 side loads instead of 146 adds $42.84 to the central case. Neither scenario is a guaranteed bound. Check the machine's actual joint, handling, X-ray, packaging, fixture, rail and secondary rates.

[Adafruit 5186](https://www.adafruit.com/product/5186) listed 14 loose GPS modules at capture, $19.95 each or $17.96 at ten. Two are covered by the indication. The 25-piece tier needs replenishment. No sales tax, customs, freight from either source, owner labor, calibration time, yield loss, housing, harness, antenna accessory, sender, microSD or optional BOX is priced.

The [supplied picker](../../../reviews/B3-E9/1453e99/pick.py) uses observed loss, assembly floors and applicable previous minima. It assumes direct library pricing for available extended parts and allows cheaper price breaks within the visible quantity. For the sole basic line, Q152/Q153, it budgets 150 AO3400A at $8.025 total. Charging only the eight setup units there would lower the two-board parts total to $297.44. Conversely, forcing every line through preorder at its floor would cost $1,451.40 for parts alone. Check the actual direct price first. Do not bulk-buy for the pilot.

## If ordering more later

| Exact line | Indicated / preorder minimum | Missing at 5 / 25 | Full 25-board line at public rates |
|---|---:|---:|---:|
| C407 · [C2620686](https://jlcpcb.com/partdetail/C2620686) | 3 / 2 | 2 / 22 | $214.98 |
| U405 · [C2870481](https://jlcpcb.com/partdetail/C2870481) | 4 / 6 | 1 / 21 | $37.83 |
| U101, U1103 · [C688370](https://jlcpcb.com/partdetail/C688370) | 12 / 2 | 0 / 38 | $368.11 |

Check two first. Five needs at least two replenishments. For later shortages, obtain complete-line [preorder or Global offers](https://jlcpcb.com/features/global-sourcing-parts). No actual Global offer, delivery date or private buy price for these three exact lines is available. The [generic 9–15 days](https://jlcpcb.com/help/article/pcba-parts-sourcing-instruction) cannot establish a per-part ETA. Wait for receipt before counting parts. Never combine a partial Global and a partial library fill of the same line. No consignment or outside purchase for assembly.

For **two annual starts of 25**, compare eleven complete-line preorders after prototype qualification. Pool 151 of C34172507 for its three placements and 101 each of C688370, C544399 and C388326. Pool 51 each of C20047593, C2620686, C701615, C5219285, C2913204, C476815 and C2870481. These are the three short lines and the eight others saving more than $10/year each. At the visible tiers the eleven cost $3,023.40 up front. Include assembly loss at both starts and round [annual storage loss](https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions) up per reel. Reprice the remaining 141 per start. Modeled annual material falls from $5,592.40 to $5,415.92. With two separate fabrication and assembly charges and 50 owner modules this gives **$149.37 per logger** before the exclusions. In [material.csv](material.csv), `annual_pool_USD` models each line separately including its minimum and a storage reserve. Buying all lines in advance would increase modeled parts cost to $5,709.72.

For a later production variant, [C688371](https://jlcpcb.com/partdetail/C688371) is the same H-grade MSOP function on tape, presently zero indicated. The [prior library](../../../reviews/B3-E9/3e4f6ba/jlc/offers/library.csv) and [Global](../../../reviews/B3-E9/3e4f6ba/jlc/offers/global.csv) records showed $433.25 versus $959.35 per 100, with 8–18 business days for Global. Those are December 17 history on a different suffix and quantity. Recheck the exact quote, receipt and feeder support before any BOM revision. No tape saving is credited above.
