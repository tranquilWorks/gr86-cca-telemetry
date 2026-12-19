# E9.13 sourcing • HOLD

Use these sheets together with the [current review](../../../reviews/B3-E9/918be7e/RESULTS.md). They describe an engineering population and unsigned inquiries. No purchases, supplier contact, upload or allocation are authorized. Factory supply must come through JLCPCB library, preorder or Global Sourcing. Exclude consignment and routine owner rework.

| Factory configuration | Factory per start | Owner per start | A at month 0 | B at month 6 | Pooled parts for both builds |
|---|---:|---|---:|---:|---:|
| Preferred [BOM](../assembly/BOM.csv) · [CPL](../assembly/CPL.csv) · [schedule](preferred/schedule-HOLD.csv) | 366 | U401 PA1616D | [9,150](preferred/A-request-HOLD.csv) | [9,150](preferred/B-request-HOLD.csv) | [18,300](preferred/pool-request-HOLD.csv) |
| C407 exception [BOM](../assembly/fallback/BOM.csv) · [CPL](../assembly/fallback/CPL.csv) · [schedule](contingency/schedule-HOLD.csv) | 365 | U401 and C407 | [9,125](contingency/A-request-HOLD.csv) | [9,125](contingency/B-request-HOLD.csv) | [18,250](contingency/pool-request-HOLD.csv) |

Counts are factory net placements. Each board still has 367 fitted positions. Both populations keep all 356 SMT placements, nine top through-hole headers and four J1201 shell joints at the factory. The preferred population adds rear manual C407. Only a documented and approved C407 supply, assembly or shipping exception permits the other population. Moving that part transfers cost and labor to the owner.

## Five public mappings

These stock and minimum observations come from the [18 December review](../../../reviews/B3-E9/918be7e/PERSISTENT.md). [Source ledger](../tools/jlc-dec18.csv) · [Cross-check by variant](dec18-crosscheck-HOLD.csv) · [Full availability and risk register](availability-HOLD.csv). Independent listings support the exact MPN and package. Direct checks of the five JLCPCB pages returned no readable listing. All five require JLCPCB confirmation of identity, tape, process, lifecycle, orderable stock and price. Numbers below do not reserve stock.

| Sites | Exact MPN and corroboration | JLCPCB observation | Package and expected process | Net 25 / 50 | Check first |
|---|---|---|---|---:|---|
| R128 | [WSL1206R0200FEA](https://www.digikey.com/en/products/detail/vishay-dale/WSL1206R0200FEA/712488) | [C844895](https://jlcpcb.com/partdetail/VishayIntertech-WSL1206R0200FEA/C844895) · 12,329 | 1206 SMT, 20 mΩ | 25 / 50 | Library |
| R153 | [WSLP0603R0500FEA](https://www.digikey.com/en/products/detail/vishay-dale/WSLP0603R0500FEA/9758296) | [C2097541](https://jlcpcb.com/partdetail/VishayIntertech-WSLP0603R0500FEA/C2097541) · 5,137 | 0603 SMT, 50 mΩ | 25 / 50 | Library |
| R151 | [WSL1206R1500FEA](https://www.digikey.com/en/products/detail/vishay-dale/WSL1206R1500FEA/712502) | [C2076038](https://jlcpcb.com/partdetail/VishayIntertech-WSL1206R1500FEA/C2076038) · 56 | 1206 SMT, 150 mΩ | 25 / 50 | Library, only six spare before loss |
| L121 | [7443551600](https://www.we-online.com/components/products/datasheet/7443551600.pdf) | [C6089378](https://jlcpcb.com/partdetail/WurthElektronik-7443551600/C6089378) · 0 | WE-HCI 1365 SMT, 6 µH | 25 / 50 | Preorder, minimum 2 |
| R511 and R521 | [RNCF0805TKY12K7](https://www.mouser.co.uk/en/ProductDetail/SEI-Stackpole/RNCF0805TKY12K7?qs=sGAEpiMZZMtlubZbdhIBIFtUjlT065uizwVAo2TTxFw%3D) | [C4231814](https://jlcpcb.com/partdetail/SEI_Stackpole_Elec-RNCF0805TKY12K7/C4231814) · 0 | 0805 SMT, 12.7 kΩ | 50 / 100 | Preorder, minimum 10 |

The library code stays with the MPN. Route and signed intake ID are separate. Allow Global fallback through JLCPCB only with the same exact part. Reject lookalikes such as DEA, a different WSLP resistance, FTA18 or a different TKY value. R151 requires an alternate exact-part JLC route if either lot exhausts the six-piece buffer. Even three losses per build leave no spare for pack rounding. Treat all 13 preorder groups as at risk until receipt and assembly dates are confirmed. Retain [TDK CGA6M1X7S1A336M200AC](https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA6M1X7S1A336M200AC), C3833292, at both sites. Its prior preorder minimum of 17 is below net 50 per lot and 100 per year.

## Outstanding identities

* R155 remains **RNCF0603TKY4K70**, 4.70 kΩ, with R156 RNCF0603TKY2K00 at 2.00 kΩ. [DigiKey](https://www.digikey.at/en/products/detail/stackpole-electronics-inc/RNCF0603TKY4K70/16500330) lists the cut-tape key `738-RNCF0603TKY4K70CT-ND`. Check it only through JLCPCB Global. No 4.99 kΩ. Vishay PLT0603Z4701LBTS / C4050076 is a zero-stock contingency outside both BOMs.
* C407 remains KEMET FMR0H104ZF. The [previous Global record](../../../reviews/B3-E9/3e4f6ba/jlc/offers/global.csv) showed Element14 UK, 1,000 pieces, MOQ 5, 10–15 business days and $230.37 for 50. [UK listing](https://uk.farnell.com/kemet/fmr0h104zf/cap-0-1f-5-5v-super-cap-radial/dp/2708920) is an identity lead. Confirm exact leads, slot fit, polarization, manual soldering, support and shipment. Neither Global route was accessible for authenticated follow-up. Both catalog fields stay blank.
* Reconfirm the leading-zero Molex identity 0430450402 against the short public listing. D101 C7310058 requires explicit PowerDI5 SMT confirmation despite the wave listing. No clearance by inference from a catalog code.

## Compare A+B with a pool

For each assembly use the larger of net plus assembly loss or the assembly minimum. For separate buys apply MOQ and round each up to the pack increment. For a pool add both assembly requirements first, then apply the purchasing MOQ and pack rounding once. Include two setup and loss events. Check incoming dates, reserved quantity through month six, shelf life, ownership of excess and storage. A+B and the pool are alternatives. Do not sum public, distributor and allocated quantities.

[Readback](readback-HOLD.csv) finds codes on 160 of 162 preferred factory MPNs. Only 23 have recorded loss quantities, 11 have historical orderable quantities and 28 have recorded purchase floors. For the five new mappings these floors reflect net and any known MOQ only. Blank cells mean unknown. Keep current price, lead time, receipt date and allocation blank until verified.

[Economics](preferred/economics-HOLD.csv) combines $1,646.36 from 15 displayed 17 December lines with $3,223.9086 from 87 additional older tier calculations. **$4,870.2686 per 50, or $97.41 per start, is incomplete.** [The missing 60 factory MPNs](totals-HOLD.json), GPS and 13 services remain unpriced. At $150 retail, 48 sales, 30% illustrative gross target and $5 reserve per sale, $4,800 covers the entire run. The partial alone exceeds that by $70.27. [Exception economics](contingency/economics-HOLD.csv) excludes owner C407. Neither option has a complete landed quote.

## Follow-up when authorized

Read each exact linked listing and compare package, suffix, manufacturer, polarity where relevant, reel and process. Record the rendered originals. The following read-only commands list the five pages, recheck local joins and validate completed signed returns after separate authorization. Use outside directories and an ISO date for A. Follow the [existing calendar and signing procedure](../../E912/sourcing/README.md#checking-a-return-offline) with the E9.13 forms. Keep the `lcsc` column fixed. Record the actual warehouse or Global intake code in `incoming_code`, calendar receipt in `receipt_date` and applicable quote terms in the return fields. Keep pooled evidence separate. Use `--contingency` only for the documented C407 exception.

~~~bash
# From rev2/qualification/E913 with the matching native board output
python3 -B -c 'import csv; print(*(r["public_url"] for r in csv.DictReader(open("tools/jlc-dec18.csv"))),sep="\n")'
python3 -B tools/supply_readback.py "$scratch/board"
python3 -B tools/receipts.py "$RETURNS" "$CONTROL" "$DATE_A"
~~~

Missing evidence keeps the lot on hold. A successful offline format and integrity check cannot authorize procurement.
