# GR86 Rev 2 · E9.15 focused engineering handoff

**Implement, verify and push one bounded pass on `design/asc-r2d-e915-closure`.** Start from the handoff above [3747ddd](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/3747ddd2997e1ac26aaab041348ff0e59de8f558). The preferred package still contains E9.13 hardware, L121 at 6 µH and R121 at 23.7 kΩ. Keep purchasing, fabrication, vehicle use and production release on HOLD.

The goal is two JLCPCB lots of 25 about six months apart. The owner should receive the assembly, inspect it, fit **only U401 PA1616D**, then program, calibrate and test. Preserve the 356 SMT and ten factory manual positions plus all four J1201 shell stakes. C407 stays factory-fitted unless the owner separately approves an exception. Avoid routine rework or extra solder operations.

## Start and stop

Read `AGENTS.md`, the [independent review](INDEPENDENT.md), [E9.14 results](../66abbcd/RESULTS.md) and any checkpoint here. This file governs this pass. The older assignments are history. Work in the latest clean checkout of the stated branch. Preserve existing changes, all sealed products and the prior review evidence. Never reset newer work, force push, merge into main, upload a design to a supplier, contact vendors, reserve parts, purchase, operate equipment or sign for a reviewer.

**Aim for 45 minutes. End the entire run by 60 minutes from the first start, including publication.** Record the UTC start, deadline, head and remaining tasks in `PROGRESS.md` here. Keep the same clock across restarts. Begin with one offline baseline verification. Work on the three items below concurrently where practical. Prioritize the operator correction even if power inputs or supplier evidence are unavailable. Limit a job to ten minutes or the remaining experiment budget, whichever is shorter. Allow a focused correction and retest. At minute 50 stop new experiments, finish documentation, push and read back. Do not wait for supplier, login or bench access. No full legacy qualification marathon.

~~~bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
git merge-base --is-ancestor 3747ddd2997e1ac26aaab041348ff0e59de8f558 HEAD
test "$(git rev-parse HEAD:rev2/qualification/E913)" = c86669ae021b219a9b6e173f3a81fd9aea3e728e
test "$(git rev-parse HEAD:rev2/qualification/E914)" = c4788eb2da0e4a4246e338f1e8b83dd280cc7049
test "$(git rev-parse HEAD:rev2/reviews/B3-E9/66abbcd)" = 48ea7c886164cde8c980d57f794122ccb86d4353
(cd rev2/qualification/E914 && timeout -k 5 600 python3 -B tools/verify.py)
~~~

If a baseline differs, inspect the actual delta and isolate affected findings. Never replace a failing check with a new expected answer. Build in external scratch. Place new product work under `rev2/qualification/E915/`. Keep this handoff, its review and CSV unchanged. Put results and checkpoints in `rev2/reviews/B3-E9/3747ddd/`.

## 1. Decide U121 using startup and service evidence separately

Use [the original phase model](../../../qualification/E914/tools/compare.py), [meter](../../../qualification/E914/tools/meter.py), [component bindings](../../../qualification/E914/tools/windings.py) and [limits](../../../qualification/E914/power/README.md). The [12-row timing screen](timing-screen-HOLD.csv) is independent **native-geometry sensitivity data**. It is neither a production recipe nor a substitute for controlled CAM inputs. Reuse an exact matching export or regenerate in disposable scratch per [verification](../../../qualification/E914/VERIFICATION.md). Verify input and solver hashes. Keep actual values bound to the part, limits and model.

- Confirm the existing 6 µH control and the 18 µH / 23.7 kΩ reference. At 14 V the issued 6 µH forced write yields 138 early ends with 566 full periods at 1.25 ns. With 18 µH, the 912 mA low-bank step at 0.3125 ns reaches −16.49 mA relative to the minimum threshold with zero shortened pulses. The high-bank startup has 62 early ends at 1.25 ns and 63 at 0.625 ns in the independent screen. Match by phase and integration step. Explain drift before extrapolating.
- Compare Würth **7443551181, 18 µH** with R121 **23.7, 22.1 and 21.5 kΩ**. Use the [case definitions](INDEPENDENT.md#additional-timing-experiment). The 21.5 kΩ trial gained +8.91 mA of load-step reserve but still shortened 13 startup pulses at 0.625 ns. It is a lead only. Check real resistor availability, tolerance, drift, package, power and process. Replace inherited fixed 23.7 kΩ assumptions only in the new candidate with explicit binding and negative controls. Reject stale C6089378, incorrect R121, copied winding ratings and mixed configurations.
- For each phase, report peak and signed margin, threshold detections, early ends and maximum advance, blocked demand duration, regulated rail extrema, monotonic ramp, PG/reset sequence and recovery. Distinguish a threshold crossing from an actual cut. Include the full startup window before 5.85 ms. Do not infer a field failure rate from counts. Apply regulation limits after startup, with separate startup limits. A clean steady write cannot close a startup failure.
- Stress both 13.2 and 102.96 µF endpoints, effective L including uncertainty, command and comparator delay sensitivity, low and high line, thermal corners, permitted forced and voltage-dependent writes, release and hot restart. Preserve the 930 mA inclusive ceiling, 8 mA local and 10 mA error allowances, sequencing and no renewed charge during writes. Check the shortest period, minimum off time, ≤1 MHz, ≥13 mV feedback ripple, loop stability, the 4.9005–5.0995 V four-node guard and current/thermal limits. Preserve allowed crank interruption with autonomous recovery and a timestamp gap.
- If startup is still limiting, isolate charging current, effective capacitance and sequencing. Screen one physically supported correction if time permits. Assess whether startup protection is bounded and recoverable. Retain any unclosed positive-reserve requirement. Document any proposed exception for independent disposition without approving it. Do not derate the product, assume typical values are guaranteed or suppress an adverse case. If no variant qualifies, retain the held baseline and identify the next component-level decision, actual measurement and pass criteria.

## 2. Correct the blank-board inspection sequence end to end

The [current I04](../../../qualification/E914/bench/first-article/ITP.md) expects synchronized SD data and BLE before [I05](../../../qualification/E914/operator/TRAVELER.md) installs software. Fix the candidate generator derived from [bench.py](../../../qualification/E914/tools/bench.py), traveler, ITP, routine and representative forms, capture definitions, receipt checks and tests together. Preserve step IDs, signatures, unique challenges and the [shutdown and fresh-phase contract](../../../qualification/E914/bench/first-article/CAPTURES.md#station-shutdown-and-fresh-phase). This sequencing detail takes precedence over the shorter summary in the review.

1. I04 covers electrical and interlock checks possible on a genuinely blank unit. Retain all safety stops. Move any test requiring firmware to the applicable powered stage.
2. I05 verifies identity and writable state, programs the correct images, holds the boot state for full pre-boot readback, then boots and calibrates. Keep logger and BOX bundles separate. Preserve the two station boot IDs, CRC, paired residuals, ≤0.006 ratio check and shutdown with K1/K2 verified open before the I05 receipt. Keep the separate calibration-preserving update and recovery path. Document a safe disposition for a nonblank factory display.
3. Capture SD enable, sync, BLE and firmware-dependent behavior on a fresh powered run with required media and loads. Time the five-second requirement from that run's F1 crossing. Preserve the distinct routine and representative evidence, including A06 → installed phase → A07 on representatives. Require all moved checks before acceptance.

**Proof required.** Exercise a valid dry run for a blank unit plus negative cases for missing pre-boot readback, wrong target, unexpected nonblank media, reused boot IDs, missing postflash captures, premature receipt and failed or late sync. Preserve the existing refusal tests. No synthetic result may create physical approval.

## 3. Resolve manufacturing tolerances and isolate vendor decisions

Recheck all seven Micro-Fit headers against the exact Molex drawings, [header table](../../../qualification/E914/package/review/headers.csv), [RFQ](../../../qualification/E914/package/RFQ.md) and [JLCPCB capability table](https://jlcpcb.com/capabilities/pcb-capabilities). Distinguish finished plated pin holes from mechanical latch holes. Verify pin diagonal, peg fit, position, gauge, annular ring, seating, edge and mating clearance. Record actual supported process, evidence and signed margin by feature.

- The 1.02 ±0.05 mm requirement is tighter than a generic +0.13/−0.08 mm process. The advertised special ±0.05 mm window ends at 2.0 mm and cannot establish 3.00 ±0.05 mm latch compliance. Do not widen a drawing tolerance, apply a press-fit option by analogy or call nominal alignment a pass. If standard processing cannot close the gap, compare a supplier-controlled option with an actual connector or land alternative, and prepare the exact unsent gauge request. Keep unsupported geometry on hold.
- Preserve the compensated six-layer 2 oz outer / 1 oz inner requirement. Check achievable dielectric and etch ranges, 81–99 Ω USB including uncertainty, tee, coupons, TDR, mask, paste, capped vias and connector assembly. No speculative reroute. Establish a supported stack and tolerances before any necessary routing change.
- Update the [preferred supply ledger](../../../qualification/E914/sourcing/preferred-lots-HOLD.csv) for changed parts. Keep R155 at the qualified value and C407 factory-fitted. Check exact JLCPCB or Global intake, D101 process and forward drop, C407 charge duty and shipment, USB stakes, headers, losses, MOQ, packs, both 25-start lots and pooled cost. Separate dated stock from live allocation. Leave unknowns explicit. Prepare a single unsent supplier checklist. Do not repeat the entire sourcing study.

## Finish with a usable decision

Implement supported corrections in editable sources and regenerate affected downstream artifacts. If any hardware or fitted MPN changes, reconcile native CAD, model, BOM/CPL, factory and owner lists, plots, drawings, supply, firmware compatibility and hashes. Run affected DRC/ERC, parity, artwork and assembly checks. Reopen archives and compare actual contents. Separate speculative trials from the preferred package. If the physical build stays E9.13, label that fact plainly and keep the review package on HOLD.

Update `rev2/reviews/CURRENT.md` and write `RESULTS.md` here. Report the selected or rejected configuration, worst signed margins by phase, corrected operator flow, exact remaining solder work, checks actually run, and unresolved items grouped by design, supplier, human review and physical test. For each unresolved item give the next action and acceptance criteria. Include one preferred entry point, reproducible commands, output hashes and elapsed time. Keep every deferred qualification gate open.

Verify the diff and links, commit only intended changes, push normally to `design/asc-r2d-e915-closure` and verify the remote head and result files. If another commit arrives, reconcile without force. Report the full commit SHA and branch. Stop after this bounded pass.
