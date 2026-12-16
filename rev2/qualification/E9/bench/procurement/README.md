# Supplier and cost review • 16 December 2026

[Unsent RFQ](RFQ.md) · [public leads](leads.csv) · [price sensitivity](sensitivity.txt) · [wider feedback sweep](wide.csv.gz)

**No allocation, quote or fabrication agreement.** The public listing observations below come from indexed pages of different ages and regions. Reconfirm exact suffix, validity, price, packaging, shipping and inventory before any purchase. Do not combine currencies or replace historical JLC totals with unapproved public leads.

## Factory supply and exceptions

Request **366 factory placements** including the ten factory manual positions. Only U401 is planned for owner assembly. For the 20 factory positions without catalog codes, [the sourcing worksheet](assembler.csv) adds six candidate JLC/LCSC matches covering seven placements plus distributor leads for 13 placements. All 17 factory lines remain the assembler's responsibility. Verify each suffix, land pattern, packing and actual allocation. The public U401 listing has an ambiguous manufacturer and does not change the owner plan.

Try direct library allocation, then [JLC Global Sourcing](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service) for exact parts, including the six previously short lines. Obtain confirmation before counting any line as available. Request cut tape for R122 and R123. Consignment requires separate agreement. Keep the authoritative part numbers and blank unverified codes in the baseline. Do not populate suggested substitutes from a search result.

If the assembler cannot supply or install an exact part, allow **three owner placements total**, counting U401. The prepared exceptions are C407, R122 and R123. Select at most two. All [seven possible splits](splits.txt) were checked against KiCad 9.0.9 paste exports. If another part goes short, seek factory sourcing or an engineering review. The owner still needs a verified source for each exception. Never power a board with either feedback resistor missing. If either is owner installed, require the factory to skip powered tests and transfer them explicitly to the owner after value, joint and continuity inspection.

Run from this directory with PY and K9 as in [verification](../../VERIFICATION.md). For example, if the factory cannot source the two precision resistors, use a new directory and keep C407 factory fitted.

    python3 split.py /tmp/E9-feedback-review R122 R123
    python3 quote.py 25 /path/to/engineering-estimate.csv R122 R123

Use the matching BOM, CPL, SMT, manual, contact and placement lists, both replacement paste layers, owner list and quote schedules together. The generated files are for DFM review. Copper, holes, solder mask and component locations stay unchanged. The serial traveler must identify the exact split. Run python3 split.py with no arguments to replay all seven cases. The audit checks the requested route and actual assembly responsibility for every reference. Review the signed quote separately for actual supply, exact owner parts, supplier stack and exclusions. No allocation, MOQ relief or price target is implied by selecting an alternate split.

## What changed in the estimate

Matching supplier code, manufacturer and a single omitted leading zero recovers four likely Molex matches covering seven connectors. [Molex lists both 430451202 and 0430451202](https://www.molex.com/en-us/products/part-detail/430451202). The other leads are [430450802](https://www.molex.com/en-us/products/part-detail/430450802), [430450402](https://www.molex.com/en-us/products/part-detail/430450402) and [430450602](https://www.molex.com/en-us/products/part-detail/430450602). Keep their original numbers and verify mating face, key, plating and packaging. The [working file](connector-screen.csv) applies only these four explicitly enumerated matches to the December 9 history. Exact original BOM and totals stay intact.

| Starts | Original 111 lines | Four likely matches | Subtotal per start | Remaining at $150 |
|---:|---:|---:|---:|---:|
| 25 | $97.95 | $11.20 | $109.15 | −$13.15 |
| 50 | $87.37 | $9.92 | $97.30 | −$1.30 |

This uses 24 sales per 25 starts, 30% margin and $5 reserve per sale, equivalent to a $96 allowance per start. Even before the remaining 41 lines, board fabrication, assembly, test and shipping, the pooled component scenario implies $151.93 retail. No viable $100–150 build is demonstrated. Quote U151 and L151 together for volume pricing and both controllers independently. U151, L151, U101/U1103, U905 and F101 account for about $28.75 per start in the 50-start subset. Do not delete independent protection to meet price.

## Allocation leads and feedback alternatives

Five of six historical short lines have indicative distributor quantities. TE has an identity reference only. [H-grade controller](https://www.digikey.com/en/products/detail/analog-devices-inc/LTC4367HMS8-TRPBF/5699886), [C907](https://www.digikey.com/en/products/detail/murata-electronics/GCJ21BR71C475KA01L/5030048), [R1205](https://www.digikey.com/en/products/detail/yageo/RT0603BRD07267KL/1072399), [F101](https://www.digikey.com/en/products/detail/littelfuse-inc/0885001-DR/8345690) and [load switches](https://www.digikey.com/en/products/detail/texas-instruments/TPS22953QDQCRQ1/18159765) have exact product pages. [LCSC C4131290](https://www.lcsc.com/product-detail/C4131290.html) identifies TE Connectivity RQ73C2A200KBTD for R513 and R523. Quantity and price remain blank. Confirm supply for 100 plus any attrition at 50 starts. No Vishay substitution is approved. The checker compares transcribed listing manufacturer and MPN against the requested identities. Independent review of supplier evidence remains necessary. [Screen documentation](https://docs.waveshare.com/ESP32-S3-Touch-LCD-4.3B) establishes SKU identity only. [JLCPCB's public tool](https://cart.jlcpcb.com/client/template/placeOrder/impedance.html) does not establish approval of this exact copper combination or tolerance.

The [original 0805](https://www.digikey.si/en/products/detail/stackpole-electronics-inc/RNCF0805TTW1K33/27748084) has a 5,000-piece listing at €6,325.50 and the [original 0603](https://au.mouser.com/en/ProductDetail/SEI-Stackpole/RNCF0603TKY15K8?qs=IKkN%2F947nfD4iQhgPw3LDA%3D%3D) a 1,000-piece regional listing at A$1,400. Seek exact cut tape before committing capital. The alternative [Yageo 1.33 kΩ 0805](https://www.digikey.com/en/products/detail/yageo/RT0805BRD071K33L/5139259) and [15.8 kΩ 0603](https://www.digikey.com/en/products/detail/yageo/RT0603BRD0715K8L/1072264) appeared available at a combined US$7.38 for 50 of each before feeder losses. Both are 0.1% and 25 ppm/K. Request package, working voltage, power derating and life-drift confirmation for both positions. The static model gives 0.318 V at R122 and 3.778 V at R123. Each dissipates below 1 mW.

[alternate.sh](alternate.sh) preserves the E9 netlist and fitted BOM contract and alters only the opposite-sign resistor error envelope in a scratch copy. The trial assumes 0.10% initial error plus 0.3125% TCR excursion over 125 K and the [Yageo RT series endurance limit](https://datasheet.lcsc.com/datasheet/pdf/46d7760c582640714d605308a25a220a.pdf?productCode=C852669#page=8) of 0.5% plus 0.05 Ω. The additive maximum for 1330 Ω is 0.91626%, rounded up to 0.920% on both parts with opposite signs. The endurance condition is 1,000 hours at 70 ±5 °C with 1.5 hours powered, 0.5 off. It cannot establish drift over vehicle life or multiple combined stresses. The previous 0.05% allowance is withdrawn. This tests sensitivity to a wider tolerance pair at unchanged nominal resistance. It does not qualify the proposed manufacturer or prove the life-drift assumption.

| Sweep | Expected passing | Negative controls rejected | Lower reserve | Upper reserve | Minimum off-time reserve |
|---|---:|---:|---:|---:|---:|
| E9 exact | 13,632 | 32 | 18.356 mV | 10.375 mV | 0.00789 ns |
| ±0.920% | 13,632 | 32 | 9.579 mV | 5.686 mV | 0.00494 ns |

Both timing residuals depend on the timestep and enforced minimum off-time. Keep the exact pair in the board source. Require measurement, approved life drift, updated model contract and another candidate replay before a substitution.

## Reproduce or evaluate returned schedules

Run python3 quote.py in a clean working copy to regenerate **blank** CSV templates. Keep supplier replies in a different directory. For a completed response use python3 quote.py 50 PATH_TO_RETURN.csv or replace 50 with 25. Preserve row order and original identity columns. Use ISO dates, integer quantities, USD unit costs and active lifecycle for material. Enter a one-unit total and zero loss for each LOT item. Enter the authorized evidence reference for the sourcing route, quote ID, reference date, expiry and allocated count. The owner line must carry a parallel owner quote. Missing prices, smaller allocations, expired quotes, short buys and identity changes are rejected. Independent purchase review must verify signed source documents, cost inclusions and stack approval. This tool has no ordering or messaging capability.

For the optional regulator rerun, create a fresh scratch directory and pass its absolute path to bash alternate.sh. Compare results/fullEnvelope.csv to the decompressed wide.csv.gz.

## Two-lot review

The two quantity templates are engineering cost estimates only. Generate the three independent supplier schedules with `python3 bench/procurement/lots.py` from E9. Keep signed responses outside the generated directory. Audit completed returns in A, B, pool order with `python3 bench/procurement/lots.py YYYY-MM-DD YYYY-MM-DD A.csv B.csv pool.csv`. Dates are the requested receipt dates. Require independent verification of signed source files, allocation keys and cash terms. Lot B must have its own allocation. The pooled option needs a named custodian, return terms and an allocation and shelf life covering the second build. Recheck stock, manufacturer aliases, lifecycle, moisture exposure, storage and substitutions before release of either lot.

The historical screen would spend about $5,458 across two separate starts of 25 versus $4,865 up front for a pooled buy. Both exceed the $4,800 annual allowance before 41 unresolved lines and services. The apparent $593 saving excludes carrying cost and excess risk. The [lifecycle worksheet](../../checks/46c/lifecycle.csv) identifies every line needing dated evidence. No funding is assumed. For a feedback substitution, retain the existing two-terminal package and pad geometry only after verifying 0805 and 0603 case and finish drawings, voltage, derating, accuracy, temperature drift, process and aging. Either resistor open, shorted, swapped or of incorrect value can upset regulation. Forbid factory power until the pair has passed inspection. No substitution enters the BOM here.

The lot checker resolves each signed_source_file under the returned schedule directory. It rejects missing, empty, self-referencing and out-of-directory sources and verifies exactly 64 hexadecimal SHA-256 digits against the actual bytes. This verifies file identity only. Independently confirm signatures, issuer, covered rows, date and reserved stock. A different owner split requires issuing the corresponding controlled schedules before applying these checks.

### Allocation control for E9.6

[Approved supplier identifiers](suppliers.csv) start empty. Purchasing controls this file separately from returns. Record the canonical uppercase supplier_id and one approved issuer spelling per row, with the same ID for all approved aliases of one supplier. Review changes independently. Preserve signed originals. Reject unlisted issuers and ambiguous aliases. Trim and compare issuer names without case. Allocation IDs must contain only ASCII letters, digits and \`_.:/-\`, begin with a letter or digit and contain no whitespace. Compare IDs without case. For a case-sensitive system, obtain unambiguous signed identifiers before counting separately.

Allocate each exact MPN or named service against one supplier and reservation. A signed document may cover many rows under that key. Renaming the file, changing case on its hash, or assigning the same bytes to a second key creates no new stock. Enter confirmed_qty equal to allocated on an independent line. For a single signed A/B split, repeat the identical allocation ID, quote ID, source digest and approved uppercase split_id. Enter each lot's allocated quantity equal to buy, including loss and excess. The two allocations must sum to the same confirmed_qty printed on both rows. The pooled alternative must have its own reservation and original. Inspect the signed split against the allocation before accepting the numerical result.

The [cost replay](../../checks/234/cost.txt) uses historical partial prices. All 169 lines per schedule remain unsigned. Quote the complete assembly, calibration, qualification and unit testing separately. Include expected scrap, rework, freight, tax and packaging. The comparison cannot establish a sale price until those inputs and dated stock are available.

## Return and cost check

Use approved_route equal to factory, owner or service. The requested route describes sourcing. Factory consignment still requires factory assembly. The only default owner part is U401. The [split report](splits.txt) includes SHA-256 of normalized artwork and aperture-flash pairs for both faces of each of seven choices. Each packet includes the matching A, B and pool schedules. Before an exception, purchasing keeps exceptions.json in this directory under separate control. Key it by each moved reference and include ref, approved_by, failure, failure_sha256, approval and approval_sha256. Give relative paths to the original factory inability to supply and explicit signed approval. Verify the authority and scope of those documents before selecting the packet. Use the same extra reference arguments after the return paths for quote.py, lots.py or cost.py.

For each approved issuer specify the controlled Ed25519 public_key path in suppliers.csv. Keep the trusted register and keys outside supplier control. Preserve the original bytes unchanged with a detached signature in the adjacent file with .sig appended. The verifier uses OpenSSL 3. If the supplier uses a different signature format, hold that return for independent authentication and an approved verification method. A verified signature authenticates only those bytes. Purchasing must independently reconcile the actual signed quantities, suffixes, reservation, authorized split, packaging, schedules, lead time and validity against the transcription. No supplier has supplied a verified reservation.

[Shortfalls by schedule](../../checks/82e/shortfalls.csv) show the requested quantity, historical pricing quantity, dated stock and arithmetic deficit, including tier overbuy. A blank indicates missing data. [Partial economics](../../checks/82e/economics.csv) includes four unqualified connector-number matches. No missing position is considered free. Confirm life cycle, PCN, storage, approved unit price and assembly route for every line. No alternate is approved.

Fill a separate copy of [cost-input.csv](cost-input.csv) in schedule order. From this directory run the following with actual ISO need dates and supplier originals.

    python3 cost.py DATE_A DATE_B A.csv B.csv pool.csv INPUT.csv

Quote A and B six months apart. Reconfirm before B. Include PCB, SMT, manual operations, programming, calibration, test, fixture, yield and rework services, freight, tax and duty in the 13 LOT charges. Material buy includes losses, MOQ and excess. Add incremental setup, packaging, carrying, disposal of excess and scrap only once. Enter total additional operator, owner and rework minutes as disjoint quantities, fully burdened hourly cost and expected good units. Exclude those minutes from service pricing. Document exclusions and explicit zeros in evidence. Keep original dated invoices or estimates. Compare each full cost per start and per sale against the lower of $96 per start and $100 per good unit under the 24-of-25 model. Reject incomplete inputs. A negative margin needs a funded economic revision before proceeding.
