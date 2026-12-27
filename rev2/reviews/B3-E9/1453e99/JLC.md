# One private pilot quote

## Check access first

Kian approved sharing **only** the checked E922 Gerber and drill ZIP, factory BOM and placement file with JLCPCB for a private quote on two assembled boards. Compare five assembled if materially useful. Use the smallest supported bare quantity and distinguish it from assembly quantity. This permission applies to this task only. Keep all previous releases on HOLD.

Use an authorized local interactive session. Only preview the quote or save one new unpaid quote draft in Kian's account if necessary. Keep existing orders, settings and cart items untouched. No other uploads, human inquiries, fee-bearing services, parts purchases, reservations, preorders, checkout, submission of orders, production/placement approvals, hardware operations or vehicle tests. Do not send design sources, firmware, review archives or logs. No authentication bypasses. Keep credentials, private links, quote identifiers, screenshots and raw account data outside Git. If the workflow requires a commitment, stop before it.

## Price the design before committing copper

Minimize total cash for two working assemblies and manual procurement. Keep recurring cost in view at 25 twice yearly, roughly $100–150 complete if feasible. Use local/public estimates for 25. A necessary premium is acceptable with a specific reason. Compare pickup/setup, excess, assembly, bare boards, C407 or equivalent secondary work and separate owner U401. Report shipping, tax and unknowns separately. No fictitious savings from impossible quantities.

Six E921 pilot shortage MPNs also occur on R2B, R2C and R2D. Check these first if retained. The codes are search leads only.

| Purpose / E921 refs | MPN | JLC |
|---|---|---|
| Protection U101/U1103 | LTC4367HMS8#TRPBF | C688371 |
| USB U1201/U1202 | TLV3012BIDBVR | C20345924 |
| R165/R184 | CRM2512-FX-4R70ELF | C1694255 |
| RS-485 U1102 | THVD2410DR | C1849398 |
| R503 | RT0603BRD0736K5L | C861352 |
| USB J1201 | USB4105-GF-A | C3020560 |

Check L121's disabled purchase, F1101's process, U151 stock, C1404/5 manufacturer identity, GPS availability and connector suffixes. Reuse `E921/order/keys-HOLD.csv` as lookup leads. Prioritize JLC in-stock machine placement and consolidate MPNs. Compare [Global](https://jlcpcb.com/features/global-sourcing-parts) and preorder price/lead time for actual shortages. Prefer a validated in-stock design substitution over a separate parts order. A Global listing does not fill a placement. Parts requiring a purchase and warehouse receipt are outstanding. Never combine incompatible inventory routes.

## Quick local check

Use the candidate's exact maker and MPN fields and JLC codes as text. From repository root with `BOM`, `CPL` and `POP` set to generated files, `POP` follows `E921/inspection/population-HOLD.csv`. During selection omit the two optional placement arguments until exports exist.

```bash
umask 077
kit=rev2/reviews/B3-E9
work=$(mktemp -d)
python3 -B "$kit/1453e99/pick.py" "$BOM" --out "$work/parts"
python3 -B "$kit/1eaaa67/tools/jlc_refresh.py" --live --intake "$work/parts/intake.csv" --out "$work/read"
```

Exit 2 on refresh means incomplete public coverage. Keep any captures and use the live JLC workflow to resolve unknowns. Do not retry a restricted session in a loop. If a public CSV exists, run the following with fresh output paths.

```bash
python3 -B "$kit/1453e99/pick.py" "$BOM" --cpl "$CPL" --population "$POP" --qty 2 --public "$work/read/public.csv" --out "$work/pilot"
```

This local screen checks membership, owner assignment, identities, numeric placement fields and approximate purchasing quantities. It reuses E921 price assumptions. It cannot validate physical placement, authentication, real stock or landed price. Read the ranked CSV locally and review exceptions only.

## Finish in JLCPCB

1. Generate fresh files from one clean candidate. Inspect the ZIP allowlist, outline, stack, drills and both assembly faces. Hash the exact upload files against the tested Git revision. Keep U401 off the factory BOM/CPL and account for every other fitted site. Validate the [assembly service](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) and exact process.
2. Use [the quote workflow](https://jlcpcb.com/help/article/how-do-i-place-a-pcba-order%20). Check recognized dimensions, layers, actual stack and options. Process BOM and CPL. Compare the **selected** manufacturer, MPN, C-code, count and process against every designator. Inspect the rendered position, side, pin 1, polarity, orientation and connector mating edge. Resolve [unmatched, unselected and short lines](https://jlcpcb.com/help/article/component-matching-guidelines-for-pcba-orders). No auto-substitutions or silent skips. Repair source, rerun impacted checks and regenerate the affected checked files before re-quoting. Invalidate any earlier draft whose files changed.
3. Report **QUOTE VERIFIED** only with a retrievable live quote for exactly two, every factory site accounted for and selected, zero mismatches, shortages or unresolved process exceptions, checked placement preview, exact file hashes, timestamp, currency and itemized price. Save private proof locally. Give Kian the private draft location directly. State owner work, exclusions, availability limits and whether a later factory review remains. This establishes an unpaid quote only.
4. Otherwise report **QUOTE BLOCKED** with the actual completed step, exact remaining references, reason, cheapest supported fix and checked upload bundle. Separately give an engineering recommendation for bench prototypes, pending measurements, and any unresolved design risks. Never represent a calculator subtotal as a verified quote. No production release.
