# First article and recurring orders · December 27, 2026

**Recommendation — keep the pilot and both lots on HOLD.** Review [electrical failures](../power/README.md) before committing any money. The [selected hardware](../quote/README.md) calls for JLC to install 450 placements across 217 part numbers including C407. Only U401 PA1616D goes to the owner. Do not move shortage lines to the owner.

The latest public sweep ran December 27, 04:02–04:10 UTC. All [217 dated rows](public-20261227-0410.csv) match the engineering population. Since [23:57 UTC on December 26](public-20261226-2357.csv) 32 presale counters moved. No listed tier, pilot shortage, purchase choice or scenario price changed. The [earlier check](../sourcing/recheck-HOLD.csv) showed 25 for F101 and 52 for U152. The two latest sweeps both showed 24 and 28. There are 61 zeros, 76 short of the conservative A purchase, 80 short pooled and 82 short if separate buys draw from one balance. None has a current authenticated allocation.

The [unsent 217-line inquiry](inquiry-HOLD.csv) reconciles the actual BOM, CPL and all four order options without in-house cost targets. Treat all codes and MPNs as text, including leading zeros. The [factory draft](../factory/RFQ.md) identifies exact process questions. Regenerate with `python3 -B order/inquiry.py` for readback or append `--write` only when regenerating dependents. Retain every status pending an authenticated return.

## First spend decision

Start with a price for **two assembled units**, including the number of bare boards the factory requires for this panel. Obtain a five-unit alternative before choosing. [Standard PCBA](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) lists two pieces as its lower assembly limit. The exact six-layer stack, [rails and fiducials](https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order), trials consumed by qualification and factory review can change the quantity. Two cannot establish production yield.

These are **USD comparison subtotals**. Blocked parts retain their historical list prices so the scenarios cover the same hardware. No current quote, cost ceiling or buy authority follows from any row.

| Plan | Factory parts with preorder floors | Factory parts with stock and tier assumptions | Including indicative assembly and U401 | Per board |
|---|---:|---:|---:|---:|
| [2 boards](pilot2-HOLD.csv) | 2,106.42 | 995.14 | 1,453.78 | 726.89 |
| [5 boards](pilot5-HOLD.csv) | 2,502.21 | 1,560.23 | 2,096.33 | 419.27 |
| [25 boards once](lot25-HOLD.csv) | 6,319.61 | 5,685.99 | 6,693.13 | 267.73 |
| 25 twice with separate buys | 12,639.22 | 11,379.41 | 13,393.69 | 267.87 |
| [Pooled](pooled-HOLD.csv), before storage | 10,870.25 | 9,900.47 | 11,914.75 | 238.29 |
| [Pooled](stored-HOLD.csv), storage allowance | 11,021.72 | 10,034.49 | 12,048.77 | 240.98 |
| [Per-part choice](mix-HOLD.csv), storage on pooled lines | 10,969.88 | 10,002.19 | 12,016.46 | 240.33 |

For two, [69 part numbers](coverage-HOLD.csv) lack even enough indicated stock for placement plus assembly allowances. Five adds two more, including C407. The five-unit comparison adds $642.55 before exclusions. For the two real 25-board starts six months apart, choosing 75 separate and 142 stored lines saves only $32.31 annually versus one stored buy. Quote the simpler stored option first, contingent on shelf life, excess, moisture controls and actual six-month allocations. The first article has its own quantities. Its leftovers have no production credit.

Even assigning every installed part its cheapest tier at exactly net demand gives $144.9244 per board in this list. Adding the $17.96 owner lead exceeds $150 before bare board and assembly. This is a deliberately unrealistic lower comparison for the **current list**, with no implication about negotiated or Global prices. The largest pooled line is eight [10 kΩ resistors](../sourcing/ten-HOLD.csv) at $24.57 per board. Keep precision and tracking limits intact.

## Where to look first

Use [exceptions by exact MPN](exceptions-HOLD.csv) with the [complete queue](triage-HOLD.csv). Of 87 exceptions, 77 have direct [DigiKey, Mouser or Farnell search leads](keys-HOLD.csv) found December 27, including 61 of the 69 short for two. Ten retain the manufacturer number only. A catalog number may differ from the MPN. Require exact suffix, reel, package and OEM authorization. Search inside [JLC Global Sourcing](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service) only. No off-platform factory purchase. The distributor pages establish search identities only. Cached availability and lead times are unsuitable for commitments.

1. L121 C1331247 shows 162 with purchasing disabled. Check the lifecycle conflict, orderability or exact 7443551221 Global intake. F1101 requires machine acceptance of 08851.25DR even when a cut-tape SKU exists. Resolve C1404/C1405 trace to KYOCERA AVX for TCJB476M010R0070. Review [nine code mappings and four Molex codes](estimate-HOLD.json) against markings and plating.
2. Confirm C407 factory secondary assembly, vent clearance, restraint and shipping. Its public count of three only covers the smaller pilot before unconfirmed minimums. Confirm the remaining manual joints, both fuses, connector stakes, and U401 dry pads. Reconcile every transformed pick and pad against [the datums](../quote/datums-HOLD.csv).
3. Obtain the dated draft or order, private stock, assembly losses, Global offers and packing terms. The December 17 authenticated offers refer to different quantities and hardware. The exceptions table retains matching historical SKUs, prices, and business-day ranges for comparison only. No orderable day is known. A Global part must clear factory review and reach the warehouse. Avoid mixing inventory and Global supply for the same part on one order.
4. Request the real [fee schedule](https://jlcpcb.com/help/article/pcb-assembly-price) by order. The middle profile charges 211 feeder loads, two-sided setup and stencil, 1,277 SMT and 52 secondary joints, labor, a placement check, estimated packing on the board envelope and X-ray at 11 screened placements per board. [63 scenarios](cost-HOLD.csv) also cover one flagged site and a higher case with U201, 243 face-specific loads and rigid fixtures. The three profiles are sensitivities. [Adafruit 5186](https://www.adafruit.com/product/5186) listed 14 at review, $19.95 below ten and $17.96 at 10–99. Verify stock and provenance for every start.
5. **Excluded or unknown** are bare PCB and panel, premium stencil work and tooling, additional inspections and fixtures, Global and commodity charges, duties, freight, tax, programming, calibration, test, yield, storage, rework, packaging differences, harness, enclosure, display and other accessories. Confirm landed USD and delivery terms with the matched design before deciding.

## Calculation and intake

[In-stock extended parts](https://jlcpcb.com/help/article/what-is-jlcpcb-parts-pre-order-service) may avoid a purchase minimum. The trial retains both [assembly minimum and loss](https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions) per start. Use the larger public or historical piece count for each. Verify those fields and any rate, reel multiple or independent side setup with the factory. Direct pricing is hypothetical only on enabled extended rows where the entire required count fits the indicated counter. Never spend one counter twice. Other rows retain preorder floors. For each price tier test one feasible entry quantity. A higher tier can reduce cash even with excess. In the stored case reserve one year's rounded 0.03% of one minimum package per line. Additional reels or conditions require repricing. The Global plus-two column preserves a separate short-shipment sensitivity.

From E921 run the following with Python 3.11 or later.

```bash
python3 -B order/pilot.py
python3 -B order/proof.py
python3 -B order/break_even.py
python3 -B order/shortage.py
python3 -B order/inquiry.py
python3 -B order/test_pilot.py
python3 -B order/validate.py 2 --template "$private/new-pilot"
```

Generate a fresh template for this worksheet. Its checksum, the PCB and all eight fabrication files are bound to the pilot. Keep the individual exception entries blank until the corresponding written confirmation exists. L121 needs the buy restriction resolved, C1404/C1405 need OEM traceability, and C177, D101 and F1101 need automated SMT acceptance for the exact packs. Confirm each applicable entry with `CONFIRMED`. Generic process approval alone is insufficient. Placeholder identifiers, whitespace receipts and linked evidence directories are refused. The [two-start review](../factory/CATALOGUE.md) requires the same specific exceptions.

Use an existing private parent outside Git. Select 2, 5 or 25. Fill the private pilot JSON from the actual dated return only. Include item totals, USD charges excluding those lines, and U401 separately. Use explicit zeros for confirmed included costs. Keep all receipts in its `receipts` folder under their lowercase SHA-256 digest. Return placement centers, sides, angles and identified pad locations inverse-mapped into the exact quote drawing frame using the documented panel and library transforms. Preserve the supplier's original overlay in the source receipts. Resolve discrepancies in the editable design or mapping before updating the packet. Do not adjust values to fit a check.

Run `python3 -B order/validate.py 2 --review "$private/new-pilot"` for that pilot. The local check reconciles coverage, reference identities, arithmetic and file integrity. A human must authenticate the files and review the actual transforms, terms and supplier decisions. An accepted pilot record leaves [both 25-board checks](../factory/CATALOGUE.md), engineering and physical gates independent. Keep private records out of Git.

## What transfers from the earlier design

The [December 17 supplier review](../../../reviews/B3-E9/3e4f6ba/jlc/offers/README.md) covered 366 placements. The [full reconciliation](history-HOLD.csv) finds 260 sites with unchanged reference and MPN, 86 changed parts at retained references, 20 removed sites and 104 additions. Of 217 current part numbers, 112 were on that BOM. Only 72 have identical reference sets. Old package names, customer terms, overlays and factory decisions cannot be transferred solely by matching part numbers.

- Of 24 library observations, 20 still have the same MPN and C-number, 13 have a price and ten have the exact current minimum pooled preorder quantity before storage.
- Eleven of 14 Global offers remain MPN leads. Seven old quantities equal today's modeled library preorder quantity. **Ten** equal the modeled Global requirement when the library-only MOQ is excluded. R503, R821 and R1205 explain the difference. R165 and R184 together now require 100 pieces versus 50 priced. C407 is Eaton PHV-5R4V474-R. The older FMR0H104ZF quote cannot supply it.
- The [two page counters](balances-20261227-HOLD.csv) are separate indicators from the same public record. Never add them. For pooled preorder, both fall short on 77 lines. J701–J704 show 0 presale and 698 overseas for 200 required, J1201 shows 0 and 1,019 for 50, R1406 shows 49 and 55 for 50. Query the actual warehouse and available-to-order quantity first. L121 is disabled and shows 162 presale but zero overseas. Neither value establishes a purchasing route.
- Check loss thresholds on the [actual assembly order](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2). The exposed large-usage ratios are 0.2% or 0.4%. Applying each ratio to net use per 25-board setup and rounding up, with no threshold or waiver, raises pooled components from $10,870.25 to $11,141.35 if the higher of that and fixed loss applies, or $11,145.06 if both apply. These are stress cases before storage. Obtain rounding, threshold, face charges and exact gross quantities.
- The historical 0.20 mm drill in a 0.40 mm via is absent. All 68 vias at that drill use 0.60 mm lands, 0.15 mm above the multilayer 0.45 mm threshold in the [factory quote guide](https://cart.jlcpcb.com/quote). Across 903 through vias the smallest nominal annulus is 0.15 mm. This removes that specific small-land surcharge trigger. Still price electrical testing, POFV, final ring, pressed stack, copper and panel requirements together.

Rebuild the joins with `python3 -B order/history.py`. Set `JLC_ORDER_PAGES` to the original private folder of HTML captures for an independent extraction of both counters and loss fields. A different capture must undergo a fresh dated review.

## Global Sourcing price requests

Use the [30 exact price leads](indices-20261227.csv) only as search targets inside [JLCPCB Global Sourcing](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service). The indexed US DigiKey pages were checked December 27. Their crawl labels range from last month to five months earlier. They do not establish current stock, JLC eligibility or usable tape. Confirm official manufacturer, full suffix, lot traceability, incoming process, assembly, attrition and ship dates in the dated return. Keep assembly with JLCPCB, including C407.

[150 comparisons](break-even-HOLD.csv) rank the same fitted MPNs. Each Global request keeps the assembly quantity and loss, adds two pieces per buy as a short-shipment challenge and includes the prior storage allowance if pooled. Charge the minimum across reachable indexed breaks. Require enough indicated units for both buys before counting an opportunity. Compare against the cheaper JLC library scenario for each exact part over the same production. A positive allowance is the most **additional** total cost the indexed option could bear before losing that advantage. A negative result may still be the only supply route.

| Scenario | Leads below JLC comparison | Gross room, USD | Room after 30% stress, USD |
|---|---:|---:|---:|
| Two boards | 3 | 29.56 | 14.85 |
| Five boards | 4 | 62.63 | 26.22 |
| First 25 | 10 | 436.10 | 211.93 |
| Both 25s | 9 | 898.10 | 491.99 |

The uniform 30% case is a sensitivity. Obtain actual component-specific terms for handling, inspection, customs, shipping, machine preparation, storage and unaccepted stock. The pilot priority is 18 RNCF0603TKW10K0, four SDT15150VP5-7 and four WSL1206R1500FEA. For the two production starts, first check [403 Stackpole 10 kΩ](https://www.digikey.com/es/products/detail/stackpole-electronics-inc/RNCF0603TKW10K0/10290272), [53 Eaton C407](https://www.digikey.com/es/products/detail/eaton-electronics-division/PHV-5R4V474-R/3878064) and [54 Vishay R151](https://www.digikey.com/en/products/detail/vishay-dale/WSL1206R1500FEA/712502). Together they account for $749.89 of room. Even full realization across all nine would leave about $222.37 per board before omitted charges on the same assumptions. The quoted and reserved fields remain empty. Keep the primary estimates unchanged until matched offers arrive.
