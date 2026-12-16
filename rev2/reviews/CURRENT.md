# GR86 Rev 2 · B3-E9.10

**Next assignment · E9.11 pending.** Run the [persistent handoff](B3-E9/2402935/PERSISTENT.md) for dashboard pressure expiry, power-loss evidence, SD retry accounting and repeatable host verification. See the [independent review](B3-E9/2402935/README.md) and [pinned replay](B3-E9/2402935/baseline.py). Keep the PCB and logger frozen. Ordering and release remain on hold.

**All four prior E9.9 verification findings passed locally. Ordering and release remain on hold.** The [assignment](B3-E9/0192b7f/PERSISTENT.md) on `design/asc-r2d-e9` is complete. The [engineering commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/b6453ea8239eed36d42f84e810bb4f9b973106d3) is `b6453ea8239eed36d42f84e810bb4f9b973106d3`. The following commit adds the review handoff only.

[Findings and closure](B3-E9/0192b7f/CLOSURE.md) · [Action register](../qualification/E9/checks/019/ACTIONS.csv) · [Local results](../qualification/E9/checks/019/run.txt) · [Integrated pass](B3-E9/0192b7f/pass1.txt) · [Challenge pass](B3-E9/0192b7f/pass2.txt) · [Engineering diff](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/5494a4450293d844e5bd84ce9a42b5263bb07f12...b6453ea8239eed36d42f84e810bb4f9b973106d3)

## What changed

1. [SD capture](../qualification/E9/bench/first-article/SD-CAPTURE.md) checks the actual first successful telemetry sync against the worker timer, attempt history, UART and card bus. The 5 s deadline starts at the original F1 crossing and includes capture error through retries.
2. [Dashboard acquisition](../qualification/E9/bench/first-article/trace/README.md) measures public behavior on the issued image and internal timing on the separate GR86RX10 bench target. Keep both acquisitions. Verify the physical time alignment and observer effect before using the result.
3. [Retest approval](../qualification/E9/bench/first-article/CAPTURES.md) requires fresh qualification and independent review of the current evidence in order. Both approvals bind the observations. The [routine procedure](../qualification/E9/bench/first-article/ROUTINE.md) keeps A09 separate.
4. [Station v5](../qualification/E9/station/README.md), installed phase v2 and the E9.10 traveler use UTC. Preserve a failed run across midnight. Start again with valid certificates. Keep earlier records under their [original procedures](B3-E9/f450351/CLOSURE.md).

The [board](../qualification/E9/cad/), [schematic](../qualification/E9/E9-schematics.pdf), [assembly](../qualification/E9/assembly/), [F98 targets](../qualification/E9/checks/07b/targets.csv), films, production sources, [issued images](../qualification/E9/checks/images/) and E9.9 desktop decoder are unchanged. The existing PG exclusion remains visible in [full ERC](../qualification/E9/checks/f45/native.txt).

## Reproduce from the repository root

Use a full clone with both historical references and the [host prerequisites](../qualification/E9/VERIFICATION.md#e910-reproduction). The [E9.9 baseline](../qualification/E9/checks/019/baseline.txt) records the original false admissions. The two commands below run the independent passes on the same candidate.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
engineering=b6453ea8239eed36d42f84e810bb4f9b973106d3
scratch=$(mktemp -d)
e=rev2/qualification/E9
git worktree add --detach "$scratch/one" "$engineering"
git worktree add --detach "$scratch/two" "$engineering"
(cd "$scratch/one/$e" && bash tools/verify910.sh integrated "$scratch/first")
(cd "$scratch/two/$e" && bash tools/verify910.sh challenge "$scratch/second")
diff -u "$scratch/first/host.log" "$scratch/second/host.log" || test "$?" -eq 1
diff -u "$scratch/first/normalized" "$scratch/second/normalized"
~~~

Both checkouts verified all 1,205 hashes before and after, stayed clean and matched the [host report](../qualification/E9/checks/host-tests.txt) after normalizing only unittest durations. Both retained the [18 exact reasons](../qualification/E9/checks/07b/after.txt), [nine PPS outcomes](../qualification/E9/checks/f45/pps.txt), [64 clock trials](../qualification/E9/checks/019/pps.txt) and [67 new observations](../qualification/E9/checks/019/integrated.txt). The challenge pass also matched the [34 earlier challenges](../qualification/E9/checks/f45/challenge.txt) and [35 new ones](../qualification/E9/checks/019/challenge.txt). See the [scoped mirror verification](B3-E9/0192b7f/CLOSURE.md#verification-on-the-same-candidate) for the mapping between local and GitHub commits. Synthetic acceptance stops at manual review.

## Before a prototype order

1. Obtain independent I01 disposition for the exact prototype lot. Review the [design decisions](../qualification/E9/REVISION.md), stack, PG exclusion, films, coupons, finish, fixture fit and sourcing with the supplier. Keep [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) open. Use [page 20](../qualification/E9/E9-visual-review.pdf#page=20) for the fixture trial. Its modeled excess is 19.54 µm at 20 µm registration. Keep 356 SMT and 10 manual placements at the factory and only U401 with the owner.
2. Confirm allocation, complete prices and funding for [two 25-start lots per year](../qualification/E9/bench/procurement/README.md#purchase-calendar). The [historical partial materials](../qualification/E9/checks/234/cost.txt) are $109.15 per start at 25 or $97.30 pooled at 50 against $96 allowed, before 41 missing prices and 13 services. The [RFQ](../qualification/E9/bench/procurement/RFQ.md) is unsent.

## First articles after authorization

Prioritize 12 V cold return at D101 and SENSE, automatic recording and BLE recovery, regulator timing and current under combined load. The [power model](../qualification/E9/REVISION.md#power-and-recovery) gives 49.49 mV cold reserve at −20 °C under the assumed starting drop. The higher-drop 12 V cases miss. Verify the 240 mA module, 180 mA SD and 930 mA total bounds. The severe model leaves 29.65 mA after the instrument allowance. Renewed charging during writing still fails acceptance. If these limits cannot be demonstrated, stop and revisit the supply or load sequencing. A crank reset is permitted. Report the measured gap or mark its duration unknown.

Check the installed sensor after a de-energized changeover. Measure retention, receiver waveforms, oil service under load and actual panel updates. Complete the [ITP](../qualification/E9/bench/first-article/ITP.md), [ATP](../qualification/E9/bench/first-article/ATP.md) and independent A09 review before any release. No order, hardware operation or release is authorized.
