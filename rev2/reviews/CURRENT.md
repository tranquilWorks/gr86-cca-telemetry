# GR86 Rev 2 · B3-E9.11

**The four [verification findings](B3-E9/2402935/README.md) passed locally. Ordering and release remain on hold.** The [engineering commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/e4aad1ae2f2ed83d41227777c4aeb2936906b233) is `e4aad1ae2f2ed83d41227777c4aeb2936906b233` on `design/asc-r2d-e9`. Its E9 tree is `a576d0bf82674cf92384fe4c27f157e2b2beba29`. The following commit adds only this index and the review receipts.

[Assignment](B3-E9/2402935/PERSISTENT.md) · [Closure](B3-E9/2402935/CLOSURE.md) · [Register](../qualification/E9/checks/240/ACTIONS.csv) · [Results](../qualification/E9/checks/240/run.txt) · [Integrated pass](B3-E9/2402935/pass1.txt) · [Challenge pass](B3-E9/2402935/pass2.txt) · [E9.10 history](B3-E9/0192b7f/CLOSURE.md)

## What changed

1. The [issued BOX](../qualification/E9/display/EXPIRY.md) now stops requesting a pressure number or LOW after 106 ms of charged age. The protocol still accepts equality at 250 ms. The provisional optical budget totals 246,008 µs with 3,992 µs spare. All 322 supported schedules achieved at least 22 modeled visible changes in each full second. Measure every term on the installed panel.
2. The [A06 procedure](../qualification/E9/bench/first-article/trace/OUTAGES.md) requires traffic loss, F1 loss with retained BOX power and actual BOX power loss at both HELLO phases. Correlate the rails, resets, packets, conversions and video. Require fresh recovery on the same logger boot for traffic alone. Use [distinct images](../qualification/E9/checks/240/build.txt) for external behavior and receiver instrumentation.
3. The [SD inspector](../qualification/E9/bench/first-article/SD-CAPTURE.md#backoff-and-contact-timing) verifies entry into backoff independently from a slower mount. The reproduced contact opening gives one seated entry, zero slower attempts and a 20 MHz ceiling. Contact faults still require investigation. A crank reset is allowed. Keep separate five-second recording and BLE deadlines from the original restored F1 crossing.
4. The [verification driver](../qualification/E9/tools/verify911.sh) sets deterministic output before running child processes. It compares the complete report in order and rejects changes beyond unittest durations.

The [PCB](../qualification/E9/cad/), [schematic](../qualification/E9/E9-schematics.pdf), [assembly](../qualification/E9/assembly/), [F98 targets](../qualification/E9/checks/07b/targets.csv), films, supplier configuration, logger firmware and image, partition layouts and desktop decoder stay frozen. Pair the [E9.11 inspection procedure](../qualification/E9/bench/first-article/CAPTURES.md) with the E9.9 decoder, station v5 and phase v2. Use the original tools for sealed earlier evidence.

## Reproduce from the repository root

Use a full clone with the [host prerequisites](../qualification/E9/VERIFICATION.md#e911-reproduction). The [historical diagnostic](B3-E9/2402935/baseline.py) and [recorded defects](B3-E9/2402935/baseline.txt) apply only to E9.10.

~~~bash
set -euo pipefail
engineering=e4aad1ae2f2ed83d41227777c4aeb2936906b233
scratch=$(mktemp -d)
e=rev2/qualification/E9
git worktree add --detach "$scratch/one" "$engineering"
git worktree add --detach "$scratch/two" "$engineering"
(cd "$scratch/one/$e" && env -u PYTHONUNBUFFERED bash tools/verify911.sh integrated "$scratch/first")
(cd "$scratch/two/$e" && PYTHONUNBUFFERED=1 bash tools/verify911.sh challenge "$scratch/second")
cmp "$scratch/first/normalized" "$scratch/second/normalized"
~~~

Both clean passes verified the 1,205 historical and 1,232 current hashes before and after. Each preserved the 18 reasons, nine original and 64 additional PPS controls, 67 E9.10 and [41 E9.11 observations](../qualification/E9/checks/240/integrated.txt). The challenge pass reproduced the 34 and 35 earlier challenges and [80 new observations](../qualification/E9/checks/240/challenge.txt). The [commit mapping](B3-E9/2402935/CLOSURE.md#verification-on-the-same-candidate) records the scoped checkout and GitHub identities. Synthetic evidence reaches manual review only.

## Before a prototype order

1. Obtain independent I01 disposition for the exact prototype lot. Review the [design decisions](../qualification/E9/REVISION.md), stack, PG exclusion, films, coupons, finish, fixture fit and sourcing with the supplier. Keep [issue 52](https://github.com/tranquilWorks/gr86-cca-telemetry/issues/52) open. Use [page 20](../qualification/E9/E9-visual-review.pdf#page=20) for the fixture trial. Its modeled excess is 19.54 µm at 20 µm registration. Keep 356 SMT and 10 manual placements at the factory and only U401 with the owner.
2. Confirm allocation, complete prices and funding for [two 25-start lots per year](../qualification/E9/bench/procurement/README.md#purchase-calendar). The [historical partial materials](../qualification/E9/checks/234/cost.txt) are $109.15 per start at 25 or $97.30 pooled at 50 against $96 allowed, before 41 missing prices and 13 services. The [RFQ](../qualification/E9/bench/procurement/RFQ.md) is unsent.

## First articles after authorization

Prioritize 12 V cold return at D101 and SENSE, automatic recording and BLE recovery, regulator timing and current under combined load. The [power model](../qualification/E9/REVISION.md#power-and-recovery) gives 49.49 mV cold reserve at −20 °C under the assumed starting drop. The higher-drop 12 V cases miss. Verify the 240 mA module, 180 mA SD and 930 mA total bounds. The severe model leaves 29.65 mA after the instrument allowance. Renewed charging during writing still fails acceptance. If these limits cannot be demonstrated, stop and revisit the supply or load sequencing. A crank reset is permitted. Report the measured gap or mark its duration unknown.

Check the installed sensor after a de-energized changeover. Measure retention, receiver waveforms, oil service under load and actual panel updates. Retain both original A06 runs and all six interruption histories. Repeat affected work after any change, then obtain fresh I06 followed by I07. Complete the [ITP](../qualification/E9/bench/first-article/ITP.md), [ATP](../qualification/E9/bench/first-article/ATP.md) and independent A09 review before any release. No order, hardware operation or release is authorized.
