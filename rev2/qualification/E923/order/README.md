# E9.23 · Private pilot quote

**HOLD for the owner's decision.** No authenticated JLCPCB session was available to verify a new draft. No design was submitted. No new supplier match, placement screenshot, allocation, confirmed price or delivery commitment exists for this revision. Leave both production lots on hold.

## Three files only

Extract the [pilot archive](../E923-Pilot.zip) locally. Verify SHA-256 and use just these three files from its order directory for the private quote. The full archive contains private material. Do not upload it, the drawings, other tables or CAD. Do not mix issues even where files are identical.

| Private upload file | SHA-256 |
|---|---|
| [E923-CAM.zip](E923-CAM.zip) | `236461708cae6ae7185e948d4b6a9a01f2dd05174f367689f001ebf04f61245d` |
| [BOM.csv](BOM.csv) | `2800135256d0f0932ee44c27a82bbe9a4f389e21b8077c1d65a5475b2f63f324` |
| [CPL.csv](CPL.csv) | `7b32fd3218db57b52cbf786e148f610c8e522c97416b18b218f2d43f4327be5d` |

The inner ZIP contains six copper films, two masks, two legends, two pastes, the routed outline and separate PTH and NPTH files. [Inspect the CAD](../cad/GR86_Rev1.kicad_pcb) and [assembly drawing](../Assembly.pdf) alongside the preview. D106/D1115 are BZX58550-C3V9X. R153 is PMR03EZPFU10L0, **10 mΩ**. The [H2 fuse](../H2.md) is external.

## Quote and placement checklist

1. For a private [Standard PCBA](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) preview use **5 bare, 2 double-sided assemblies**, one design. Check the recognized 120.8 × 99.0 mm extents, cutouts, ears and notches against the drawing. Do not fill the RF recess or route through the mating edges. Standard FR-4 TG135–140, six layers, 1.6 mm class, JLC06161H-7628, 1 oz outer / 0.5 oz inner, green mask, white print, ENIG 1 µin Au, remove mark, full flying-probe test, regular ±0.2 mm outline. Match the actual build with the project stack. Require the agreed USB impedance range. Keep [epoxy fill and copper caps](https://jlcpcb.com/help/article/pcb-via-covering) on 0.30 and 0.40 mm vias including those in SMT lands. Leave component holes and slots open.
2. Compare every [fitted site](population.csv) and [catalogue identity](material.csv) to the **selected** manufacturer, exact suffix, code, quantity and process. The BOM has 158 rows because some MPNs occur on more than one footprint. Require **153 MPNs, 374 placements per board**, 148 top and 216 bottom SMT plus nine top and one bottom through-hole. For two, require 748 placements. The planned owner fit is **U401 PA1616D**. Leave SJ301 open, R306 absent, J201 bare and all 42 probes bare. The six MH holes have no component. Those are the entire exclusions. Reject substitutions, alternate packaging without review, unmatched or unchecked rows, extra omissions and unapproved hand work. See the single C407 exception below.
3. Check [rotation and position](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2) visually, on **both** faces. Use common KiCad origin, millimetres, +Y up and front coordinate frame for the CPL. Negative coordinates are intentional. The rear drawing flips X to look directly at the fitted face. A red dot is pin 1 or A1, including diodes where that pin can be an anode. Verify machine rotation against the actual package, particularly U121, U122, U151, U201, U403, U501, U1101, U1301, U1401, D101, D151, D802–804, Q101, Q1103 and all LEDs. D101 pads 1 and 2 are anodes. D105 and D1101 are bidirectional. D106 and D1115 are rear SMT, both 90° in the native export. Their bars face the lower pad in the rear drawing, pin 1 to OV. Verify the supplier library against that pad, including any rotation offset. D1401 and D1402 share a cathode net. C407 pin 1 is positive.
4. Verify U201 antenna beyond its cutout, J801 mouth right, J1201 rear opening up and J401 signal pad facing the routed RF line. Align J401 at (65.775, −8.8) with signal pad at (64.25, −8.8). F1 and J706 open left. J701–705 open down. The header CPL uses body centers, while their native pad origins mark pin 1. Require JLC to handle all secondary joints, hardware location, fixture support and any panel rails without fouling the plugs or antenna.
5. Select [manual placement review](https://jlcpcb.com/help/article/how-to-check-and-confirm-parts-placement-before-assembly) with **automatic confirmation off**. Verify all six mounting features against the native outline, the left projection and the antenna recess at X 88.254766. Preserve the nine [header offsets and the pin map](../checks/README.md#connectors). If a 3D model looks reversed, require the land, key and peg overlay in both views. Never rotate the seven side-entry headers as a group to suit a library model.
6. Resolve all [matches](https://jlcpcb.com/help/article/component-matching-guidelines-for-pcba-orders). Check library availability for this order including leader loss, minimum purchase and setup, fixtures, panel and rails, both-side setup, feeder fees, manual joints, X-ray, testing, packing, supercapacitor shipping, freight, duties, destination tax and actual USD total. Save dated private draft evidence outside Git. Stop before reservation, cart submission, supplier messages, confirmation or payment. Only the owner may approve. A changed file requires a fresh comparison of all three.

## Process limits

[Plotted and drilled readback](../checks/README.md) recovered 283 nets. All 645 × 0.30 and 14 × 0.40 mm vias need epoxy fill and copper caps. Count 711 plated holes including 52 component holes and slots, plus 21 unplated holes. Keep component holes open. Confirm the [USB geometry and 81–99 Ω requirement](../checks/USB.md) against the offered construction. Do not silently substitute another stack.

**Stencil.** 471 front and 602 rear distinct openings. Four coincident pairs of J1201 VBUS and ground flashes. No paste on through contacts or U401. Minimum separation 0.11 mm at U122. Minimum area ratio 0.790 at U151 with local 100 µm foil. Confirm cut geometry, mask registration, release, via caps, exposed-pad contact and voids. Mask webs ≥0.15 mm. Confirm [white standard printing](https://jlcpcb.com/capabilities/pcb-capabilities) without clipping marks at 0.150 front and 0.155 mm rear minimum nominal relief to openings.

**Fit.** Apply simultaneous pin, lock, land and edge tolerances. Do not infer insertion from the nominal drill alone.

| Site | Nominal land and opening in mm | Confirm with factory and actual parts |
|---|---|---|
| F1, J701–706 | 1.99 over 1.02 | [Molex](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43045/430450600_sd.pdf) finished 1.000–1.070, diagonal ≤0.910, total residual ≤0.030 gives 0.015 radial spare. Check 3.00 ±0.05 locks and 10.16 edge datum with actual panel trim and mating hardware. |
| J202, J203 | 2.17 over 1.20 | [Würth](https://www.we-online.com/components/products/datasheet/61300211121.pdf) finished 1.20 ±0.05, measured square ≤0.70, residual ≤0.065. The maximum square and opposed pitch extremes do not guarantee insertion. |
| J1201 | 1.57 × 2.37 or 2.67 over 0.60 × 1.40 or 1.70 | [GCT](https://gct.co/files/drawings/usb4105.pdf) confirm exact -060 suffix, ±0.05 finished slots and 0.65 ±0.05 locating holes. Check 1.00 × 1.80 or 2.10 mask openings over extended lands. Gauge shell and both posts in one fixture before approving fit. |
| C407 | 2.60 over 1.50 | [Eaton](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf) 0.50 ±0.02 leads on 11.8 ±0.5 pitch. Check fill, restraint, vent and 17.3 × 9.0 × 14.5 maximum body. |

| Factory process requiring confirmation | Contacts per board | Exact part and public lead |
|---|---:|---|
| F1, front | 12 | 430451202 · [C476815](https://jlcpcb.com/partdetail/C476815) |
| J701–J704, front | 16 | 430450400 · [C122413](https://jlcpcb.com/partdetail/C122413) |
| J705, front | 6 | 430450602 · [C587577](https://jlcpcb.com/partdetail/C587577) |
| J706, front | 8 | 430450802 · [C505074](https://jlcpcb.com/partdetail/C505074) |
| J202 and J203, front | 4 | 61300211121 · [C2915055](https://jlcpcb.com/partdetail/C2915055) |
| C407, rear | 2 | PHV-5R4V474-R · [C2620686](https://jlcpcb.com/partdetail/C2620686). Confirm factory secondary installation, case height, vent and shipment. |
| J1201, rear SMT plus shell | 4 shell slots | USB4105-GF-A-060 · [C3025063](https://jlcpcb.com/partdetail/C3025063). Confirm secondary fill of recessed tabs. |

The six manual-solder lines require a **factory** secondary operation. The USB-C part is listed as SMT. Its four grounded shell stakes have no stencil openings. For 0.60 ±0.15 mm tabs and 1.5544 mm nominal board at ±10%, expect about 0.649–1.260 mm recess. Require fill and retention, then verify continuity, sectioning and plug cycling on samples. A quote that omits these joints cannot be accepted.

## Availability and contingency

On 2026-12-28 UTC the [material screen](material.csv) matched 153 exact MPN strings to their public library codes. Its indication is the lower of the two displayed counters. They disagreed on 147 lines. All covered the modeled quantities. The narrowest were C407 [C2620686](https://jlcpcb.com/partdetail/C2620686) 3 for 2, U405 [C2870481](https://jlcpcb.com/partdetail/C2870481) 4 for 2 and U101/U1103 [C688370](https://jlcpcb.com/partdetail/C688370) 12 for 4. Recheck all in the signed-in selection. A public listing cannot clear an assembly restriction.

- First seek the specified [Eaton](../checks/Backup.md) on the rear, positive to pin 1. Check secondary insertion, polarity, vent, restraint and destination eligibility. If more than three pieces are required, check whole-line preorder including any assembly exclusion. Never substitute a wired or ambiguous CDA pack. For any other shortage inspect exact-code preorder or a current JLCPCB Global option, including lead time and fees. No procurement is authorized.
- Only if the factory declines Eaton and the owner accepts two extra joints per board, compare a draft excluding **C407 only** from factory selection on both assemblies. Verify 373 selected parts each, 746 total, 152 selected MPNs, nine front through parts and no rear through part. Preserve the unchanged source files and record that explicit omission against the draft. The owner must supply and fit the specified Eaton before first power. Reject any other exclusion or unreviewed rotation. U401 is an owner part in either case.

## USD for two

| Basis | Assembly side | Owner parts | Combined | Difference from last complete pair |
|---|---:|---:|---:|---:|
| Previous signed-in E922 total supplied by owner | 616.36 | 55.82 | 672.18 | baseline |
| E923 owner fits C407, previous factory price held constant | 616.36 assumed | 55.82 | **672.18** | **0.00** |
| E923 factory fits C407, incremental illustration | 634.00 estimated | 39.90 | **673.90** | **+1.72** |

The actual E923 price and difference remain **unverified**. BOM and CPL are unchanged. Added material for the board revision is $0. The public [five-board calculator](https://jlcpcb.com/quote) gives $91.88 bare including the $33.08 selected stack. The earlier dollar total is the practical anchor. Do not add that PCB price again. Separate public material modeling gives $305.52 including Eaton, or $287.95 without, for two assemblies before assembly and fabrication. The [setup model](../../../reviews/B3-E9/1453e99/pick.py) uses 748 installed pieces, 1,736 with setup and 1,878 priced including an allowance of 150 C20917. Charging only eight would reduce material by $7.40. This is a sensitivity, not a purchase list.

Two [PA1616Ds](https://www.adafruit.com/product/5186) at $19.95 cost $39.90. The two-lead fallback uses two [vertical Eaton parts](https://www.digikey.com/es/products/detail/eaton-electronics-division/PHV-5R4V474-R/3878064) at $7.96, adding $15.92. Confirm stock and shipment. For the factory estimate replace those with two $8.787 JLCPCB parts plus four joints at the [previous $0.0164 assumption](../../E922/order/README.md#planning-cash-in-usd). A new minimum, special process or shipping fee changes the comparison. Keep any additional delivery, tax, H2, cards, enclosure, sensors, BOX and owner labor separate. These prototypes do not demonstrate a $100–150 recurring price.
