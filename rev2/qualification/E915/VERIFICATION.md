# Bounded E9.15 verification • HOLD

From a clean checkout start in `rev2/qualification/E915`. Use Python 3.11+, Git, OpenSSL and the [host environment](../E912/VERIFICATION.md#reproduce-in-two-clean-worktrees) for the compiled inspection fixtures. Keep the whole repository including the frozen trees. All jobs here are offline. Run the following readback first on the completed revision.

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c SHA256SUMS
timeout -k 5 600 python3 -B tools/verify.py
~~~

The readback verifies the SHA-256 inventory, incoming handoff blobs, five previous trees, held package and nested NC/CAM members, ledger, component bindings, 12 rows, full control, each solver group and every phase. It checks the ITP/ATP text against the blocked forms, both provisioning bundles, evidence helper, gauge returns, price controls, traveler startup and local links. No hash of a document is stored inside itself. The [result](../../reviews/B3-E9/3747ddd/RESULTS.md) pins this inventory.

## Test matrix

One E914 baseline readback passed before changes. The [job log](checks/jobs-HOLD.csv) preserves failed development attempts and the corresponding corrections through the last numerical checks. Times are UTC on 19 December 2026. Jobs overlap. The final dry checks below run with discarded records and temporary keys. Do not substitute dry data for physical captures. No supplier traffic or hardware operations occur. A valid record can only reach manual review. Duplicate identity, order, timing, raw-record, review, signature and retest controls remain active.

~~~bash
for test in setup sequence routine-check challenge integrated; do
  timeout -k 5 600 python3 -B tools/bench.py "$test"
done
python3 -B operator/evidence.py test
python3 -B tools/gauges.py
python3 -B tools/power_report.py
python3 -B tools/factory.py
~~~

Read [representative refusal log](checks/sequence-HOLD.txt), [routine checks](checks/routine-check-HOLD.txt), [adversarial fixtures](checks/challenge-HOLD.txt) and [integrated checks](checks/integrated-HOLD.txt). Fresh nonces, dates and signatures can change log digests on rerun. Compare outcomes. The seven generated forms are compared byte for byte by each inspection command. To regenerate in a disposable checkout use `python3 -B tools/bench.py --write`. The adapter checks the frozen sources before applying scoped edits.

## Optional focused power or header reproduction

Use the [matching E914 export instructions](../E914/VERIFICATION.md#reproduce-the-focused-jobs-only) through the native, cam and crossplot jobs in disposable scratch only if the exact existing export is unavailable. Keep the original E913 checkout clean. The controlled `board/evidence/board.json` SHA-256 is `18d74221de90e191eee006df5ab17aa1f1202fcdc19fe14e985a3919ccb96ebd`. All ten [replay hashes](../../reviews/B3-E9/66abbcd/controlled-replay-HOLD.json) must match. Use the same compiler flags, KiCad 9.0.9 and 10.0.6 toolchain, CAM Python environment with Gerbonara 1.6.3, Shapely 2.1.0 and NumPy 2.2.4. Define absolute `CAM` Python and `board` export paths. Each group uses an unused destination outside the repository. Select the relevant groups only.

~~~bash
E="$PWD"
B="$(cd ../E913 && pwd)"
w=$(mktemp -d)
timeout -k 5 600 "$CAM" -B tools/headers.py "$board"
for group in match corners reserve poly isolate small challenge refine legs; do
  ( cd "$B" && timeout -k 5 600 "$CAM" -B "$E/tools/timing.py" "$w/$group" "$board" "$group" )
  for file in cases-HOLD.csv phases-HOLD.csv solver-HOLD.json; do
    cmp "$w/$group/$file" "$E/power/$group-$file"
  done
done
~~~

The same inputs and executable versions are required for byte comparison. Investigate any drift before reliance. No production file is selected by these commands. The controlled CAM hash and the source, parent meter and instrumentation hashes are recorded in the group JSON. The observer variants add basic measurements, delayed PG, then detailed trace extrema. The separate-leg trial supplies individual capacitance, resistance and inductance via the recorded environment while preserving the distributed terminal solver. `tools/power_report.py --write` and `tools/factory.py --write` regenerate derived tables from sealed evidence. `tools/headers.py "$board" --write` and `tools/gauges.py --write` regenerate hole data and the unfilled return sheet. Never auto-reseal a mismatch.

No new fitted part, PCB, netlist, route, render, production image or manufacturing configuration was issued. Earlier DRC, ERC, artwork, logic, timing and qualification evidence retain their original scope. No full campaign was repeated. Any selected ECO requires synchronized sources, CAD, model, BOM, placement, plots, assembly split, firmware compatibility, RFQ, DRC/ERC, parity, assembly and independent scoped verification before signoff. All physical gates remain pending.
