# Two builds, six months apart • engineering HOLD

[Both lots](lots-HOLD.csv) · [Changed lines](parts-delta-HOLD.csv) · [Component and land changes](../checks/component-delta.csv) · [Manual joint map](../checks/manual-joints-HOLD.csv) · [Supplier questions, unsent](../../E915/manufacturing/RFQ.md)

Use only JLCPCB inventory, approved preorder or accepted JLCPCB Global intake. All factory components require sourcing **and** fitting on both dates. No consignment, outside factory purchases, loose-kit substitution or recurring repair. Keep the old [archive](../../E914/preferred-25-HOLD.zip) quarantined. The schedule below is net demand, with no yield, loss, attrition or minimum-order allowance.

| Operation | One start | 25 starts | 50 starts |
|---|---:|---:|---:|
| Factory SMT, 149 top and 217 bottom | 366 | 9,150 | 18,300 |
| Factory manual placements including rear C407 | 10 | 250 | 500 |
| Factory components | 376 | 9,400 | 18,800 |
| Factory manual joints including J1201 shell | 52 | 1,300 | 2,600 |
| Owner PA1616D | 1 | 25 | 50 |
| Owner joints | 20 | 500 | 1,000 |

The 52 joints comprise 42 Micro-Fit pins, four J202/J203 pins, two C407 leads and four J1201 stakes. J1201 has 16 additional SMT contacts. Keep the factory pair blank. After inspection, the owner installs only U401 on 20 dry lands. Then use the approved fixture for logger and display programming, readback, calibration and acceptance. There is no owner fallback for C407.

## Requote the actual circuit

The new population still has 162 distinct factory MPNs. Fourteen entered, 14 left and 12 continuing lines changed usage. Retire all U122 dependencies, LM5164, the earlier L121, the old R158 and FMR cell. The [ledger](ledger.py) groups by exact MPN across positions, checks supplier suffix, manufacturer, assembly and code consistency against the native XML, and preserves leading zeros. R158/R165/R173 share the Bourns part. R171/R412 share the Vishay 330 Ω order identity but use different existing 0603 lands. Confirm wetting on both. R412 leaves the 100 Ω line in use at five other sites.

* Check **R155 RNCF0603TKY4K70** via Global, DigiKey 738-RNCF0603TKY4K70CT-ND. This is U151 FB at pin 9. C6195386 is a W grade with a different identity. Preserve the [drift comparison](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/manufacturing/README.md#u151-feedback) if Y is refused.
* Also lacking confirmed library codes are [L121](https://www.we-online.com/components/products/datasheet/7443551181.pdf), [R123](https://www.digikey.com/en/products/detail/vishay-dale/TNPU060310K0AZEN00/3046903) and [D122](https://www.nexperia.com/product/BZT52H-C24-Q). Require exact Global intake and actual placeability. No transfer of availability or pricing from the old footprints.
* Treat [C407 C2620686](https://item.szlcsc.com/2712583.html), [U405 C92247](https://www.lcsc.com/product-detail/C92247.html), [U121 C2868071](https://jlcpcb.com/partdetail/TexasInstruments-LM76002QRNPRQ1/C2868071), [R138 C2512384](https://jlcpcb.com/partdetail/SEI_Stackpole_Elec-RNCF0603BKE15R0/C2512384), [R413 C137380](https://www.lcsc.com/product-detail/C137380.html) and all new catalog entries as leads. Confirm every exact line, grade, temperature, moisture, PCN, storage and date code before commitment. Require written Eaton duty, lead, vent, cleaning, vibration and transport disposition.
* Obtain D101 top-SMT process override and hot 0.8 A forward drop evidence, including the ≤0.700 V screen and ≤0.020 V further uncertainty. Obtain J1201 USB4105-GF-A solder and mating approval. Refresh R1205 with the historical 16-piece loss each setup, floor 41 each or 82 pooled before packing. Preserve the C127/C128 C3833292 preorder lead, historical minimum 17 versus 50 per lot. Validate the two 33 µF parts at bias and both reflows. No zero-inventory substitution.

The only stock and setup figures carried forward are matched historical observations from the [December ledger](../../E914/sourcing/preferred-lots-HOLD.csv). No live quotes or receipts. Blank means unknown. On the new quantities, 34 lines lack historical stock, 12 additional lines fall short of one historical floor and 13 fall short of the pooled floor. The lower-bound calculation takes the larger of net plus observed loss and observed setup floor for each run. Apply MOQ per purchase or once to the sum of two setups. Missing values add nothing to this **lower bound** and still block buying. The resulting counts are 9,561 on each date or 18,951 pooled before pack multiples. A pooled option needs signed reservation, shelf life and storage through month six.

Obtain actual setup and scrap, pack rounding, both dated allocations, landed quotes and expiry per MPN. Do not double-count a pool. Price six-layer fabrication, test coupons, tooling, SMT, selective solder, SPI, AOI, X-ray, test, fixture, freight, duty, taxes and rejects separately. Add owner's GPS, installation, flash, calibration, enclosure, media and harness before assessing the $100–150 market target. The evidence cannot establish a unit price.

## Conditions before routing or manufacturing

Continue the [existing supplier questions](../../E915/manufacturing/RFQ.md) internally. Supersede its old part counts, C407, slot, thermal, via, stencil and converter sections with the [new geometry review](../design/README.md). Do not send historical plots or this design for production. Require a signed six-layer section, connector gauges, actual supported process tolerances and verification of every interface before completing routing. Rebuild matching CAD, BOM, CPL, manual rider, import overlays and all manufacturing outputs from one approved revision after engineering closure. Independently compare all six layers, polarity, library rotations and physical assembly. Each lot requires separate I01 review, quote, authorization and first-article disposition.
