# B3-E6 | Manufacturing review

**No order authorization.** Match the rear GR86 R2D B3-E6 legend and [hash record](service/control-identity.json). The native project is [here](cad/GR86_Rev1.kicad_pro). The earlier design and rejected trials are separate from the ordering data.

## Fabrication and inspection

[Factory inspection set](cam/factory/) · [IPC-D-356](cam/electrical-test.d356) · [Drill comparison](evidence/drills.json) · [Gerber connectivity](evidence/ipc.json) · [DRC and parity](evidence/drc.json) · [ERC](evidence/erc.json)

The four-layer film comparison matched 278 nets and 839 plated barrels, with no opens, shorts, unmatched contacts or unprobed groups. There are 835 PTH hits, four plated slots and 21 NPTH hits. KiCad's project-specific ignored checks are in the reports. The DRC result covers the enabled rules only.

The [via check](evidence/webs.csv) covers 789 drills on both faces. The tightest gap is 0.100 mm at rear GND (46.0, 0.8) using native drawing coordinates, positive Y down. Do not use that gap as a guaranteed process window. Obtain the board shop's radial hole growth, position error, mask expansion and registration bounds. Subtract their worst-case sum from the local mask gap. Repeat with the stencil registration and aperture tolerances for paste. Require a positive residual meeting both suppliers' minimum web. If the stack exceeds the budget, relocate the affected drill or specify an agreed filled and capped process and recheck.

Confirm minimum barrel plating, pulsed current, heat, ringing and EMI on the remaining SW via at (50.95, 24.88). Inspect the new ground via for R136, the relocated SHDN and R104 returns, the revised D101 feed and the single diode return path. Verify no solder loss and no underside interference around TP104, C131, C136 and C507. The C136 leg has a longer connection than C131. Log their currents separately. Probe noise on the adjacent display and power-good routes. Obtain the stack and coupon return described in FA35.

## Placement

[Front print](cam/drawings/assembly-top.pdf) · [Rear print](cam/drawings/assembly-bottom.pdf) · [Datum check](evidence/geometry.csv) · [Paste mapping](evidence/paste-links.csv)

* The [BOM](evidence/BOM.csv) and [master positions](evidence/CPL.csv) cover 321 factory locations, 129 front and 192 rear. The assembly prints add 47 DNP marks and owner-fit U401. Confirm the print scale using the 20 mm bar. Page one is the enlarged view. Page two is 1:1.
* Load [313 machine placements](forms/SMT-with-J1201.csv) including J1201 and use the [eight manual positions](forms/manual.csv) for F1, J202, J203, J701–J704 and J706. Keep the master CPL for reconciliation. The factory paste pair excludes U401 and DNP parts. The independent geometry check matched 379 top and 556 bottom paste regions to fitted pads. This does not measure stencil release or wetting.
* Return [machine and orientation data](forms/orientation.csv) with both-side previews. Use the original top-view coordinate frame, Y up. Supply machine library names, zero angles, nozzle coordinates and rotations. Transform the named landmark back to CAD coordinates. The 0.001 mm file comparison checks coordinate conversion only. Agree physical placement tolerance separately. Verify can stripe and positive pad, pin 1, antenna direction, connector key, tabs and exposed pads by inspection.

## Materials and cost

[Request all 138 exact parts](forms/material.csv) with [20 priority lines](forms/exceptions.csv). The 178 BOM groups consolidate by supplier MPN. Two inherited manufacturer labels vary for the same MPN and LCSC code, RESI / Resistor.Today and Vishay / Vishay Intertech. Require exact identity. Do not substitute on resistance or nominal capacitance alone.

C131, C136 and C507 now share [10SVPE220M](https://www.lcsc.com/product-detail/C165949.html). Confirm the [Panasonic drawing and ratings](https://na.industrial.panasonic.com/products/capacitors/polymer-capacitors/lineup/os-con-aluminum-polymer/series/91121/model/91257), 10 V working voltage, 6.3 × 5.9 mm case, stripe and positive pad, peak assembly temperature and impedance at operating temperature. Confirm rear clearance against the enclosure and the support used on the second reflow.

Use the [part-by-part changes](evidence/assembly-changes.csv) and [supplier leads](forms/material.csv). Check U122 is the 4.096 V A grade with pin 4 to 5V_SOURCE, pin 5 to the shunt anode and pin 2 left open. R137 is the added reverse-side 120 Ω part. Inspect the R123 pad 2 return to the output and clearance to the relocated ground barrel. Confirm the 0.01% tolerance and temperature grades of R122 and R123, the 1% C0G grades of C125 and C126 and the [TDK C127/C128 bias curves](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA6M1X7S1A336M200AC). R1214 shares [C861153](https://www.lcsc.com/product-detail/chip-resistor-surface-mount_yageo-rt0603brd07169kl_C861153.html) with R103. Keep the optional raw-signal pull-up open. Catalog records do not establish allocation or approval.

For one article, require net quantity plus actual feeder loss, traceability, MOQ, unit cost, lead time and expiry. The validator screens first-article allocation only. Repeat allocation and cost review separately for each production lot. Include new placement, setup, freight, test and rework charges. No quote or reservation has been obtained.

## Evidence handling

Use a copy of the forms to retain results and raw evidence. The [station](H2-station-review.zip) accepts only the E6 enrollment mark. Its [host checks](evidence/host.log) cover the existing firmware, service exercise and wrong-board rejection. The [negative captures](evidence/mutations.csv) are synthetic. The board must pass the [physical protocol](First-article.md). Bind every file to the correct board, serial, loom and firmware. The validator checks completeness and hashes. It cannot authenticate a supplier, inspect a joint or authorize production.

## E6 supplier review

Return a signed fabrication drawing and panel map with the exact pressed stack, finished copper, minimum barrel plating, finish, controlled dielectrics, roughness, etch allowance, impedance targets and coupon plan. Nominal copper is 70/35/35/70 µm. Agree class and specific editions for IPC-6012 and IPC-A-600 fabrication acceptance and J-STD-001 and IPC-A-610 assembly acceptance. Document exceptions and any automotive addenda. No class is assumed.

Review [rings](review/rings.csv), [foil ratios](review/foil.csv), [courtyards](review/tight-courtyards.csv) and [origins](review/placements.csv) before tooling. Area ratio uses aperture area divided by perimeter times foil thickness. A 100 µm foil would reduce theoretical volume by one sixth versus 120 µm. Trial it at D1201 and check larger lands before selecting a global or step foil. Return print inspection results, thermal-pad X-rays with agreed voiding criteria, polarity photos, both machine previews, nozzle clearance, underside retention, second-reflow profile, tooling holes and real panel fiducials. Do not use the silk dots for registration. Check harness and owner module fit with a toleranced enclosure and retention hardware.

Review the [changed parts](evidence/assembly-changes.csv) on fresh machine previews. U1201, C1201–C1203 and R1205–R1207 were moved to the front in E5. Five retained directed courtyard entries have at least 0.14 mm separation. Inspect tool approach at D601 and C1201. Recheck U1201 pin 1, D1201 print release and access to the USB shell. The smallest gap elsewhere remains 0.03 mm.

[Registration sensitivity](review/process.csv) subtracts a combined radial loss once from each nominal feature. At 100 µm, one mask and one paste comparison reach zero residual. The smallest via ring has 50 µm left. The 42 small header holes start at 0.265 mm, four larger ones at 0.300 mm and four slots at 0.260 mm. [Foil sensitivity](review/print.csv) scales the area ratio at constant perimeter and area. The 0.66 and 0.70 counters are screening levels. Actual process limits, stencil wall geometry, paste type, fill and registration require supplier agreement.

The [purchasing list](review/purchasing.csv) and native descriptions now use the same voltage ratings for the [100 nF](https://www.digikey.com/en/products/detail/murata-electronics/GCM188R71H104KA57D/1641698), [220 nF](https://www.digikey.com/en/products/detail/murata-electronics/GCM188R71H224KA64D/2123159) and [22 µF](https://www.digikey.com/en/products/detail/taiyo-yuden/MCAST32MSB7226KPNA01/22208845) ordering codes. The first two are rated 50 V and the third 25 V. The 18 label edits leave capacitance, dielectric and purchasing code unchanged. Check effective capacitance at voltage, temperature and age before approving alternate sources.

Import codes and MPNs as text to preserve leading zeros. Keep exact parts. Obtain feeder loss in whole units per lot and MOQ at each requested volume. For an estimate run python3 tools/cost.py returned-material.csv 25 OTHER_USD GOOD_UNITS. Use total nonmaterial lot costs including bare boards, assembly, setup, test, shipping, duties, enclosure, harness and rework. Enter actual expected saleable units. The calculator charges all minimum-order excess to this lot. Check price breaks, reel increments, quote expiry, warranty and channel costs separately. It rejects incomplete lines. No live quotes are implied.

## Selling price

[Cost ceilings](review/budget.csv) divide the permitted total cost by units started. At $150 retail and an illustrative 30% gross margin, 24 good units from 25 starts allow $2,520 in total, or $100.80 per start. At $100 retail the same assumptions allow $67.20 per start. Replace retail with actual net receipts for channel sales. These are planning scenarios. There are no binding quotes for this board.
