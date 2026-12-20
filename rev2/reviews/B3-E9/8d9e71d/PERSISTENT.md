# GR86 Rev 2 · E9.17 power redesign and recovery verification

**Implement an editable engineering redesign and push it to `design/asc-r2d-e917-power-redesign`.** This is the next assignment after [E9.16](../f4c8288/RESULTS.md). Preserve the rejected E9.13 physical product and E9.14 order archive. Both 25-board lots remain on **HOLD**. No supplier contact, uploads, reservations, orders, hardware operation, vehicle use, production release, force push or merge into main.

The owner wants two JLCPCB batches of 25 about six months apart. JLCPCB should source and fit every board part except **U401 PA1616D**, including the new backup store, manual connectors and USB stakes. Preserve the existing features, enclosure interfaces, powered RS-485 display, GPS time, CAN configuration and fixture access. Crank may interrupt recording. Require automatic recovery and a truthful, time-aligned gap.

## Start and stop

Use a clean worktree at the commit containing this handoff or its verified descendant on the stated branch. Start from [8d9e71d](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9) **plus this handoff**. Verify ancestry and the remote head. If the local mirror uses different commit IDs, reconcile the authenticated upstream parent and tree content as in [E9.16 verification](../../../qualification/E916/VERIFICATION.md). Preserve user work. Read `AGENTS.md`, [INDEPENDENT.md](INDEPENDENT.md), the [replacement brief](../../../qualification/E916/power/REPLACEMENT.md), [factory study](../../../qualification/E916/manufacturing/README.md) and any checkpoint here.

Aim for 45 minutes with a hard stop at 60 minutes including push. Record initial UTC time, deadline, starting head, owners and next actions in `PROGRESS.md` here. Resume on the same clock. Parallelize independent work, give one person ownership of shared CAD and reserve the final ten minutes for verification and publication. Do not rerun the old passive sweep. Put new design and checks under `rev2/qualification/E917/`. Keep sealed inputs, this assignment, review and historical checker unchanged. Use scratch outside the repository for temporary output.

Run once from the repository root. The last check deliberately reproduces the **old** UTC defect. Only the exact diagnostic and exit code 1 below are expected. Other failures require investigation. This is separate from the new regression.

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
test "$(git rev-parse HEAD:rev2/qualification/E913)" = c86669ae021b219a9b6e173f3a81fd9aea3e728e
test "$(git rev-parse HEAD:rev2/qualification/E916)" = 934c942140c2ececceabed84948ad58d01eee080
test "$(git rev-parse HEAD:rev2/reviews/B3-E9/f4c8288)" = ad431376cd4d80d29939f8f623d0ee01a04db22c
(cd rev2/qualification/E916 && sha256sum --quiet -c SHA256SUMS && timeout -k 5 600 python3 -B tools/verify.py)
log=$(mktemp)
rc=0
python3 -B rev2/reviews/B3-E9/8d9e71d/GR86_E916_Checks_8d9e71d.py >"$log" 2>&1 || rc=$?
cat "$log"
test "$rc" = 1
grep -Fxq 'FAIL. The gap checker accepted an impossible reset attribution in review-only mode.' "$log"
rm -f "$log"
~~~

## 1. Build the new electrical design

Start a separate E9.17 KiCad project from [E9.13 CAD](../../../qualification/E913/cad). Carry over the hierarchy, local libraries, symbols, rule files and reference mapping. Deliver native, human-readable circuit changes in Power_5V, Power_3V3, Input_Protection and GPS as applicable, with the corresponding netlist, parts and footprint changes. Show current paths, polarity, control connectivity, sequencing and probe points. Check for stray old control nets and unexplained interface changes. Produce a reviewable schematic export and component delta. Prioritize a real circuit and a tested UTC fix over more narrative or a speculative full reroute.

**U121.** Retire the LM5164 and 18 µH passive workaround. Evaluate LM76002QRNPRQ1 (JLCPCB C2868071) first. Implement the best defensible engineering candidate, including the input network, bootstrap, BIAS/VCC, soft start, mode selection, compensation, enable, feedback, PG and magnetics. If a hard limit rejects it, choose a supported alternative and document the discriminator. Keep unresolved options visibly experimental. No WQFN substitution on the old DDA-8 lands.

- Resolve the mode and accuracy decision early. Use [TI LM76002-Q1](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) and the independent divider calculation. Grounding SYNC/MODE selects automatic operation. A typical +2% no-load sensitivity reaches 5.12034 V. This is not a guaranteed offset at 150 mA. Compare forced PWM, automatic operation and any required minimum load through pre-enable, very light load, idle, service, release, brownout and prebiased restart. Include resistor drift, FB leakage, distribution drop, ripple, loss, heat and reverse current. Show signed worst-case headroom at all four nodes against 4.9005–5.0995 V.
- Compare actual L/C, ESR, effective capacitance and load poles against the new control law. Recheck fault saturation above the maximum delayed limit, ripple, startup charge and compensation. The old ≥13 mV FB ripple gate came from a constant-on-time design. Record an explicit applicability review for peak-current-mode control. Do not add noise or silently remove an inherited gate. Propose measurable loop stability, transient, noise and mode-transition criteria with primary sources. Keep any change awaiting independent disposition open.
- Verify U123 TPS3701 and U121 together at 5V_VIN. The supervisor has a 36 V operating ceiling and 40 V absolute maximum. Bound the clamped waveform at each terminal, negative excursions, ringing, UV/OV sequencing, shared CORE_RAILS_GOOD, display priority and all power orders. A 60 V buck rating alone cannot clear the shared input. Keep the 40/60 V calculations separate from permissible assembled-board stimuli.
- Challenge slow startup at 16 V, 14 V writes, steps and releases, 8 V dip and loaded 10 → 5 → 10 V interruption with partial discharge, chatter and short EN-low intervals. Include charge and uncertainty in the 930 mA ceiling. Verify fuse RMS and pulse duty, thermal margin at 60 °C, reset, PG, all-phase timing and autonomous restart. Use the replacement's own control model. Distinguish calculations, simulation, unknowns and future measurements. Package the separately authorized coupon experiment and its pass criteria without ordering or operating hardware.

**U153.** Design a power-off-safe RUN interlock for the bulk enable while preserving its existing voltage qualification. Confirm default-off behavior, guaranteed sink and leakage, no backfeed or glitches, and CT re-arm. Evaluate actual reverse cutoff within 50 µs and +3V3 below 0.30 V by 4.2 ms. Check R165/Q152 pulse energy, other discharge paths and rapid restart. Separate the 816 µF initial upper tolerance with 34.8 µs modeled spare from the 1,432.08 µF stress case. Preserve adverse tests.

**GNSS.** Replace the C407 charging design if 300 s from empty followed by 1,800 s retention cannot be supported. Evaluate Eaton PHV-5R4V474-R with TPS70936DBVR (JLCPCB C92247) and the 180 Ω charging path from the factory study. Validate backup-pin limits, startup, reverse leakage, minimum actual charging time, duty, fault power, temperature, aging, vibration and retention. Recheck the roughly 10 µA extra leakage allowance and 22.1 mA initial draw with simultaneous loads. Treat nominal long-duration leakage as a lead only. Check the new footprint, height, vent, antenna clearance and factory solder method. If it cannot fit or qualify, select a supported alternative. Do not quietly drop retention or add hand soldering.

## 2. Fix UTC attribution through the real inspection workflow

Implement a new E9.17 check and automated tests using the actual decoder, valid card and [E9.16 fixture](../../../qualification/E916/tools/gap_test.py). Leave the [old CLI](../../../qualification/E916/operator/gap.py) intact. Distinguish independently measured power interruption from missing verified UTC coverage. Bound the possible reset interval using both sessions' boot-relative events, last prior local record, first restored local record, PPS uncertainty, drift, reset timing, F1 and measurement uncertainty. Reject physically impossible associations. Mark insufficient evidence unresolved.

- Keep the existing valid window 1797206421500000–1797206421700000 µs valid. Reject 1797206428700000–1797206429200000 µs specifically for being too late for the restored boot near 1797206422000000 µs. A crash, missing file or parse error cannot count as a pass.
- Exercise the previous boot's trailing records, boundary uncertainty, missing clocks, swapped sessions, stale receipts, delayed UTC, retries and all existing malformed cases. Bind evidence per reset to the serial, boot pair and A01 capture. Test actual representative and routine entry points with fresh synthetic evidence, including missing or mismatched proof. Keep both target prewrite and shutdown protections.
- Require BLE and first durable telemetry sync within 5 s measured from the applicable F1 crossing. Account for retries, ROM, startup and measurement errors. Treat the prior 256 ms spare as conditional. Verify automatic resume without hidden gaps, frozen points or invented positions. Retain the need for real captures.

## 3. Check manufacturability before routing

Establish supported stack and tolerance bounds **before routing**. Preserve the six-layer 2/1 oz intent, USB 81–99 Ω including tolerances, tee, coupon and TDR requirements, registration, plated and latch holes, mask, paste, vias, mounting and access. Check all 27 implicated trace segments across 14 pins before any pad enlargement. Use the [existing RFQ](../../../qualification/E915/manufacturing/RFQ.md) as an unsent checklist. If required supplier or physical evidence is unavailable, continue editable schematics, footprint checks, placement, keepouts, test access and isolated feasibility studies. Keep final routing and synchronized release behind the documented supplier and prototype gates. Do not publish inherited Gerbers as E9.17.

Update the [supply queue](../../../qualification/E916/manufacturing/priority-HOLD.csv) for added and deleted MPNs, R155, C407 disposition, D101, J1201, R1205 and removal of obsolete U122 dependencies. Distinguish public identities from accepted JLCPCB inventory or Global intake, placement, allocation and full landed cost. Recount factory and owner work per board and lot. Preserve two 25-unit builds with pack sizes, losses, timing and shelf life. Unknown figures stay unknown.

## Verify and publish once

Run affected ERC, netlist and footprint/pin parity, component and clearance checks, relevant simulations and negative tests. For PCB work also inspect planes, placement, routing, DRC, assembly orientation and harness access. Report unrouted and unverified work explicitly. Review the actual schematic export and reopen resulting archives. Keep hashes, commands and a reproducible entry point for the new checks. No manufactured pass by relaxing thresholds, editing historical evidence or treating a dry run as physical proof.

Write `RESULTS.md` here and update `rev2/reviews/CURRENT.md` with HOLD and working links. Identify the reviewable design, exact changed files, selected parts, remaining risk with closure criteria by design, supplier, human and bench, and the smallest next task. If the deadline intervenes, publish verified partial work with its limitations. Check scope and diff, commit intended files, push normally to `design/asc-r2d-e917-power-redesign`, verify the remote head and result files, then report branch and full SHA. Reconcile concurrent work without force.
