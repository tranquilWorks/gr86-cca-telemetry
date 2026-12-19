# E9.12 • Two builds of 25

**HOLD for a complete JLCPCB return.** The [17 December investigation](../../../reviews/B3-E9/3e4f6ba/jlc/offers/README.md) governs the sourcing proposal. Its authenticated displays apply to those suffixes, quantities and dates only. [Reconciliation by manufacturer number](reconciliation.csv) shows changes made after the electrical work. Use the new quantities with this revision. No supplier request, allocation or payment has been made.

| Population | Assembly records | Quote worksheets | Factory | Owner |
|---|---|---|---:|---|
| Preferred | [BOM](../assembly/BOM.csv) · [placements](../assembly/CPL.csv) · [through-hole](../assembly/manual.csv) | [Schedule](preferred/schedule-HOLD.csv) · [A](preferred/A-request-HOLD.csv) · [B](preferred/B-request-HOLD.csv) · [Pool](preferred/pool-request-HOLD.csv) | 366 | [U401](../assembly/owner.csv) |
| Only after documented C407 exception | [BOM](../assembly/fallback/BOM.csv) · [placements](../assembly/fallback/CPL.csv) · [through-hole](../assembly/fallback/manual.csv) | [Schedule](contingency/schedule-HOLD.csv) · [A](contingency/A-request-HOLD.csv) · [B](contingency/B-request-HOLD.csv) · [Pool](contingency/pool-request-HOLD.csv) | 365 | [U401 and C407](../assembly/fallback/owner.csv) |

Every finished unit has 367 fitted positions. Keep all 356 SMT placements and nine top through-hole headers with the factory. Include the USB shell operation in factory labor. C407 has its own rear manual operation. PA1616D is always installed by the owner. No third owner item, customer consignment, direct distributor buy for assembly or production touch-up plan is permitted. Keep the two packets separate. The paste films are common because neither owner option prints solder on these positions.

## Get a usable return

1. Start with [availability and risks](availability-HOLD.csv). Confirm exact manufacturer, full suffix, PCN and lifecycle, the reel and cut-tape presentation, moisture history, loss, lot/date restrictions, pack increment, MOQ, price validity and the receipt date for each batch. Recheck status at B. Compare library, preorder and Global Sourcing **through JLCPCB**. Obtain the matching warehouse code before producing portal files. Blank cells mean unknown. Distributor names and IDs are search keys for JLCPCB.
2. Use [the decision record](../checks/decisions.csv) and [historical alternatives](alternatives-HOLD.csv) to resolve discrepancies. A different maker, package, terminal, grade, shipping suffix or electrical value requires a separate engineering disposition. Keep the record of rejected options with the order review. Take a three-times-annual supply screen as a preference. Never sum JLC and external stock. The 18 December [public index](../tools/portal-index.csv) and [catalog leads](../tools/catalog-leads.csv) carry their own observation dates and limitations. The public listing 430450402 still needs identity confirmation against Molex 0430450402.
3. Request independent alternatives for A now, B six calendar months later, and a pooled component purchase supporting those two assemblies. For each line with known allowances, use the larger of the assembly minimum and fitted count plus loss per 25. Double that for the pool, apply the applicable order minimum, then round up to the actual pack increment. A and B each incur feeder loss. Verify storage, excess ownership, traceability, floor life, attrition, allocation and the second release date for the pooled option. Never add the pool to A+B.
4. Obtain the [placement contact comparison](../assembly/contact-landmarks.csv) against JLCPCB's actual library preview for every line on both faces. Check the same landmarks for the [contingency](../assembly/fallback/contact-landmarks.csv) if selected. Measure pin one and polarity by contact, even for a footprint with a symmetric outline. Keep the native origin and angles. Record any portal rotation conversion separately with a second review. Return the stack, compensation, TDR plan, stencil, through-hole sequence, reflow, shipping configuration, incoming test results and inspection photographs for review against [the hardware limits](../REVISION.md).

### First calls for purchasing review

| Part | Evidence and next decision |
|---|---|
| C127 and C128 | Keep TDK CGA6M1X7S1A336M200AC, C3833292. Net 50 per build, 100 annually. The 17 December preorder display showed a minimum of 17 and $55.79 for 100. Zero visible stock does not disqualify preorder. Confirm actual overage, manufacturer status and date, reflow recovery and the effective capacitance limits. No split pair. |
| C407 | JLCPCB Global showed a path for KEMET FMR0H104ZF, MOQ 5 and $230.37 for 50. Confirm the actual package, charge duty, hand solder process, rear support and shipment. An evidenced inability to source, assemble or ship the part can move this single site to the owner. Both populations must meet the same electrical, safety and inspection limits. |
| Missing library codes | Resolve L121, C407, R128, R151, R153, R155 and the common R511/R521 through Global. These are seven MPNs on eight positions. Match the ID, component image, tape, pin map and lot against the exact native parts. No dummy codes. |
| D101 | C7310058 needs confirmation of PowerDI5 **SMT**, moisture rating and approved drawing. A wave listing cannot authorize this process. Require hot and cold forward curves and reverse thermal stability. Do not put the display diode here. |
| Preserved components | Keep the original ten requested parts. In particular the displayed paths for L151, J1201, U1102 and R165 were library, Global, preorder and Global respectively. F101 had 32 immediately orderable on 17 December against 50 net. Require a replenishment commitment for both 885 fuses and confirm the stencil. |

## Financial test

The [totals](totals-HOLD.json) leave landed cost blank. [Priority by displayed spend](ranked-exposure-HOLD.csv) starts with the two LTC4367 controllers and U151. Reprice these exact parts early. The [exposure count](coverage-HOLD.json) records 159 factory groups with at least one supply or confirmation issue. Three additional groups still need written confirmation.

| Preferred, per 50 starts | Groups | USD |
|---|---:|---:|
| 17 December, displayed pooled prices at the matching quantities | 15 | 1,646.36 |
| Additional 9 December tiers, historical sensitivity only | 87 | 3,223.9086 |
| Still missing | 60 factory, PA1616D, 13 services | unknown |

That mixed-date scenario alone is $97.41 per start. At $150 retail, 48 sales, an illustrative 30% gross margin and a $5 reserve per sale leave $96 per start for **all** costs. The scenario already exceeds that allowance by $70.27 across 50 starts before the omissions. The earlier $100–150 target needs a complete fresh cost review. See [preferred economics](preferred/economics-HOLD.csv) and [exception economics](contingency/economics-HOLD.csv). Moving C407 moves its cost and labor to the owner. It cannot be booked as savings. Include two setup charges, boards, assembly, fixtures, calibration, programming, test, owner labor, yield, freight, duty, tax and agreed product scope. Reconcile any bundled service exactly once.

## Checking a return offline

Keep original signed documents and detached Ed25519 `.sig` files beside the returned records. Keep a separate trusted directory for the public keys, `suppliers.csv` with columns `supplier_id,approved_issuer,public_key` and one approved `purchase-calendar.csv` row with `approved_by,date_A,date_B,A_sha256,B_sha256,pool_sha256`. B is A plus six calendar months with an end-of-month clamp. Preserve the exact reviewed UTF-8 bytes. The [registry, calendar and digest rules](../../E9/bench/procurement/lots.py) and [signature verification](../../E9/bench/signature.py) carry over. The E9.12 line list comes from this directory.

* Copy the selected request worksheets to external `A.csv`, `B.csv` and `pool.csv`. Keep the 163 component rows and 13 service rows in order. Complete return fields from `issuer` onward. Preserve HOLD. Record amounts in USD and elapsed calendar days to receipt, including weekends, handling and transit. Reconcile quoted business days before entry.
* Keep distinct signed sources and reservations for the pool. A common A/B reservation requires a reviewed split, the same quote, channel, warehouse code, confirmed total, original bytes and split ID, with disjoint quantities summing to the confirmation. Keep all repeated uses of an allocation ID traceable to the same supplier document. Verify actual line coverage manually against that document.
* For the exception add `C407_sha256` to the calendar and one reviewed `C407.csv` with `ref,mpn,reason,approved_by,failure,failure_sha256,approval,approval_sha256`. The reason is `supply`, `assembly` or `shipment`. Require distinct underlying failure and approval files, a named reviewer and retained evidence of the installation and inspection.

From the E912 directory, use the controlled local paths and ISO receipt date. Append `--contingency` only for the approved exception.

~~~bash
python3 -B tools/receipts.py "$RETURNS" "$CONTROL" "$DATE_A"
~~~

The [checker](../tools/receipts.py) verifies terms, identity and provenance fields. It cannot verify the meaning of a signed document, decide if the supplier will sign, assign keys or grant an order release. Missing evidence keeps the lot on hold. [Synthetic examples](../tools/test_sourcing.py) use disposable keys and have no purchasing authority.
