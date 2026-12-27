# E9.22 · Protected pilot manufacturing package

**HOLD · Local engineering files only.** No upload, order, assembly approval or paid commitment. Replace all previous CAM, BOM and placement inputs together. No supplier quote or private inventory reservation exists for the protection change.

The following settings describe a potential owner review after separate authorization. The public screen cannot validate the actual factory placement preview, stock allocation or secondary operations. PA1616D remains the sole owner installation.

## Exact files

[Native board with OV clamps](../cad/GR86_Rev1.kicad_pcb) · [Local two-face drawing](../Assembly.pdf) · [Schematic](../Schematic.pdf) · [First power and harness](../BENCH.md)

Use the design in this directory with **D106/D1115 = BZX58550-C3V9X** and **R153 = PMR03EZPFU10L0**. The [H2 inline fuse](../H2.md) is external. Check all three SHA-256 values against ordinary downloads from the same commit. A repository ZIP includes other files.

| File | SHA-256 |
|---|---|
| [E922-CAM.zip](E922-CAM.zip) | `7053b777e1e6e45599626af3907e3a46e3a07284ac72553a03e0f58896c4de9d` |
| [BOM.csv](BOM.csv) | `2800135256d0f0932ee44c27a82bbe9a4f389e21b8077c1d65a5475b2f63f324` |
| [CPL.csv](CPL.csv) | `7b32fd3218db57b52cbf786e148f610c8e522c97416b18b218f2d43f4327be5d` |

The ZIP has six copper layers, two masks, two legends, two pastes, one outline and separate plated and unplated drill files. **Keep the PDFs, other CSVs, schematics, board, software and evidence off the supplier site.**

## Quote settings and match

1. For a future private [Standard PCBA](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) preview use **5 bare, 2 double-sided assemblies**, one design. Check the recognized 120.8 × 99.0 mm extents, cutouts, ears and notches against the drawing. Do not fill the RF recess or route through the mating edges. Standard FR-4 TG135–140, six layers, 1.6 mm class, JLC06161H-7628, 1 oz outer / 0.5 oz inner, green mask, white print, ENIG, remove mark, electrical test, regular ±0.2 mm outline. Match the actual build with the project stack. Require the agreed USB impedance range. Keep [epoxy fill and copper caps](https://jlcpcb.com/help/article/pcb-via-covering) on 0.30 and 0.40 mm vias including those in SMT lands. Leave component holes and slots open.
2. Compare every [fitted site](population.csv) and [catalogue identity](material.csv) to the **selected** manufacturer, exact suffix, code, quantity and process. The BOM has 158 rows because some MPNs occur on more than one footprint. Require **153 MPNs, 374 placements per board**, 148 top and 216 bottom SMT plus nine top and one bottom through-hole. For two, require 748 placements. The only owner fit is **U401 PA1616D**. Leave SJ301 open, R306 absent, J201 bare and all 42 probes bare. The six MH holes have no component. Those are the entire exclusions. Reject substitutions, alternate packaging without review, unmatched or unchecked rows, extra omissions and requests to finish a factory part by hand.
3. Check [rotation and position](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2) visually, on **both** faces. Use common KiCad origin, millimetres, +Y up and front coordinate frame for the CPL. Negative coordinates are intentional. The rear drawing flips X to look directly at the fitted face. A red dot is pin 1 or A1, including diodes where that pin can be an anode. Verify machine rotation against the actual package, particularly U121, U122, U151, U201, U403, U501, U1101, U1301, U1401, D101, D151, D802–804, Q101, Q1103 and all LEDs. D101 pads 1 and 2 are anodes. D105 and D1101 are bidirectional. D106 and D1115 are rear SMT, both 90° in the native export. Their bars face the lower pad in the rear drawing, pin 1 to OV. Verify the supplier library against that pad, including any rotation offset. D1401 and D1402 share a cathode net. C407 pin 1 is positive.
4. Verify U201 antenna beyond its cutout, J801 mouth right, J1201 rear opening up and J401 signal pad facing the routed RF line. Align J401 at (65.775, −8.8) with signal pad at (64.25, −8.8). F1 and J706 open left. J701–705 open down. The header CPL uses body centers, while their native pad origins mark pin 1. Require JLC to handle all secondary joints, hardware location, fixture support and any panel rails without fouling the plugs or antenna.
5. Resolve the [parts matches](https://jlcpcb.com/help/article/component-matching-guidelines-for-pcba-orders), stock, factory exceptions and placement discrepancies below before relying on a draft. Check both actual PCB and assembly quantities, exclusions, build times, fee items, currency, shipping and tax. Retain the private draft location and time outside Git. Stop before any acceptance, checkout or paid step. A changed upload invalidates all three-file comparisons.

## Fabrication checks to keep with the quote

KiCad 9.0.9 and 10.0.6 passed ERC, DRC, netlist and field parity on the saved, refilled design. Both position exports agree. The final KiCad 9 Gerber readback subtracts the drills and follows plated connections through all six layers. The original [16 virtual probe offsets](via-probes.csv) resolve IPC centers over bores by testing adjacent copper on the same pads. Result after offsets, 283 nets with zero unmatched contacts, floating groups, opens or shorts. Keep all 644 × 0.30 and 14 × 0.40 mm vias capped. There are 710 plated holes including 52 contacts, plus 21 nonplated holes.

The two new [SC-79 packages](https://assets.nexperia.com/documents/data-sheet/BZX58550_SER.pdf#page=10) use 1.40 mm pitch, 0.50 × 0.60 mm lands, 0.40 × 0.50 mm paste and 0.60 × 0.70 mm mask extents. Both bar marks clear the opening by 0.195 mm. R104, R1122 and C1111 moved. The connector, mounting, via and drill files are unchanged. Only rear copper, mask, paste and legend changed in the normalized ZIP.

**Stencil and mask.** The final stencil has 471 distinct front and 602 rear openings for 148 and 216 factory SMT parts. Four pairs of common VBUS and ground pads on J1201 have coincident artwork, accounting for four extra logical flashes. No paste on plated contacts or owner sites. Minimum stencil separation is 0.11 mm at U122. Minimum aperture area divided by wall area is 0.790 at U151 for 100 µm foil. Keep this local thickness or verify actual cut dimensions and release. Minimum separate mask web is 0.15 mm. Different-net pad spacing within U202 and U1401 is now 0.35 and 0.25 mm respectively. Silkscreen clears mask by at least 0.150 front and 0.155 mm rear. D1201 now has 0.025 mm of [mask relief](https://jlcpcb.com/blog/basic-design-of-solder-mask) per side. This removed the 0.53% nominal overhang at three rounded apertures. All four new paste cuts are contained by their mask openings. The full-film geometry screen found no aperture with more than 0.5% area outside its opening. Check mask and stencil registration on actual process artwork, plus thermal pad coverage, via cap flatness and voids.

**Mechanical checks.** Added 0.060 mm radial copper to 50 connector lands without moving a single contact, drill, slot or component. Nominal radial copper is **0.485 mm**. Both Gerber sets show ≥0.4849 mm around the finished drill profiles on all six layers. Paste is unchanged. The minimum local USB pair gap at the adjusted exit remains 0.202 mm. With 0.05 mm bore growth and 0.070 mm total radial error and loss the remaining ring is 0.390 mm. The independent stress of 0.130 mm bore growth, 0.075 mm on each axis and 0.050 mm copper loss formerly left 0.204 mm. The revised minimum is **0.2638 mm** after subtracting 0.065 + √2 × 0.075 + 0.050 from the measured artwork lower bound, above 0.254 mm. C407 retains at least 0.3288 mm in this stress. Verify [finished holes](https://jlcpcb.com/help/article/difference-and-tolerance-explanation-between-via-and-pad-holes), [actual annulus](https://jlcpcb.com/capabilities/pcb-capabilities) and fit through the stack, with all leads and locks centered together. A loose pin in one nominal hole is insufficient.

| Site | Nominal land and opening in mm | Confirm with factory and actual parts |
|---|---|---|
| F1, J701–706 | 1.99 over 1.02 | [Molex](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43045/430450600_sd.pdf) finished 1.000–1.070, diagonal ≤0.910, total residual ≤0.030 gives 0.015 radial spare. Check 3.00 ±0.05 locks and 10.16 edge datum with actual panel trim and mating hardware. |
| J202, J203 | 2.17 over 1.20 | [Würth](https://www.we-online.com/components/products/datasheet/61300211121.pdf) finished 1.20 ±0.05, measured square ≤0.70, residual ≤0.065. The maximum square and opposed pitch extremes do not guarantee insertion. |
| J1201 | 1.57 × 2.37 or 2.67 over 0.60 × 1.40 or 1.70 | [GCT](https://gct.co/files/drawings/usb4105.pdf) confirm exact -060 suffix, ±0.05 finished slots and 0.65 ±0.05 locating holes. Check 1.00 × 1.80 or 2.10 mask openings over extended lands. Gauge shell and both posts in one fixture before approving fit. |
| C407 | 2.60 over 1.50 | [Eaton](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf) 0.50 ±0.02 leads on 11.8 ±0.5 pitch. Check fill, restraint, vent and 17.3 × 9.0 × 14.5 maximum body. |

## Public parts screen

The [material table](material.csv) retains the 152 matched public page captures of 2026-12-27 UTC through 16:55, including 733 indicated for R153. At 19:03 the new [JLC C3765552](https://jlcpcb.com/partdetail/C3765552) page indicated 185, both counters equal, Nexperia BZX58550-C3V9X, SC-79, extended SMT, MSL 3, purchase enabled. Assembly minimum five, loss zero, $0.1945 at 1–49 and $0.1896 at 50–149. All 153 public rows read InStock and enabled at capture. The counters differed on 146 lines. The lower available count covers two builds including modeled setup. All 374 factory placements need live confirmation.

The clamps add **$2.52 per two-board job** from five parts ($0.9725), one feeder ($1.53) and eight joints ($0.0128). At 25 boards the same change adds $11.17 per job or **$0.45 each**. The copper change adds no fabrication operation. Harness cost is separate.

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
| Factory material, including excess | 305.82 | 649.67 | 2,805.68 |
| Of that, setup, loss and excess | 50.06 | 32.31 | 24.69 |
| Setup + stencil | 67.54 | 67.54 | 67.54 |
| Load 147 SMT codes | 224.91 | 224.91 | 224.91 |
| SMT joints | 3.38 | 8.45 | 42.24 |
| Secondary joints + labor | 5.29 | 7.84 | 24.90 |
| Fixture allowance | 16.42 | 16.42 | 16.42 |
| X-ray allowance | 14.76 | 36.90 | 74.25 |
| Packing allowance | 0.51 | 0.52 | 0.59 |
| **Factory estimate** | **730.50** | **1,104.13** | **3,384.71** |
| Owner PA1616D | 39.90 | 99.75 | 449.00 |
| **Complete logger parts and build** | **770.40** | **1,203.88** | **3,833.71** |
| **Each, before delivery** | **385.20** | **240.78** | **153.35** |

Totals use unrounded values. The assumed placement basis is 1,056 numbered SMT lands at $0.0016, 52 secondary contacts at $0.0164 plus $3.58 per order, two fixtures, and nine candidate hidden-joint sites per board (U121, U122, U151, U201, U403, U501, U1101, U1301, U1401). Only U1301 explicitly flagged X-ray in the public feed. If that flag alone applies and no fixture is billed, the two-unit estimate including modules becomes $742.50. Charging 79 + 96 side loads instead of 147 adds $42.84 to the central case. Neither scenario is a guaranteed bound. Check the machine's actual joint, handling, X-ray, packaging, fixture, rail and secondary rates.

[Adafruit 5186](https://www.adafruit.com/product/5186) listed 14 loose GPS modules at capture, $19.95 each or $17.96 at ten. Two are covered by the indication. The 25-piece tier needs replenishment. No sales tax, customs, freight from either source, owner labor, calibration time, yield loss, housing, harness, antenna accessory, sender, microSD or optional BOX is priced.

The [supplied picker](../../../reviews/B3-E9/1453e99/pick.py) uses observed loss, assembly floors and applicable previous minima. It assumes direct library pricing for available extended parts and allows cheaper price breaks within the visible quantity. For the sole basic line, Q152/Q153, it budgets 150 AO3400A at $8.025 total. Charging only the eight setup units there would lower the two-board parts total to $298.42. Conversely, forcing every line through preorder at its floor would cost $1,460.54 for parts alone. Check the actual direct price first. Do not bulk-buy for the pilot.

## If ordering more later

| Exact line | Indicated / preorder minimum | Missing at 5 / 25 | Full 25-board line at public rates |
|---|---:|---:|---:|
| C407 · [C2620686](https://jlcpcb.com/partdetail/C2620686) | 3 / 2 | 2 / 22 | $214.98 |
| U405 · [C2870481](https://jlcpcb.com/partdetail/C2870481) | 4 / 6 | 1 / 21 | $37.83 |
| U101, U1103 · [C688370](https://jlcpcb.com/partdetail/C688370) | 12 / 2 | 0 / 38 | $368.11 |

Check two first. Five needs at least two replenishments. For later shortages, obtain complete-line [preorder or Global offers](https://jlcpcb.com/features/global-sourcing-parts). No actual Global offer, delivery date or private buy price for these three exact lines is available. The [generic 9–15 days](https://jlcpcb.com/help/article/pcba-parts-sourcing-instruction) cannot establish a per-part ETA. Wait for receipt before counting parts. Never combine a partial Global and a partial library fill of the same line. No consignment or outside purchase for assembly.

For **two annual starts of 25**, compare eleven complete-line preorders after prototype qualification. Pool 151 of C34172507 for its three placements and 101 each of C688370, C544399 and C388326. Pool 51 each of C20047593, C2620686, C701615, C5219285, C2913204, C476815 and C2870481. These are the three short lines and the eight others saving more than $10/year each. At the visible tiers the eleven cost $3,023.40 up front. Include assembly loss at both starts and round [annual storage loss](https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions) up per reel. Reprice the remaining 142 per start. Modeled annual material falls from $5,611.36 to $5,434.88. With two separate fabrication and assembly charges and 50 owner modules this gives **$149.82 per logger** before the exclusions. In [material.csv](material.csv), `annual_pool_USD` models each line separately including its minimum and a storage reserve. Buying all lines in advance would increase modeled parts cost to $5,728.87.

For a later production variant, [C688371](https://jlcpcb.com/partdetail/C688371) is the same H-grade MSOP function on tape, presently zero indicated. The [prior library](../../../reviews/B3-E9/3e4f6ba/jlc/offers/library.csv) and [Global](../../../reviews/B3-E9/3e4f6ba/jlc/offers/global.csv) records showed $433.25 versus $959.35 per 100, with 8–18 business days for Global. Those are December 17 history on a different suffix and quantity. Recheck the exact quote, receipt and feeder support before any BOM revision. No tape saving is credited above.
