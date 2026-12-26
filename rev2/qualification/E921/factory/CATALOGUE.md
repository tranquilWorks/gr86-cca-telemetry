# E9.21 sourcing and cost · 26 December 2026 UTC

**HOLD for first article and both lots.** Estimated pooled parts cost is **$217.41 per board**. The indicative subtotal with two standard assembly setups and the owner's GNSS module is **$254.02**. Actual landed cost is unknown. Do not order the board against this estimate.

## Evidence available

The [217 dated public lookups](public-20261226-HOLD.csv) correspond to the [450 factory placements](positions-HOLD.csv). All 217 were read again on December 26, including the two new reel codes. Each row retains its public URL and capture digest. These are anonymous sales counters. They cannot prove live allocations, usable pack size or factory acceptance. The [historical comparison](routes-HOLD.csv) carries 10 exact Global and 12 library matches from [December 17](../../../reviews/B3-E9/3e4f6ba/jlc/offers/README.md). They are leads for re-quotation. There is no current authenticated JLCPCB order, draft, accepted rotation map, Global offer or private balance available to this run. No inferred zero for private inventory, no quote attached and no cart action.

- [Priorities by line](../sourcing/priorities-HOLD.csv) cover all 217 keys. Start with the disabled purchase, the exceptions to automated assembly, high spend and A shortages. Public counters are zero on 61 lines, below the trial quantity on 75 for A, 79 pooled and 81 separate when consuming each balance once. C1001/C1002 and C1211 are the two extra separate-buy shortages. All 217 lack current approved quotes.
- [Intake and lookup keys](intake-20261226-HOLD.csv) keep the nine blank CAD codes separate from public candidates at R812, C1409, U406, R159, R166, R167, R829, R830 and R1401. Close by matching maker, grade, suffix and package to a confirmed library identity or an exact accepted Global offer. Verify all four Molex codes with leading zeros, plating, shroud and insertion orientation.
- [Quantities](../sourcing/quantities-HOLD.csv) use max(net plus attrition, setup minimum) per run. Take the higher of applicable legacy and current floors. Charge the MOQ on each separate purchase and once for an annual purchase with **two** setup losses. No assumption that excess can be retrieved, transferred or stored. Buy-up columns test all price breaks. The bounded columns use the observed quantity and buy flag only. Do not combine A and B bounded columns as though the same stock existed twice.
- The [Global process](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service) requires JLC review. Require one compatible inventory source per part per build. Request orderability at the complete quantities, including a separate short-shipment stress of two pieces per order under the [Global terms](https://jlcpcb.com/help/article/global-sourcing-parts-order-terms-conditions). The [preorder terms](https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions) give annual inventory loss as 0.03% of a minimum package. The reserve column rounds a full year on one listed reel upward. Replace it with the actual package, rounding, expiry, storage and allocation terms. No balances are committed.
- For each route obtain exact dated terms, MOQ, price schedule and pack increments, attrition, shelf life and both usable quantities. Include lead, inspection, repacking, import, arrival, six-month retention and cancellation exposure. Obtain the [two-lot response](response-20261226-HOLD.csv) and original evidence privately. Use `python3 -B factory/catalogue.py --quote FILE --evidence DIR` in E921. Separately use the [kit's scenario template](../../../reviews/B3-E9/1eaaa67/PROCUREMENT.md) with the matching E921 factory and intake flags. Recheck against the exact BOM, CPL and held fabrication manifest before any owner decision.

## Stop items

| Site | Procurement decision |
|---|---|
| L121 | [7443551221](https://jlcpcb.com/partdetail/C1331247) shows a positive counter but purchasing disabled. Keep this inductor pending written factory Global intake of the correct reel or a corrected buy flag. Check [the same-land rejection and sourcing keys](../../E920/experiments/coil/README.md). |
| F1101 | [08851.25DR](https://jlcpcb.com/partdetail/C3163938) remains the one fitted surface-mount line flagged manual. Require machine placement of the exact reel or JLC Global machine acceptance. Recheck fuse energy, peak and hot RMS before considering a different fuse. |
| C1404/C1405 | [TCJB476M010R0070](https://jlcpcb.com/partdetail/C308912) lacks confirmed OEM trace. Require KYOCERA AVX and correct polarity. The E suffix lead has a different identity and unresolved trace too. |
| C177 and D101 | [Two packaging changes](../sourcing/DECISIONS.md) give SMT flags. Both counters remain zero. Confirm preorder supply or exact Global, tape width, pick direction and approved angle. |
| D122 | [C7507867](https://jlcpcb.com/partdetail/C7507867) must be BZT52H-A24-QX, including grade, case and polarity. Reject C24 and non-Q. |
| C127/C128 | Keep TDK CGA6M1X7S1A336M200AC, [C3833292](https://jlcpcb.com/partdetail/C3833292). Net 50 per lot and 100 per year. Confirm preorder allocation and the effective bank under bias. |
| C407 | Only three indicated against 50 net. Require [PHV-5R4V474-R](https://jlcpcb.com/partdetail/C2620686) supply, factory secondary installation, discharge and shipping acceptance. No owner fallback. |
| U401 | Only owner placement. [Adafruit 5186](https://www.adafruit.com/product/5186) indicated 14, $19.95 for 1–9 or $17.96 for 10–99. Cover 11 more for A and 36 more overall if that stock holds. Recheck [DigiKey 5186](https://www.digikey.com/en/products/detail/adafruit-industries-llc/5186/15204092) as a second lead. Its indexed counts disagree. Verify actual PA1616D, firmware, date code and solder history. Reject the disabled JLC assembly placeholder. |

## Cash model in USD

| Scenario | Factory parts | Parts per board | Subtotal with assembly and U401 | Per board |
|---|---:|---:|---:|---:|
| Five-board engineering sensitivity | 2,502.23 | 500.45 | 3,010.41 | 602.08 |
| A or B, each purchased separately | 6,319.62 | 252.78 | 7,234.97 | 289.40 |
| A and B separately | 12,639.24 | 252.78 | 14,469.94 | 289.40 |
| Annual parts purchase, separate setups | 10,870.28 | 217.41 | 12,700.98 | 254.02 |

The five-board case is a sensitivity, with the same pricing floors and a speculative quantity-five purchase. Confirm an actual first-article quantity and any minimum panel. See [cash by category](../sourcing/scenarios-HOLD.csv). Values include blocked items at list price. The indicative [Standard PCBA fees](https://jlcpcb.com/help/article/pcb-assembly-price) assume $51.12 setup, $16.42 double-sided stencils, $3.58 manual labor, 211 unique SMT feeders at $1.53, 1,277 joints at $0.0016 and 52 secondary joints at $0.0164 per build or board as applicable. See [RFQ](RFQ.md) for the higher per-face feeder and joint sensitivity. Obtain the real panel, special foil, support, X-ray, SPI, board stack and all additional charges.

**Unknowns are excluded** from every subtotal. These include PCB fabrication, special tooling, reloading, exception work, inspection, calibration, programming, fixture, yield loss, test labor, storage, packing, freight, insurance, taxes and duties. Quote harness, crimp terminals, mating connectors, media, enclosure, vehicle adapter, optional dash and cable separately. Owner installation has an unpriced labor and inspection cost. Neither setup is funded. Do not plan a $150 sale based on this BOM.

Pooling saves $1,768.96 in the stress before storage and commercial terms. The one-reel reserve sensitivity adds $151.46. An unrestricted buy-up lowers factory parts to $10,333.47 or $206.67 each. Only $5.51 of the apparent $536.81 saving fits the public counters with enabled buying. Request quotes at 100 and 200 for U101/U1103, R513/R523 and R511/R521. Their indicated annual discounts are $98.35, $69.11 and $64.05. All three counters are zero. Confirm that these are actual tiers and excess is usable. Independent reproduction uses `python3 -B sourcing/economics.py` and `python3 -B sourcing/selection.py`.
