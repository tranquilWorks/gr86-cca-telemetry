# E9.16 verification and reproduction • HOLD

From repository root on the published design branch, run the following in a clean checkout. All observations here are model, historical or synthetic. The offline verifier exercises actual entry points using temporary files and no connected hardware. See [results](../../reviews/B3-E9/f4c8288/RESULTS.md) for input identity and dispositions.

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export E="$PWD/rev2/qualification/E916" B="$PWD/rev2/qualification/E913"
cd "$E"
sha256sum --quiet -c SHA256SUMS
timeout -k 5 600 python3 -B tools/verify.py
~~~

[Verifier](tools/verify.py) checks seven frozen trees and five incoming blobs, E9.15 checksums, [inventory](SHA256SUMS), local links and anchors, the 20 compressed records with all members, timing and state assertions, adverse controls, both ledger floors, clearance results, backup arithmetic and five circuit records, recorder retries, the paired-gap CLI and prewrite CLI, regenerated forms and unfilled inspection gates. Re-recording dry logs yields new nonces and timestamps. Do not use a passing verifier to release a lot.

## Input gate

The [assignment](../../reviews/B3-E9/f4c8288/PERSISTENT.md) gives the exact baseline shell checks. At the starting tree, branch and four product/review IDs matched. Shell Git had no GitHub name resolution and the local mirror used content-equivalent commit IDs. Literal upstream `git merge-base --is-ancestor f4c828838075b42906d8e52d44cc10bdcd8d67c4 HEAD` could not resolve that object. Used the authenticated GitHub commit and comparison instead, verified direct ancestry and reconstructed both upstream roots. The local mirror contains the scoped trees, not all unrelated upstream paths. Overlaying all seven frozen local trees, the five-file incoming directory and initial index on the authenticated starting tree reproduced its root unchanged. [Trace recount](checks/trace0-HOLD.txt) and [E9.15 offline baseline](checks/baseline-HOLD.txt) passed once, before new work. Retained incoming files and qualification trees unchanged.

## Focused solver reproduction

Use the [E9.14 export recipe](../E914/VERIFICATION.md#reproduce-the-focused-jobs-only) only if the exact saved export is unavailable. Define `board` as the issued export directory, `CAM` as the matching Python and `w` as unused scratch outside the repository. KiCad 9.0.9/10.0.6 CAM, Python 3.13.5, Gerbonara 1.6.3, Shapely 2.1.0 and NumPy 2.2.4. All ten [control hashes](../../reviews/B3-E9/66abbcd/controlled-replay-HOLD.json) apply. The issued board.json is `18d74221de90e191eee006df5ab17aa1f1202fcdc19fe14e985a3919ccb96ebd`. The incoming KiCad 10.0.8/GEOS native extraction is `51228916c39bb4cd62205beff2adc0d8f70da6877764d33b287497f313618932`. Export pipelines, geometry representation and file bytes differ. Do not interchange files or change pins. Matched all returned fields on equivalent cases with numeric relative 1e-8 or absolute 1e-9 tolerance, start times within 1e-6 µs and modeled on-time within 0.001 ns. Geometry identity beyond these controlled inputs is not inferred.

[Replay](tools/replay.py) pins the E915 adapter sources and rejects any parent meter other than `7d0de47e260cdcb584ebd68b02e5b6152e5b3a000d72fcddf180c967c312ed53`. Builds use `g++ -std=c++17 -O3 -ffp-contract=off`, GCC 12.2.0. Each archive retains the exact generated source hash, toolchain, env, timestep and case. Reference ran before the stateful cases. Independent groups were scheduled concurrently with distinct output directories. No full previous campaign. Use disposable checkout for the packing step. Produce the following only when a fresh numerical comparison is needed.

~~~bash
(cd "$B" && timeout -k 5 600 "$CAM" -B "$E/tools/replay.py" "$w/reference" "$board" reference)
for group in idle5 work5 work8 slow step line14 issued late5 ride5 slowFine stepFine idleFine workFine; do
  (cd "$B" && timeout -k 5 600 "$CAM" -B "$E/tools/replay.py" "$w/c-$group" "$board" "$group")
done
cd "$E"
python3 -B tools/reduce.py pack "$w"
python3 -B tools/reduce.py
"$CAM" -B tools/copper.py "$board"
~~~

The [reducer](tools/reduce.py) packed the completed groups in two batches, generated tables with `python3 -B tools/reduce.py --write` and verified them without that flag. [Full second pack](checks/reseal-HOLD.txt) in scratch matched all 20 archives byte for byte and regenerated all 13 modified C++ sources exactly. [Case log](checks/reference-HOLD.txt) and [offline recount](checks/reduced-HOLD.txt). Timesteps and phase extrema are in [inputs](power/inputs-HOLD.csv) and [phases](power/phases-HOLD.csv). No significance assigned to last decimals past solver resolution.

### Reading an archive

Open [pulses](power/pulses) by case name. `case.csv`, `phases.csv` and `solver.json` are per run. `totals.json` indexes the full adjacent-pair stream, count and SHA-256 before filtering. The packer walked every original line, checked continuity and timing, and indexed 6,397,628 pairs in 142 phases. `pairs.csv` retains the first 1.2 ms, complete write and 24–29 ms windows, state transitions, detection, cut, latch, inhibition, period and minimum-off violations, plus every 10,000th ordinary pair. Long unremarkable spans are omitted. The full stream is regenerated in scratch. Do not infer adjacency between separate CSV rows. Each record **itself** gives two consecutive starts. The stored pulse timer is relative to its start. `end_ns` is modeled termination, `off_ns` is time from there to next start. `blocked_ticks` counts eligible demand inhibited by current limiting. `tick × dt_ns` gives absolute nanoseconds. P/A/S/T, FB, VIN, inductor and signed demand at the start use the last completed network update. PG5 is the local estimate. The phase meter counts starts at boundaries separately from complete pairs. A missing event may be encoded −1 or empty.

Stateful `states.csv` records transitions and 1 ms snapshots. Bit values 1 U152 connected, 2 SNS, 4 RUN, 8 PG3, 16 CORE, 32 ESP release, 64 bulk threshold enabled, 128 GNSS enable, 256 oil enabled, 512 electrical readiness, 1024 PG5, 2048 U121 enabled, 4096 CT ramp, 8192 activity above half. `audit.csv` records extrema and signed residuals. The legacy time labels for step/write/release shift by `origin_us` in the [decision table](power/decision-HOLD.csv). Initial startup and all slow downstream transitions run on elapsed time. A sag window includes settling through the second lag. No physical SD or radio events are represented by these bits.

## Other scoped commands

Run from E916. Tables were initially generated with `--write` on decision, tail, lots, backup, recover, copper and bench. Rerun as below to compare. NGspice 39 uses the `NGSPICE` environment variable or `ngspice` on PATH. Test firmware on a disposable copy because its desktop fixtures generate files. Use a fresh external directory for `scratch`.

~~~bash
python3 -B tools/decision.py
python3 -B tools/tail.py
python3 -B tools/lots.py
python3 -B tools/backup.py --spice
python3 -B tools/recover.py
python3 -B tools/gap_test.py
python3 -B operator/evidence.py test
python3 -B tools/gate_test.py
for test in setup sequence routine-check challenge integrated; do
  timeout -k 5 600 python3 -B tools/bench.py "$test"
done
cp -a ../E9 "$scratch/Gaps"
(cd "$scratch/Gaps" && python3 -B firmware-source/firmware/rev1/tests/test_storage_worker.py -v)
(cd "$scratch/Gaps" && python3 -B desktop/test_boots.py)
(cd "$scratch/Gaps" && python3 -B desktop/test_clock.py --challenge)
cmp "$scratch/Gaps/checks/631/coverage.json" checks/synthetic-gap-HOLD.json
~~~

[Job chronology](checks/jobs-HOLD.txt) uses UTC across midnight, with overlapping tasks. The discarded first ramp used incompatible SNS thresholds. Early dry runs diagnosed the ordering of digest and chronology checks. Corrected the ordering, retained both and repeated all five final paths. Initial alternate storage integration encountered switching discontinuity and terminal versus internal leakage. The final decks use controlled conductance and compare to the closed-form terminal solution while retaining the stricter sizing floor. Recorder probing needed the fixture's existing-name collision file, then exposed real no-sync synthetic cases. These remain visible.

[Setup](checks/setup-HOLD.txt) · [Representative](checks/sequence-HOLD.txt) · [Routine](checks/routine-check-HOLD.txt) · [Challenge](checks/challenge-HOLD.txt) · [Integrated](checks/integrated-HOLD.txt) · [CLI](checks/cli-HOLD.txt) · [Worker](checks/host_worker-HOLD.txt) · [Retry timing](checks/retries2-HOLD.txt) · [Boots](checks/host_boot-HOLD.txt) · [Clock](checks/host_clock-HOLD.txt) · [Gap](checks/gap-HOLD.txt) · [Storage](checks/storage4-HOLD.txt) · [Copper](checks/kg-HOLD.txt)
