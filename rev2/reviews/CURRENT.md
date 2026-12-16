# GR86 Rev 2 · B3-E9.9

**Next local task** — [Finish the four E9.9 verification findings](B3-E9/0192b7f/PERSISTENT.md). The [independent review](B3-E9/0192b7f/README.md) covers first durable SD sync, dashboard instrumentation, retest approval order and UTC calibration dates. [Replay the baseline](B3-E9/0192b7f/baseline.py) before implementing the fixes. Keep the PCB and issued firmware frozen. Ordering and physical acceptance remain on hold.

**All seven E9.8 findings and five follow-up groups passed local verification. Ordering remains on hold.** Use branch `design/asc-r2d-e9` at [tested engineering commit `8b52ebaef3b15c189dbb528908d01982dbb28f7e`](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/8b52ebaef3b15c189dbb528908d01982dbb28f7e). The subsequent handoff changes only review records. The [original task](B3-E9/f450351/PERSISTENT.md) is complete.

[Closure by finding](B3-E9/f450351/CLOSURE.md) · [Action register](../qualification/E9/checks/f45/ACTIONS.csv) · [Results](../qualification/E9/checks/f45/run.txt) · [Integrated pass](B3-E9/f450351/pass1.txt) · [Challenge pass](B3-E9/f450351/pass2.txt) · [Engineering diff](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/32ff2e81df576b6a79eec14bca906d4794d88a4d...8b52ebaef3b15c189dbb528908d01982dbb28f7e)

## What changed

- The [installed and routine checks](../qualification/E9/bench/first-article/CAPTURES.md) verify a fresh boot after safe power-off and unchanged calibration. The procedure now checks actual SD recovery, the BLE response in the same powered cycle, measured display transport and current isolation. A failed step needs fresh, relevant measurements across its full history. Use the [current routine](../qualification/E9/bench/first-article/ROUTINE.md) and station v4. Keep earlier sealed records under their original procedures.
- The [desktop decoder](../qualification/E9/desktop/reconstruct.py) reconciles retained PPS observations across remounts and boots. Conflicting evidence invalidates the time claim. Unmeasured gaps stay unknown.
- The [board](../qualification/E9/cad/), [schematic](../qualification/E9/E9-schematics.pdf), [assembly](../qualification/E9/assembly/), quotation films and [F98 targets](../qualification/E9/checks/07b/targets.csv) remain unchanged. [Native checks](../qualification/E9/checks/f45/native.txt) found zero DRC, connectivity or parity issues on KiCad 9 and 10. The existing PG exclusion remains visible in full ERC. [Two builds per target](../qualification/E9/checks/f45/build.txt) matched the issued applications and partitions byte for byte.

## Reproduce from the repository root

Use a full clone with the pinned E9.8 history and the [host prerequisites and comparison procedure](../qualification/E9/VERIFICATION.md#e99-reproduction). The first command after setup reproduces the [seven old problems](B3-E9/f450351/README.md). It expects four erroneous PPS acceptances on E9.8. Both fresh worktrees below test the same E9.9 engineering commit.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
engineering=8b52ebaef3b15c189dbb528908d01982dbb28f7e
scratch=$(mktemp -d)
e=rev2/qualification/E9
python3 rev2/reviews/B3-E9/f450351/replay.py
git worktree add --detach "$scratch/one" "$engineering"
git worktree add --detach "$scratch/two" "$engineering"
(cd "$scratch/one/$e" && bash tools/verify99.sh integrated "$scratch/first")
(cd "$scratch/two/$e" && bash tools/verify99.sh challenge "$scratch/second")
diff -u "$scratch/first/host.log" "$scratch/second/host.log" || test "$?" -eq 1
for run in first second; do
  sed -E 's/^(Ran [0-9]+ tests in )[0-9.]+s$/\1<elapsed>/' "$scratch/$run/host.log" > "$scratch/$run/normalized"
done
diff -u "$scratch/first/normalized" "$scratch/second/normalized"
~~~

The [host suite](../qualification/E9/checks/host-tests.txt) reproduced all eight inherited areas and the [18 earlier decisions](../qualification/E9/checks/07b/after.txt) with exact reasons. All [nine PPS cases](../qualification/E9/checks/f45/pps.txt) and [34 additional challenges](../qualification/E9/checks/f45/challenge.txt) matched. Both checkouts stayed clean and verified 1,171 entries before and after. Only two unittest durations differed. The source archive here lacked usable Git objects, so verification used [a scoped mirror and GitHub content checks](B3-E9/f450351/CLOSURE.md#verification-on-the-same-candidate). No physical acceptance follows from these results.

## Before a prototype order

1. Obtain independent I01 disposition for the exact prototype lot. Review the [design decisions](../qualification/E9/REVISION.md), stack, PG exclusion, films, coupons, finish, fixture fit and sourcing with the supplier. Keep [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) open. Use [page 20](../qualification/E9/E9-visual-review.pdf#page=20) for the fixture trial. Its modeled excess is 19.54 µm at 20 µm registration. Keep 356 SMT and 10 manual placements at the factory and only U401 with the owner.
2. Confirm allocation, complete prices and funding for [two 25-start lots per year](../qualification/E9/bench/procurement/README.md#purchase-calendar). The [historical partial materials](../qualification/E9/checks/234/cost.txt) are $109.15 per start at 25 or $97.30 pooled at 50 against $96 allowed, before 41 missing prices and 13 services. The [RFQ](../qualification/E9/bench/procurement/RFQ.md) is unsent.

## First articles after authorization

Prioritize 12 V cold return at D101 and SENSE, automatic recording and BLE recovery, regulator timing and current under combined load. The [power model](../qualification/E9/REVISION.md#power-and-recovery) gives 49.49 mV cold reserve at −20 °C under the assumed starting drop. The higher-drop 12 V cases miss. Verify the 240 mA module, 180 mA SD and 930 mA total bounds. The severe model leaves 29.65 mA after the instrument allowance. Renewed charging during writing still fails acceptance. If these limits cannot be demonstrated, stop and revisit the supply or load sequencing. A crank reset is permitted. Report the measured gap or mark its duration unknown.

Check the installed sensor after a de-energized changeover. Measure retention, receiver waveforms, oil service under load and actual panel updates. Complete the [ITP](../qualification/E9/bench/first-article/ITP.md), [ATP](../qualification/E9/bench/first-article/ATP.md) and independent A09 review before any release. No order, hardware operation or release is authorized.
