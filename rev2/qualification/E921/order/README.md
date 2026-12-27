# First article and recurring orders · December 27, 2026

**Recommendation — keep the pilot and both lots on HOLD.** Review [electrical failures](../power/README.md) before committing any money. The [selected hardware](../quote/README.md) calls for JLC to install 450 placements across 217 part numbers including C407. Only U401 PA1616D goes to the owner. Do not move shortage lines to the owner.

The last complete public sweep ran December 26, 23:48–23:57 UTC. [217 dated rows](public-20261226-2357.csv) match the exact engineering population. Since the [previous read](../sourcing/recheck-HOLD.csv), 101 counters and two price schedules changed. F101 fell from 25 to 24 and U152 from 52 to 28. These counts can change again. There are 61 zeros, 76 short of the conservative A purchase, 80 short pooled and 82 short if separate buys draw from one balance. None has a current authenticated allocation.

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
python3 -B order/shortage.py
python3 -B order/test_pilot.py
python3 -B order/validate.py 2 --template "$private/new-pilot"
```

Use an existing private parent outside Git. Select 2, 5 or 25. Fill the private pilot JSON from the actual dated return only. Include item totals, USD charges excluding those lines, and U401 separately. Use explicit zeros for confirmed included costs. Keep all receipts in its `receipts` folder under their lowercase SHA-256 digest. Return placement centers, sides, angles and identified pad locations inverse-mapped into the exact quote drawing frame using the documented panel and library transforms. Preserve the supplier's original overlay in the source receipts. Resolve discrepancies in the editable design or mapping before updating the packet. Do not adjust values to fit a check.

Run `python3 -B order/validate.py 2 --review "$private/new-pilot"` for that pilot. The local check reconciles coverage, reference identities, arithmetic and file integrity. A human must authenticate the files and review the actual transforms, terms and supplier decisions. An accepted pilot record leaves [both 25-board checks](../factory/CATALOGUE.md), engineering and physical gates independent. Keep private records out of Git.
