# GR86 Rev 2 · E9.21 standing assignment

**Deliver the lowest practical cost, fully functional, factory-buildable first article for Kian’s GR86.** Make one candidate that can actually be quoted, assembled, tested and supported for two 25-board lots six months apart. The logger records a complete track session without a phone, observes the car passively, shows fresh data to RaceChrono and the optional dash and makes losses visible. Use [PRODUCT.md](PRODUCT.md) for each facility, connector, printed sheet, operating mode and recovery obligation.

Own implementation, sourcing, challenge review and retest through the remaining work. Kian need not feed you a new audit after each push. Optimize the actual landed cost and repeat availability. Aim for $100–150 per complete unit. A technically necessary premium is acceptable. Show the incremental $/board, the cheaper option rejected, what failed and the residual risk. Never trade a required capability, critical margin or assembly constraint for a lower headline price.

## Start or resume

1. Read applicable repository instructions. Fetch, check upstream and local changes. Work in a clean worktree on `design/asc-r2d-e921-self-audit` descended from `1eaaa67cd644b84a7d65050fec17459eff42790c`. Preserve unrelated work, E920 and earlier qualification trees. Build the selected revision under `rev2/qualification/E921`. Integrate compatible dash sources on this branch. Preserve the original feature control.
2. Read [PROGRESS.md](PROGRESS.md), verify the actual state and resume the highest-impact open item. At first start, run the pricing command below, start the read-only refresh and replay controls in parallel. See [PROCUREMENT.md](PROCUREMENT.md) and [AUDIT.md](AUDIT.md). Load relevant sections of [INDEPENDENT.md](INDEPENDENT.md) and [ELECTRICAL.md](ELECTRICAL.md) on demand. Initial setup from the repository root uses private scratch outside Git.

```bash
umask 077
kit="$PWD/rev2/reviews/B3-E9/1eaaa67"
work="$(mktemp -d "${TMPDIR:-/tmp}/gr86-e921.XXXXXXXX")"
printf 'Local run directory %s\n' "$work"
python3 -B "$kit/tools/sourcing.py" --baseline --out "$work/base"
```

Use persistent private storage on the local machine for long runs, receipts and resumable caches. Keep credentials, account identifiers, supplier captures and raw private evidence outside Git and prompts.

## Work the order blockers

- **Supply and price first.** Reconcile existing JLCPCB orders or drafts, public parts, private inventory, preorder and Global Sourcing against the exact fitted BOM and both lot quantities. Identify parts that veto the build before investing in layout. Price realistic alternatives now. Reprice after every selection or population change. Keep U401 PA1616D as the sole owner-installed part.
- **Make the circuit decision.** Start with the U801 power path, U1401 startup, shared inlet, U152 reverse transfer and U806 isolation. Identify which bound actually fails and select the simplest available remedy with verified margins. If a physical unknown determines the result, specify the minimal discriminating measurement and continue everything else. Avoid speculative reroutes.
- **Fix proven defects immediately in parallel.** Read-side media EIO, stale dash status, three-mode integration and A03/A08/I05 false acceptance are actionable without hardware. Preserve the adverse cases. Freeze corrected expectations, test real entry points and rebuild actual images.
- **Converge on one issue.** Propagate selected changes through schematics, layout, firmware, installed values, harness, sourcing, fixture, assembly files and release documentation. One writer owns CAD. Re-extract, test and challenge the integrated product. Report how each change reduces an order blocker, cost, or functional risk.

## Spend local compute, conserve context

- Inspect available cores, RAM, disk, compilers, KiCad, simulators and `nvidia-smi` first. Saturate available local capacity with useful independent jobs within host limits. Use parallel native code, batched numerical checks, local SQL/CSV joins, compiled regression and deterministic sweeps. Use the available A100 or other local CUDA hardware when it shortens the decision, e.g. the existing `experiments/overlap_draw.py --cuda` path. Verify boundary cases against independent CPU results. Use one GPU queue per device, isolate outputs and cap nested threads. Keep provider requests serial. Respect existing model and host settings.
- Cache by content hashes of relevant inputs, toolchain, source, model, parameters, tolerances and seed. Invalidate downstream consumers on change. Never reuse stale quotes or a cached verdict for a final independent rebuild. Extract full logs to local files. Feed the model a short ranked delta, a failing command, the smallest witness, signed margin and next decision. Read narrow file ranges by path. Avoid repeated tree dumps, context-heavy reviews, transcripts and large generated tables.
- A sweep must be able to change a decision. After two attempts that leave the same mechanism unresolved, switch method, part or topology, or isolate the needed evidence. Stop grid expansion when uncertainty dominates. Preserve one passing control and the smallest failure. Do useful work while a job runs. Do not optimize utilization by generating irrelevant work.

## Repeat until the next real authorization boundary

After each meaningful change, run affected checks and a fresh independent challenge, triage the short failure list, repair causes, then rerun affected dependents. Do not end at a plan, an experiment, a push or a green unit suite. Keep [PROGRESS.md](PROGRESS.md) brief and current. Commit coherent milestones and normal-push this branch only. Verify remote identity. Reconcile concurrent work without overwriting it.

Finish with a costed, reproducible package and the separate verdicts in [AUDIT.md](AUDIT.md), or exhaust the actionable work and give Kian one consolidated request for the minimum exact access, measurements, supplier terms or product decisions still needed. State what each answer changes. Never wait indefinitely on unchanged inputs. Never weaken a gate, convert unknowns to passes or grant yourself release authority. No merge to main, force push, external file upload, contacting suppliers, cart changes, purchasing, fabrication, hardware operation or vehicle tests.
