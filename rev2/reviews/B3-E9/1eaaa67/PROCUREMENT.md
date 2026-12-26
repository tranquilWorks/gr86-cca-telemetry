# Make the exact board orderable

**Two real setups of 25, six months apart.** Compare independent purchases with a single pooled buy serving both setups. Also identify the least-cost viable route per exact part if the factory allows mixed strategies between parts. Keep the prototype quote separate. Preserve factory placement of every fitted component except owner-installed U401 PA1616D. Include U401 in complete cost. Include C407 as factory secondary assembly. Resolve THT, connectors and exceptional processes explicitly. No hand-solder escape or unapproved consignment.

## First pricing pass

Use `kit` and `work` from [PERSISTENT.md](PERSISTENT.md). Run from the repository root with Python 3.11+ and assertions on. Start this public check while local tests run. Respect provider terms and rate limits.

```bash
python3 -B "$kit/tools/sourcing.py" --live --out "$work/live" --previous "$work/base"
```

The script reads anonymous part-detail pages serially and stops fetching on access or rate restrictions. It never submits a BOM or signs in. Exit 2 means incomplete public coverage or pricing. Inspect `captures/coverage.csv` for missing or changed identities. Even complete price coverage leaves order status on HOLD. Use `results/queue.csv` for every MPN, reference, C-number, Global search lead, risk, scenario quantity and cost. `report.csv` records all options and exclusions, `choices.csv` gives comparable conditional offers and `summary.json` records input hashes. Avoid copying whole tables into context.

If saved public pages are available, use `jlc_refresh.py --pages DIR --observed YYYY-MM-DD --intake FILE --out NEW` for original `short-C<number>.html` captures, then `sourcing.py --public NEW/public.csv`. Preserve actual acquisition dates. Do not relabel baseline as current. Refresh when selection changes, terms expire or the final decision approaches. Reuse within validity. If no live page was readable, use the resulting `empty-public.csv` with private quotes. Keep access failures separate from supply failures.

## Read the actual order and Global catalog

1. Look for an existing authorized JLCPCB session or dated order, inventory, quote and Global exports. Read only the relevant project's existing orders and drafts. Match identity, revision, package hashes, region, currency, build count, stack, finishes, assembly faces, DFM exceptions, CPL rotations, substitutions, skipped placements, inventory and outstanding quantities. An old order can inform history only. Preserve the exact status of each mismatch. No cart edits, submission, uploads, purchasing or supplier messages.
2. Use [Parts Manager → Order Parts → Global Sourcing Parts](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service) in the authorized session, or use actual saved listings. Automate read-only extraction where supported, cache per maker/MPN/source/quantity/date and feed local joins. Search every unresolved, expensive or risky line first, then reconcile every fitted line. Compare available JLC stock, private inventory, [preorder](https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions) and Global offers at the real quantity. Check exact OEM, suffix, case, tape, termination, orientation, lifecycle, assembly process, warehouse arrival, review, lead and fees. Distributor SKUs and direct distributor prices are useful leads only until JLC confirms that route.
3. Do not mix Global and regular balances for one part in one build. Account for [Global terms](https://jlcpcb.com/help/article/global-sourcing-parts-order-terms-conditions), short shipments, consuming stock once, storage and retrievability at month six, expiry and attrition at both setups. Record actual permitted routes, MOQ, pack multiples, price breaks, setup minima, usable allocation and shortage after loss. Test whether buying up to the next break reduces total spend. Never assume a future replenishment.
4. Use a private copy of `results/quotes-template.csv`. Normalize each exact dated option as `JLC_INVENTORY`, `JLC_PREORDER`, `JLC_GLOBAL` or `ALTERNATE`. See `tools/procurement.py --help` for fields. Keep separate scenario rows if allocations differ. Populate observed values even for incomplete offers. Leave missing evidence blank. Log unknowns, original SKU, timestamp, route costs and the source privately. Guard against duplicate SKUs, stale prices, altered evidence and double counting. No synthetic approval flags.
5. Rerun locally with the matching BOM and offers. Example for the baseline after public capture and private normalization follows.

```bash
python3 -B "$kit/tools/sourcing.py" --public "$work/live/captures/public.csv" \
  --quotes "$work/offers.csv" --out "$work/quoted" --previous "$work/base"
```

On every E921 run pass `--factory rev2/qualification/E921/factory --intake "$matching_intake"` with regenerated lots and search identities. Use `--live` in place of `--public FILE` for a new capture. Do not import stale options for deleted parts. Validate dated receipt files and allocations with the existing factory checker, `factory/catalogue.py --quote FILE --evidence DIR` from E920 for the original response schema, and its updated E921 equivalent for the candidate. The triage template differs from the formal factory response. Neither calculator authenticates a supplier.

If private access or an exact draft is absent, complete all public work, generate a local quote-ready bundle and isolate the missing export or authorization by affected lines. Do not ask for passwords. Do not contact JLC. A missing live acceptance is a supplier hold, not a reason to keep spinning.

## Change the design where it matters

The December 26 E920 snapshot contains 217 MPNs and 450 placements. Public quantities suggest 61 zero balances, 76 short for A, 79 short pooled and 81 short across two separate buys. Historical component estimates are $12,833.36 separate and $11,039.45 pooled, a possible $1,793.91 difference before other costs. Neither is a quote. Start with L121 disabled for purchase, C1404/C1405 OEM trace, C177/F1101/D101 machine placement, D122 reel identity, nine unconfirmed CAD codes, connector plating and C407.

Resistors account for about $100.03 per board pooled, RNCF about $51.25 and eight RNCF0603TKW10K0 alone $24.57. Classify by actual circuit sensitivity. Re-evaluate R203 and R1407 individually. Price common JLC alternatives using tolerance, tempco, voltage coefficient, pulse, noise, drift, matching, calibration, geometry and corner margins. Removing the entire RNCF cost would still leave about $169.54. Compare economical input monitoring and analog architectures. Do not silently depopulate functionality or replace every precision part alike.

For each candidate record total cash and unit cost for each lot and pooled, including bare PCB, assembly, extended and setup fees, secondary work, stencil, inspection, programming, test, storage, excess, U401, freight, duty and tax. Show accessories and harness separately and quote currency/date. Unknown costs stay unknown with priced subtotals visible. Track order blockers by impacted board count and days, then savings and risk. Recheck exact options before presenting the owner decision.
