# Local review loop

Use `kit` and `work` from [PERSISTENT.md](PERSISTENT.md) in the repository root. Linux, Python 3.11+, GNU C++17 with UBSan, OpenSSL and KiCad CLI 10 are needed for replays. Use the pinned engineering toolchain in `rev2/qualification/E920/VERIFICATION.md` for full builds. Use new private output paths for each run. Run the controls once per changed baseline, environment or probe.

```bash
python3 -B -m unittest discover -s "$kit/tools" -p 'test_*.py'
git fetch origin feature/e920-standalone-dash-link
git worktree add --detach "$work/feature" ea14c508dd44d042ea2622d2eb12616e29f0beec
python3 -B "$kit/tools/cycle.py" baseline --feature "$work/feature" --out "$work/original"
```

The seven historical probes reproduce good controls **and known failures**. A zero exit proves reproduction only. Their original inputs, outputs and manifest are in `replay/`. The standalone feature succeeds on its own older sources. Overlaying it on issue 257 fails even with the temporary digest change. Retain the source boundary check. Reconcile interfaces and build identities. Never deploy a bench sender as the logger. The original I05 probe targets functions. Also exercise the full candidate CLI in an isolated, synthetic station.

## Fix, challenge, repeat

1. Define expected behavior from the protected function, its limits and independent evidence before changing the implementation. Turn every confirmed defect into an adverse case with the correct expectation and a healthy control. First reproduce on the bad input. Test through the actual software or manufacturing entry point on the corrected candidate. A rejection for the wrong reason is a failure.
2. Use a fresh reviewer pass with the requirement, candidate inputs and raw measurements or model outputs, without the author's verdict. Try to falsify the current result using an independent calculation, fault injection or data reader. Challenge worst timing, sign, tolerances, uncertainty, simultaneous loads, missing evidence and recovery. Shrink a new failure, preserve it in the regressions and repair the cause. Do not count two runs of the same code as independent engineering review.
3. Prioritize failures affecting orderability or the trip. Reuse existing E920 verifiers and candidate build products. Keep production checks independent of data generators. Where one run covers multiple topics, compute once, bind results to the same inputs and read those results per topic. Keep release evidence small and sanitized. Do not build another framework or spend a milestone generating checklists.
4. Run only impacted checks during iteration. For final review use two clean full runs on the same committed revision with fresh scratch, recompute independently and compare required deliverables. A changed design, price, receipt, tool or stack invalidates affected conclusions. Preserve old failures and evidence.

## Run candidate checks

The harness verifies clean Git state, baseline ancestry, frozen E920 tree and replay manifest. `native` reruns KiCad ERC, DRC, zone refill, parity, net connectivity, position readback, factory BOM and both lot counts on the candidate. Preserve the E920 file layout or update readers with regression coverage. Independently audit inherited ignores, physical constraints, all drawings and actual manufacturing output. A native pass alone is insufficient.

The remaining topics in `tools/cycle.py` are an interface for the **local agent to connect while implementing E921**. There is no E921 design at handoff. Use one tracked `rev2/qualification/E921/audit.py` dispatcher reading `GR86_GATE`, or `audit/<gate>.py` where already convenient. Reuse real product checks. Missing checks return ERROR. Do not hard-code results. Run from E921, write temporary data only under `GR86_WORK`, honor `GR86_THREADS`, and write the computed JSON result to `GR86_RECEIPT`. Source `head` from `GR86_HEAD`. Use exit 0 for a valid result, including an explicit failure. A crashed check remains ERROR. The runner limits parallel jobs by available CPU and memory. Use `--jobs 1` for shared resources or while debugging.

| Result fields | Meaning |
|---|---|
| `gate, head, status, finding, next` | Exact topic and commit, PASS / FAIL / BLOCKED / CONDITIONAL, concise observation and the next action. Never report missing supplier or hardware evidence as PASS. |
| `cases, adverse, challenge` | For PASS, actual positive and adverse counts above zero and the strongest independent challenge. |
| `margin, unit` | For PASS, finite worst signed margin after uncertainty and units. Require positive slack where specified. For exact comparisons use allowed minus observed discrepancies. Preserve actual bounds in the underlying check. |
| `evidence` | For PASS, nonempty mapping of tracked paths relative to E921 to SHA-256 of reproducible, nonempty, sanitized evidence. Check actual private source records locally. A hash validates identity only. |

```bash
python3 -B "$kit/tools/cycle.py" audit --only native market cost --out "$work/targeted"
python3 -B "$kit/tools/cycle.py" audit --out "$work/full1"
python3 -B "$kit/tools/cycle.py" audit --previous "$work/full1" --out "$work/full2"
```

Read `NEXT.md` after each pass. Inspect only relevant log slices. `checkpoint.json` records partial results. Resume incomplete topics with `--only`. `summary.json` identifies the revision, exact scope, statuses and repeat comparison. Exit 2 means unresolved results or a repeat difference. A subset never establishes completeness. Two full passes must match evidence, counts and margins. Resolve mismatches and repeat after correction. A matching summary still requires review of actual new outputs, coverage and provenance.

## Handoff to the owner

- **Engineering** — selected native CAD and firmware, verified design margins, unresolved parameters, build identities, tested commands and independent counterexamples. Check CAN silence, full ignition-to-trip-to-recovery behavior, display modes and concurrent failure cases. Show separately what passed offline and what needs a fixture or first article.
- **Orderability** — check the actual read-back Gerbers, drill, stack, copper, stencil, assembly drawings, BOM, CPL, polarity, dry lands, J1201 stakes, mechanical fit, matched source acceptance and dated costs. Include programming, test, harness, operator, service and first-article packages, manifest and supplier questions. Mark unapproved outputs HOLD. Identify the smallest feasible next prototype if one is required for evidence.
- **Release** — report specific blockers separately for supplier acceptance, owner first-article decision, physical gates and production lots A/B. Hardware-only tests remain pending until real evidence exists. No repeat, quote or software pass authorizes an order or changes the release HOLD. When all possible work is done, present the recommended decision and one combined owner request. Resume only affected work when new evidence arrives.
