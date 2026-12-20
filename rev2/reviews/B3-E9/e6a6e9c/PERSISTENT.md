# GR86 E9.17 · Implement the power redesign

**Work and push only on `design/asc-r2d-e917-power-redesign`. Keep both 25-board lots on HOLD.** The latest [E9.16 evidence][source] strengthens the case for changing U121. The issued circuit limits current in 187 of 566 complete switching periods in a simulated 14 V write. Accepting a crank interruption leaves this normal-service defect open.

Use this file as the active entry point. Read [the independent review](INDEPENDENT.md) and apply the complete [original E9.17 engineering assignment](../8d9e71d/PERSISTENT.md). This update specifies which input to use, where to write and which new cases must pass. Preserve both historical reviews, their scripts, all sealed qualification inputs and the manufacturing archive. No supplier contact, uploads to vendors, orders, reservations, hardware operation, vehicle use, release, merge into main or force push.

## Start once

1. Verify the remote, parentage and working tree. Use a clean checkout of the handoff commit or its verified E9.17 descendant. Preserve unrelated work. Read `AGENTS.md`, the repository execution guidance and any checkpoint. Aim for 45 minutes with a hard stop at 60 including push. Record the start, deadline, exact revisions, ownership, evidence and next action in **this directory's** `PROGRESS.md`. Keep the same deadline on resume. Reserve the last ten minutes for verification and publication.
2. Use the original preflight on the E9.17 checkout once. The [two-input check](check_inputs.sh) below also verifies the sibling branch by its Git objects. The original checker must produce its documented late-outage failure against the old E9.16 tree. The newer E9.16 evidence belongs in a separate detached worktree. Never merge it into the pinned baseline, overwrite the old E916 directory, or edit an expected hash to get a pass.
3. Run the following from the E9.17 root. Use an existing clean detached checkout at the exact source SHA if already prepared. A shallow checkout needs history through the common parent `8d9e71d`. For translated mirrors use the [existing provenance procedure](../../../qualification/E916/VERIFICATION.md) and explicitly verify both upstream trees before relying on them.

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
src=e6a6e9c6355325e79b450f044093fbc212917817
here="$PWD/rev2/reviews/B3-E9/e6a6e9c"
git fetch --no-tags origin design/asc-r2d-e917-power-redesign design/asc-r2d-e916-power-decision
bash "$here/check_inputs.sh"
scratch=$(mktemp -d)
evidence="$scratch/e916"
git worktree add --detach "$evidence" "$src"
test "$(git -C "$evidence" rev-parse HEAD)" = "$src"
(cd "$evidence/rev2/qualification/E916" && sha256sum --quiet -c SHA256SUMS)
printf 'Read the updated evidence from %s\n' "$evidence"
~~~

The [updated results][source], [new switching cases][power], [recovery checks][sequence] and [sourcing leads][factory] are all at `e6a6e9c`. The old relative paths on the E9.17 branch still show `8d9e71d`. Use the detached checkout to port only relevant logic and tests into `rev2/qualification/E917/`. Keep E9.17 runnable from a fresh clone without that temporary directory. Remove only your own clean detached worktree after use. Keep the evidence branch untouched.

The update's verifier and both historical reproductions were already run during review. The [updated reproducer](GR86_E916_Checks_e6a6e9c.py) runs from the **detached E9.16 root** with `python3 -B "$here/GR86_E916_Checks_e6a6e9c.py" --fixtures`. If repeated, require exit 1 and all three specific FINDING messages for current limiting, out-of-window records and a retry after partial nonblank reads. A traceback or generic error is a setup failure. Prioritize tests against new E9.17 code. Skip another passive sweep.

## Deliver an editable circuit first

Keep one owner for the shared KiCad hierarchy. In parallel address inspection tests and sourcing where possible. Use the detailed limits in [the original brief](../8d9e71d/PERSISTENT.md). For each failing design case, change the circuit or reject the candidate on evidence, then rerun the affected check. Keep a clear distinction between calculated, simulated, verified on hardware and unknown. Stop iterating on any item that truly requires external evidence and continue the other work.

| Work | Required evidence before claiming design closure |
|---|---|
| U121 and input protection | Native E9.17 KiCad sheets and parts for the replacement circuit. Evaluate LM76002QRNPRQ1 first with the correct lands, protection, bias, control and magnetics. Resolve mode and light-load accuracy, PGOOD, prebias, startup, service, steps and recovery. Check the 36 V operating and 40 V absolute limits of U123 separately from the buck rating. Show signed margins at all four nodes, 4.9005–5.0995 V in regulation, 930 mA inclusive of uncertainty and concurrent charging, F101 RMS and pulse duty, and 60 °C thermal operation. |
| Feedback | Document the applicability of the inherited 13 mV FB ripple rule to the replacement topology. Preserve the old criterion pending independent disposition. Justify CFF from loop response, capacitance, ESR, transient limits and margin. Do not add ripple solely to meet the old number. |
| U153 and C206 | Implement default-off RUN qualification with no backfeed. Check cutoff within 50 µs, decay to 0.30 V by 4.2 ms, no rebound, switch energy, partial charge and rapid restart. Separate fitted tolerances from oversized stresses. Prove the current limits below. |
| U401 backup | Implement a supportable C407 charging and retention solution. Check the Eaton PHV and controlled 3.6 V proposal against the actual pin limits, charge current, leakage, 300 s empty charge followed by 1,800 s retention, aging, fit, antenna clearance and factory assembly. A new part number alone cannot close this. |

### Exercise U151 under load

Replace the flat 3.36 V assumption during traffic with a justified dynamic model or recorded waveform. Include a settled 1 mV rise over 1 ms and 544, 680 and 816 µF cases as sensitivity controls. The simple RC check predicts 0.542, 0.672 and 0.796 mA respectively. These values describe the test stimulus. They do not establish actual board failures.

Check simultaneous rail, R158 branch and capacitor voltage, signed current, SD activity and timing. Separate time-dependent leakage and incremental charging. Show 20 ms continuous dwell before first write and no later excursion through reconnect, retry, temperature and tolerance corners. Bound bandwidth and uncertainty. Apply the 5 mA branch and 0.5 mA residual charging limits throughout traffic. Reconcile the 990 Ω inspection bound and the 997.5 Ω model. At 3.46 V and 990 Ω, three separate 0.5 mA allowances for leakage, charging and measurement leave just 5.05 µA. The 65.65 µA case assumes 439.4 µA leakage plus other draw. Keep the physical verification open.

## Close both validation defects

Preserve the newer F1, UART, raw SD prefix, first-read, single-use claim and shutdown checks. Write E9.17 tests with valid synthetic inputs that follow the real decoder, operator CLI, archive, representative A01 and routine paths. Retain valid controls and assert the precise reason for each refusal. Exercise each case separately before combining them. Keep automatic release disabled.

- **Attribution.** Keep the valid and impossible UTC windows from the original assignment. Carry the late-outage rejection through the standalone checker, archive and integrated workflow. If the evidence only establishes missing coverage, report attribution as unresolved. Map all session records, including first and last local times, with clock drift, alignment, PPS and boundary uncertainty into the correct powered and reset-permitted boot interval. Challenge a prior boot CAN record at 3,155,000 µs mapping to 3.346 s in the following reset, and a restored CAN record at 60,000,000 µs mapping to 64.096 s in a 40 s acquisition. Both must fail even with valid chained checksums and regenerated manifests. Exercise records at valid boundaries. Require real F1-relative recovery of BLE and durable logging within five seconds including retry and uncertainty. Keep a truthful gap.
- **Programming.** A first dump one byte short with a nonblank first byte and matching capture hash must preserve the original observation, invalidate the request and hold the pair before any write. Test each target, missing or incomplete data, oversized files and replacement with all-erased bytes. Ensure retries, swapped files and fresh records for the same unresolved unit cannot bypass quarantine. A legitimate reacquisition requires independent disposition and a fresh request. Verify the clean path, both target claims, readback, shutdown order and final archive. Keep physical probe enforcement unproven until commissioned.

## Manufacturing and publication

Resolve supplier-supported stack and tolerances before final routing. Retain the six-layer copper, USB, mask, via, registration, latch, connector and test-access checks in the original brief. Continue schematic, footprint, placement and keepout work while supplier evidence is missing. Reconcile all MPN changes against both 25-unit builds. Keep C407 catalog leads distinct from approval and the R155 W grade distinct from the issued Y grade. Require JLCPCB inventory or accepted Global sourcing and factory fitting for everything except PA1616D. Track actual stock, loss, pack sizes, assembly, lifecycle and landed cost separately.

Put new outputs under `rev2/qualification/E917/`. Include the editable design, readable schematic export, netlist, part and footprint delta, affected ERC, PCB and parity results, simulations, negative controls, provenance and reproducible commands. Inspect the actual export. Identify any unrouted connections and unresolved assumptions. Never reissue old fabrication data under a new revision.

Write **this directory's** `RESULTS.md`, checkpoint and update [CURRENT.md](../../CURRENT.md) with working links and HOLD. Include remaining design, supplier, human and bench gates with closure criteria. Publish verified partial progress if time expires. Check scope, commit intended files, push normally to `design/asc-r2d-e917-power-redesign` and verify the remote SHA and result files. Report the exact commit, circuit changes, test outcomes and remaining blockers. If another commit lands, preserve and reconcile it without force.

[source]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/reviews/B3-E9/f4c8288/RESULTS.md
[power]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/power/charge/README.md
[sequence]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/operator/SEQUENCE.md
[factory]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/manufacturing/README.md
