# E9.11 · JLCPCB assembly plan for two runs of 25

**Use the [17 December authenticated supplier review](offers/README.md) for the current trial.** The tables and BOMs below preserve the 16 December comparison. The newer schedule restores four additional original MPNs and accounts for orderable quantity and assembly loss.

**Engineering hold · Public inventory screen on 16 December 2026.** The goal is a repeat order from JLCPCB with no customer shipment to the factory. Use JLCPCB stock, including purchased stock received in the private library, or JLCPCB Global Sourcing for every factory placement. Stock at a distributor is useful only if JLCPCB can obtain that exact part.

## Select one population

| Trial | Install after delivery | JLCPCB SMT | JLCPCB through-hole | Factory MPNs | Public stock covers net 50 | Need a sourcing check |
|---|---|---:|---:|---:|---:|---:|
| [Preferred BOM](one-owner/BOM-HOLD.csv) | U401 PA1616D | 356 | 10 | 155 | 144 | 11 |
| [Fallback BOM](two-owner/BOM-HOLD.csv) | U401 and C407 FMR0H104ZF | 356 | 9 | 154 | 144 | 10 |

The preferred BOM uses the [E9 placement list](../../../../qualification/E9/assembly/CPL.csv) for comparison. If JLCPCB declines the bottom through-hole supercapacitor, cannot ship it to the destination, or quotes an unacceptable process, record that disposition and use the fallback [placement list](two-owner/CPL-HOLD.csv) and [manual list](two-owner/manual-HOLD.csv) together. C407 still goes on every finished board. Inspect polarity, clearance and retention after installation. Both populations leave F1, J202, J203 and J701–J706 to JLCPCB. Obtain explicit dual-side SMT and through-hole assembly acceptance. Never turn the remaining shortages into owner tasks.

## Buying sequence

1. Open the [shortlist](lookup.csv) in the [JLCPCB sourcing portal](https://jlcpcb.com/user-center/smtPrivateLibrary/orderParts/?global=1). Check one complete lot and a pooled annual buy for each exact MPN. Omit C407 from the factory inquiry only for the fallback. The shortlist has 375 pieces per 25 boards or 350 in the fallback, before loss. F101 showed 34 pieces, so check the first lot separately. A blank code requires an exact factory match. A code with zero balance still needs procurement.
2. Prioritize the two LTC4367 controllers, the LM4030 A grade, both fuse values and the paired shunts. Preserve protection timing and grades. Check the original R1121 and R1404 alongside the listed resistor candidates. If an original wins, update the trial, code and validation record together. Retain manufacturer suffixes, including tape packaging. Check C127/C128 lands even when the exact MPN is accepted.
3. Refresh all [155 groups](routing.csv) against the actual factory match. Group by MPN across repeated BOM rows. For each 25-board run use 25 times the site count plus JLCPCB's stated losses. Sum the two independent requirements before applying minimums and purchase increments to a pooled buy. Confirm private inventory retention through run B, total cost, lead time, allocation and replenishment. A single 50-board loss allowance can understate the need.
4. Choose one supply route per MPN within a run. Avoid combining a partial public balance with a Global Sourcing balance for that run. Obtain an exact offer with quantity, minimum, packaging, fees, delivery and validity. Before placing PCBA, confirm receipt of sourced stock into the private library and reconcile the assigned quantities to the selected population. See [JLCPCB sourcing terms](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service). No consignment, owner-supplied factory parts or extra hand installations.
5. If neither JLCPCB route works, isolate just that circuit for another design iteration. Try the original or an equivalent supported suffix first. Recheck the complete affected circuit, mechanical fit, pooled demand and native outputs under the [engineering instructions](../PERSISTENT.md). Stop with a named blocker if support cannot be demonstrated. Do not silently change values or accept automatic substitutions.

## What changed

The [earlier trial](../README.md) had 14 distributor-dependent lines. The originals R110, R160 and R503 showed 121, 86 and 123 units respectively against 50 net each. Restoring those three removes three outside dependencies. The original R131/R136 shunts and R1205 stay in this trial because their proposed substitutes also need procurement. The five reversals leave 26 proposed MPN changes affecting 33 sites. The [original overlay](../overlay.json) contains the superseded changes at these six sites. Use the BOM for the chosen population before applying it.

The [catalog snapshot](catalog.csv) captures public balances from the baseline screen, the replacement review and targeted rechecks. It omits the unmatched CPF1206B590KE1 and FMR0H104ZF. Numbers exclude attrition and do not establish availability to this account. The 144 groups include proposed changes still awaiting validation. No supplier acceptance, reservation or release is implied.

Run `python3 plan.py` and `python3 test_plan.py` in this directory. Use `python3 plan.py --write` only to regenerate these comparison files. Reconcile later stock, quote and population changes explicitly. Maintain the sealed design, fabrication, stack, physical verification and human review gates. Regenerate native BOM, placements, owner instructions, paste, lot schedules and inspection records together before use. No order, supplier contact, file upload or payment is part of this trial.
