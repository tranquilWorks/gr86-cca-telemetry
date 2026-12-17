# GR86 E9.11 · JLCPCB sourcing decision, 17 December 2026

**Engineering hold.** Every one of the 11 previously flagged manufacturer part numbers has a JLCPCB purchasing path. Ten had sufficient exact-match Global Sourcing offers. C127 and C128 share one TDK part with zero factory stock and a library preorder only. Make that part the first procurement check. The other immediate check is whether JLCPCB will install and ship C407. No stock was reserved, no order was placed and no factory sign-off was obtained.

This is a review of the [16 December trial](../README.md) at `2b891d75` against the E9.11 design at `3e4f6ba7`. The current engineering trial below keeps four more original parts. The earlier files remain intact for comparison.

## Pick one build after validation

| Trial | Owner installs after delivery | JLCPCB installs | Placements to reconcile |
|---|---|---|---|
| [Preferred BOM](one-owner-BOM-HOLD.csv) | U401 PA1616D | 356 SMT and 10 through-hole | [366 placements](../../../../../qualification/E9/assembly/CPL.csv) |
| [Fallback BOM](two-owner-BOM-HOLD.csv) | U401 and C407 FMR0H104ZF | 356 SMT and 9 through-hole | [365 placements](../two-owner/CPL-HOLD.csv) and [9 manual](../two-owner/manual-HOLD.csv) |

Use the [full planning schedule](schedule-HOLD.csv) for the preferred population. Omit exactly the C407 row for the fallback. The MPN and packaging identifiers in [Global Sourcing](global.csv) and [the parts library](library.csv) are the comparison evidence. Do not substitute a distributor order code for a JLC library code. R1121 and C407 require their Global Sourcing matches. Refresh any identifiers assigned at warehouse intake. The exported BOMs retain the review footprints and are unsuitable for manufacturing until native regeneration and approval.

## Eleven flagged parts

Quantities cover two separate 25-board runs. The annual requirement includes the larger of the observed per-run loss allowances. Price columns are USD totals at the indicated quantities. A blank library balance is unknown. A dash here indicates no usable offer observed through that route.

| Locations | Manufacturer part number | Annual need | JLC library preorder qty and estimate | JLC Global Sourcing qty and displayed total |
|---|---|---:|---:|---:|
| C127, C128 | CGA6M1X7S1A336M200AC | 100 | 100 · $55.79 | — |
| C407 | FMR0H104ZF | 50 | — | 50 · $230.37 |
| F101 | 0885001.DR | 50 | 50 · $263.87 | 50 · $253.96 + $25.40 |
| F1101 | 08851.25DR | 50 | 50 · $43.34 | 50 · $253.96 + $25.40 |
| R115, R116 | HVCB0603FDD20M0 | 100 | 100 · $242.81 | 100 · $268.45 |
| R131, R136 | WSLP0603R0330FEA | 100 | 100 · $36.04 | 100 · $75.19 |
| R1121 | CPF1206B590KE1 | 50 | — | 50 · $32.41 |
| R1205 | RT0603BRD07267KL | 82 | 396 · $9.03 | 82 · $8.48 |
| R1404 | CPF0603B14R3E1 | 58 | 81 · $9.12 | 58 · $29.13 |
| U101, U1103 | LTC4367HMS8#TRPBF | 100 | 100 · $433.25 | 100 · $959.35 |
| U122 | LM4030AMF-4.096/NOPB | 50 | 50 · $264.60 | 50 · $217.72 |

The 11 groups total 750 fitted pieces, 790 with the planning allowances, or 813 purchased at the lower displayed totals including the R1404 minimum. The lower-price combination is **$1,573.20** across 50 boards. Using Global Sourcing wherever shown plus the TDK preorder gives **$2,435.61**, including the two visible $25.40 additions. The $862.41 difference is a comparison of estimates. It excludes other BOM groups, bare boards, assembly, handling, additional inspection or customs fees, taxes, freight, and owner work. The display fuse and controller price differences deserve explicit supplier confirmation before relying on savings. If C407 is owner-installed, remove its $230.37 factory line and budget a separate owner purchase.

## Ordering sequence and acceptance

1. **Check TDK first.** Confirm [C3833292](https://jlcpcb.com/partdetail/C3833292) for 100 parts, minimum 17. The search list showed $0.5374 each and the detail page showed $0.5579. The estimate above uses the latter at quantity 100. [TDK](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA6M1X7S1A336M200AC) lists production, reflow and −55 to +125 °C. TDK's Mouser balance does not prove JLCPCB can acquire it. Recheck terminations, the C127/C128 land discrepancy in [the engineering assignment](../../PERSISTENT.md), bias, temperature and effective capacitance. If rejected, seek an exact factory part request before redesign. Avoid a silent X5R downgrade.
2. **Resolve C407 before buying it.** The quoted manufacturer is KEMET. Exclude the cheaper TOKIN-labelled rows until manufacturer equivalence is documented. Require JLCPCB acceptance of a polarized bottom-side through-hole operation after SMT, 5 mm lead pitch, actual clearance, orientation, and US shipment with the capacitor installed. The [KEMET FM guide, mounting section](https://search.kemet.com/component-documentation/download/datasheet/FM0H103ZF-L1.pdf#page=16) prohibits IR or vapor-phase reflow for FM. Follow its flow or iron limits. If declined use the two-owner packet and source C407 independently. Do not order a loose spare through JLCPCB. [Consignment restrictions](https://jlcpcb.com/help/article/consignment-part-terms-conditions) are separate from Global Sourcing approval.
3. **Refresh all 155 factory groups.** The schedule has 23 refreshed groups, comprising eight with adequate orderable balances and 15 with procurement leads. Fourteen of those 15 have Global Sourcing offers. The remaining 132 groups retain the December 16 public screen and require an actual parts match, quantity and availability check. The fallback has 154 groups. Check both the 25-board assembly setup and any pooled purchase using the actual board, process, panel and part data. For each group calculate twice the larger of the assembly minimum and 25 boards times placements plus per-run loss. Then apply the purchasing minimum and pack increments. The double-sided calculator is a conservative planning choice for this board. Confirm any lower allowance for parts used on a single face. The Global Sourcing estimates of 8 or 2 for some resistors were lower than the double-sided guide's 16 or 4. Do not add the two allowances together.
4. **Use one route per MPN per run.** F101 showed 34 stocked but only 32 available to buy into the library. R503 showed 123 stocked but just 49 orderable against 41 per run. For R503 price 82 through [library preorder](https://jlcpcb.com/partdetail/C861352) at $2.25 or Global Sourcing at $9.00. Verify any revised minimum. R503 is outside the 11-line subtotal. F1 is the harness connector with 57 orderable against 50 needed. Verify the leading zero in the Molex MPN and mating key. Check Q152/Q153 at 58 per lot. Never add public stock to a Global Sourcing quantity to fill the same MPN on a single order.
5. **Acquire only after design approval.** Start with the [Order Parts Hub](https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/) and [Global Sourcing](https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1). Confirm all final lines including labels, minimums, packaging, validity, supplier dates, and fees before payment. Select only one accepted route per line. Recheck the actual warehouse receipt and inventory remaining for lot B six months later. Distributor stock and displayed lead times can change. The supplier reviews Global Sourcing after payment. Published rules cover [library preorders](https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions), [compatible inventory](https://jlcpcb.com/help/article/how-to-build-your-own-parts-library-in-jlcpcb) and [Global Sourcing fees and review](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service). Reconcile the visible fuse add-ons with the final fee breakdown. No owner consignment and no third owner installation.

## Engineering decisions

The new comparison BOM restores four originals relative to the December 16 trial. This leaves **22 candidate MPN changes across 29 placements** against E9.11. Apply the selected BOM, never the historical overlay alone.

| Site | Original selected for review | Why and fallback |
|---|---|---|
| L151 | XGL6030-682MEC, C3911557 | 445 orderable against 50 required. Avoid the 3 mm height increase of XAL6060. Confirm exact suffix and repeat thermal and converter checks. |
| J1201 | USB4105-GF-A, C3020560 | DigiKey cut tape via JLCPCB at $38.87 for 50. Keep the original shell stakes. Check connector fees, slots and retention. Avoid automatic selection of the -120 suffix. |
| U1102 | THVD2410DR, C1849398 | Preserve the original edge rate. Compare $35.95 library estimate to $315.96 from TI via JLCPCB. Keep the 250 kbaud harness verification. Neither DRBR nor the faster THVD2450 is approved here. |
| R165 | CRM2512-FX-4R70ELF, C1694255 | DigiKey via JLCPCB at $19.42 for 50. Keep the original part while closing pulse energy, stuck-on fault and repetition limits. |

The original R1121, R1404 and R155 have library preorder estimates only. Recheck C870221, C860123 and C19679768 if a trial part fails engineering review or originals become stocked. They have separate rows in library.csv and are excluded from the totals. The original R122 and R123 did not return exact Global Sourcing offers. Keep their proposed pair under joint 5 V error-budget review. Retain the exact 32 ms controller family, A-grade reference and fuse ratings. Document all assembly approvals, circuit simulations, remaining stack and tolerance checks, first-article measurements and human disposition in the next design revision.

## Reproduce

Run `python3 reconcile.py` and `python3 test_offers.py` in this directory. To rebuild comparison files from the captured data use `python3 reconcile.py --write`. These commands verify frozen inputs, quantities, part identities, cost arithmetic, both placement splits and output consistency. They perform no network, order, CAD, ERC, DRC, or fabrication operation. A change in source data requires fresh decisions and totals.
