# Fifteen 10 µF sites · JLC-only cost check · HOLD

**Keep issue 256 unchanged.** The balanced KEMET option adds **$406.4440 per 50 boards** at pooled public setup quantities. Its main line [C1893295](https://jlcpcb.com/partdetail/C1893295) has a public buy flag and zero preorder counter. Distributor lookups support an exact-part enquiry through JLC Global, with a substantial price risk. No quote, allocation, order, design upload, substitution or manufacturing release is implied. The [factory requirements](../../factory/INTAKE.md) and all 16 physical holds remain.

## What changes

* **Issued.** The affected purchasing group contains eleven [22 µF C5372271](https://jlcpcb.com/partdetail/C5372271) and three [0805 10 µF C599861](https://jlcpcb.com/partdetail/C599861) per board. Count C151, C175, C408 and C411 on every option. C1408 and C501 retain their 0805 10 µF parts throughout.
* **Mixed TY.** The [earlier comparison](../ten-source/README.md) uses MCAST32MSB7106KPNA01, 10 µF ±10%, at C155, C156, C179, C180–183, C201, C204, C213–216, C803 and C817. C157 remains 22 µF and C801 stays 10 µF. The 15-site Global search key is [Mouser 963-T32MSB7106KPNA01](https://www.mouser.com/en/ProductDetail/TAIYO-YUDEN/MCAST32MSB7106KPNA01?qs=bDnubaabCY9Sqdu1i7Pewg%3D%3D), nonstocked in the observed listing. The part still needs JLC acceptance.
* **K15.** Fit the proposed C1210C106J3RACAUTO, 10 µF ±5%, at the same locations except C216, adding C157 to the 15. This yields eight local, five remote and two card sites. Retain C801 at 10 µF.
* **Balance.** Use those same 15 KEMET sites. Add C185 at 2.2 µF, add C216 at 4.7 µF and change C801 to 4.7 µF. These three additional changes use 0805 KEMET X7R ±10%. They are separate from the 15-site ±5% screen.

## Two independent 25-board builds

The [19 comparisons](comparison-HOLD.csv) recompute the affected lines and carry forward the other 215 MPNs from the [issued plan](../../factory/intake-20261226-HOLD.csv). Figures in USD include every piece purchased for these 50 boards. No resale, leftover or rebate credit. Setup floors apply the loss per build and minimum per purchase. The reel case changes only the proposed 15-site line. Mixed TY uses the distributor index as an unconfirmed JLC Global input. Other cases use JLC public price tiers directly. None includes PCB, assembly, extra feeders, inspection, fixtures, U401, freight, tax or supplier fees.

| Case | Factory placements per board | Group bought separately, including floors | Group pooled at net | Group pooled with floors | Pooled change per board with floors | All components per board with pooled floors |
|---|---:|---:|---:|---:|---:|---:|
| Issued | 450 | 147.180 | 144.120 | 144.120 | — | 220.7890 |
| Mixed TY, cut | 459 | 393.120 | 343.260 | 343.260 | +3.9828 | 224.7718 |
| Mixed TY, one 1,000 reel | 459 | — | — | 282.510 | +2.7678 | 223.5568 |
| K15, cut | 458 | 555.450 | 529.575 | 529.575 | +7.7091 | 228.4981 |
| Balance, cut | 460 | 582.423 | 545.205 | 550.564 | +8.1289 | 228.9179 |
| Balance, one 1,000 reel | 460 | — | — | 693.164 | +10.9809 | 231.7699 |

**C801 credit matters.** Balance reduces C599861 from 150 × $0.1589 to 100 × $0.1793, saving **$5.905**. The two [C696371](https://jlcpcb.com/partdetail/C696371) positions add 100 × $0.1785. [C599894](https://jlcpcb.com/partdetail/C599894) adds 50 net, four loss pieces per setup and a public minimum of 152. A single 152-piece purchase costs $9.044 and leaves 94 above the two loss-adjusted requirements. Two independent purchases need 304. Total pooled change from K15 is $20.989. All three counters (1,422, 2,928 and 4,945 respectively) exceed these quantities on the [observed public pages](public-HOLD.csv). They provide no reservation.

**Commercial limit.** Even if every part in the net BOM received its most favorable advertised unit price regardless of quantity, [issue 256](../../factory/CATALOGUE.md) would be $147.7394 per board. At those same fictitious terms K15 reaches $155.6989 and balance reaches $155.8547. Balance leaves only $3.2143 per board for the fifteen 10 µF parts at a $150 total, or **$0.21429 each before all other charges**. A 1,000-piece reel for 50 boards reduces that ceiling to $0.160715. Even the $0.204 mixed TY reel would leave the corresponding idealized TY build at $150.8684. These figures are scenarios, not guaranteed price floors.

## Supply risk for C1210C106J3RACAUTO

Public observations checked 26 December 2026 UTC. Distributor rows are indexed snapshots, potentially from different dates. They identify exact input SKUs for [JLC Global](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service) only. They do not establish direct purchasing, supplier acceptance or allocation to the project.

| Source, fifteen sites only | Two × 375 | One × 750 | One × 1,000 |
|---|---:|---:|---:|
| [JLC C1893295](https://jlcpcb.com/partdetail/C1893295), SMT, MSL 1, minimum 6, counter 0 | 479.175 | 462.000 | 604.600 |
| [DigiKey 399-C1210C106J3RACAUTOCT-ND](https://www.digikey.com/en/products/detail/kemet/C1210C106J3RACAUTO/6097304), index 4,436 | 2,385.750 | 2,130.315 | 2,734.950 |
| [Mouser 80-C1210C106J3RAUTO](https://www.mouser.com/en/ProductDetail/KEMET/C1210C106J3RACAUTO?qs=iLpuOiyXdNF4hbArQmDIgQ%3D%3D), index 1,990, 52 weeks beyond displayed balance | 3,082.500 | 2,752.500 | 2,610.000 |

The Mouser reel saves $142.50 relative to a 750-piece cut. The JLC reel adds $142.60. Confirm the original feeder tape, leaders, re-reeling cost, actual attrition, dates and whether each build can draw from the same lot. The [Global terms](https://jlcpcb.com/help/article/global-sourcing-parts-order-terms-conditions) permit mixed production batches within five years, possible refunds on shortages below three pieces and restrictions on mixing sourcing routes in one build. Five extra K15 pieces per setup plus two per purchase would require 382 twice or 762 pooled. At JLC index rates this would cost $488.1196 or $469.392 respectively. This is a sensitivity only. A credible intake still needs exact accepted lots, life remaining through both builds and authenticated landed offers before disposition.

Additional Global keys for balance are [399-6950-6-ND](https://www.digikey.com/en/products/detail/kemet/C0805C225K4RACAUTO/3314942) at C185 and [399-C0805C475K3RACAUTODKR-ND](https://www.digikey.com/en/products/detail/kemet/C0805C475K3RACAUTO/10231970) at C216/C801. Preserve [399-15693-6-ND](https://www.digikey.com/en/products/detail/kemet/C0805C106J8RACAUTO/7427573) for the original 0805 10 µF.

## Solder and lot controls

The [exact K15 sheet](https://search.kemet.com/component-documentation/download/specsheet/C1210C106J3RACAUTO) gives 25 V, X7R, −55 to +125°C, tin, AEC-Q200, body 3.2 ±0.3 × 2.5 ±0.22 mm, height ≤2.80 mm, end wraps 0.50 ±0.25 mm, 135 mg typical. [C1023 pp15–16](https://content.kemet.com/datasheets/KEM_C1023_X7R_AUTO_SMD.pdf#page=15) level B for 1210 below 22 µF uses pads 1.15 × 2.70 mm at ±1.50, inner gap 1.85 and courtyard 4.70 × 3.20. Use this dedicated variant and verify copper, mask, print, via caps, body, enclosure and underside retention on actual panels. Neither the prior Taiyo Yuden pattern nor the ≥22 µF KEMET row suffices as a substitution rule.

[C185](https://search.kemet.com/component-documentation/download/specsheet/C0805C225K4RACAUTO) is 16 V and [C216/C801](https://search.kemet.com/component-documentation/download/specsheet/C0805C475K3RACAUTO) are 25 V. Both use 2.00 ±0.30 × 1.25 ±0.20 mm, height ≤1.45 mm, end wraps 0.50 ±0.25 mm, body gap ≥0.70 mm, 21 mg typical. The [0805 level B pattern](../../cad/libraries/RevB.pretty/E920_KEMET_0805.kicad_mod) uses 1.15 × 1.45 mm at ±0.90 and 0.65 mm inner gap. Check the real terminal spread and two-pass retention on the rear. The [older C0805C106J8RACAUTO sheet](https://docs.rs-online.com/0546/0900766b817074bf.pdf) gives 0.75 mm minimum body gap. [KEMET PCN-082322-AGA Auto](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/5336/PCN-082322-AGA_Auto.pdf) lists the exact part for a dielectric change effective 27 February 2023. Require lot-specific response and history at C501 and C1408 as well as any retained C801.

Require original 180 mm plastic carrier reels or qualified cuts, 1,000 factory pack for K15 and 2,500 for these 0805s. Check MSL 1, 78-week shelf life, storage ≤40°C and ≤70% RH, contamination and solderability. The KEMET lead-free reflow envelope on p16 has 150–200°C soak for 60–120 s, 60–150 s above 217°C, maximum 260°C peak, ≤30 s within 5°C of peak, rise ≤3°C/s, fall ≤6°C/s and 25°C to peak ≤8 min. Respect any tighter assembly constraints. Use reflow only for 1210, ≤3 passes including any rework on these parts. Check the component body during both board passes. Nominal capacitance and the 3% loss per decade-hour history at 48 h do not bound installed operation. Preserve direct bias, temperature, frequency, aging, source, ripple and timing tests per role.

## Rejected shortcuts

* [C1867106](https://jlcpcb.com/partdetail/C1867106), the [1210 flex part](https://search.kemet.com/component-documentation/download/specsheet/C1210X106J3RACAUTO), has zero counter and $0.9232 at 750. Its 3.7 × 2.9 mm maximum body and [different nominal lands](https://content.kemet.com/datasheets/KEM_C1078_X7R_FT-CAP_AUTO_SMD.pdf#page=12) preclude a simple interchange. [C23300362](https://jlcpcb.com/partdetail/C23300362) and [C22258021](https://jlcpcb.com/partdetail/C22258021) differ in ordering suffix.
* [C2171358](https://jlcpcb.com/partdetail/C2171358) is a real [25 V ±5% automotive 1206 flex](https://search.kemet.com/component-documentation/download/specsheet/C1206X106J3RACAUTO). The counter was 1,628 and 750 pieces would be $379.875. The B pattern is 1.42 × 1.96 mm at ±1.49. The apparent $0.1043 at 750 for [C2327464](https://jlcpcb.com/partdetail/C2327464) is a distinct [8,000-piece order code](https://search.kemet.com/component-documentation/download/specsheet/C1206X106J3RACAUTO7210), zero counter, $820 at a full reel. No partial-reel offer was established.
* [C696375](https://jlcpcb.com/partdetail/C696375) is [25 V ±5% automotive standard 1206](https://search.kemet.com/component-documentation/download/specsheet/C1206C106J3RACAUTO), zero counter, $0.3628 at 750. [399-15734-6-ND](https://www.digikey.com/en/products/detail/kemet/C1206C106J3RACAUTO/7427564) has a small-lot distributor lead. B lands are 1.15 × 1.80 mm at ±1.50. Neither 1206 establishes the same mounted capacitance response or physical qualification.
* [C22379977](https://www.lcsc.com/product-detail/C22379977.html) is X7S. [C3895042](https://jlcpcb.com/partdetail/C3895042) has no demonstrated automotive approval for this requirement. A search miss cannot establish absence. No supported cheaper, stocked 1210 ±5% automotive replacement on the intended pattern was identified.

## Reproduction

From E920 run `python3 -B experiments/k-source/compare.py`. Only Python and the existing factory parser are needed. Optional `--trial DIRECTORY` is repeatable for K15 and balance. It compares every factory MPN, code and footprint against issue 256 plus only the specified edits, and checks both nominal KEMET library patterns. Independent CAM and electrical checks remain required. Optional `--pages DIRECTORY` compares 15 archived JLC pages named `short-C<number>.html`. Optional `--sheets DIRECTORY` compares the original files in the [manufacturer document list](sheets-HOLD.csv) by SHA-256. The check operates offline. Source revisions need fresh review.
