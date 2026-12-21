# GR86 Rev 2 · E9.19 review and reproducible checks

Start with the [assignment](../PERSISTENT.md) and [review](../INDEPENDENT.md). All tests target the historical candidate at [7459032](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/74590327284b6c1cb43ce57abe78d63b55b50256). **An exit code of zero reproduces the observed defects and controls.** None of these checks grants release authority.

## Replay from a trusted historical checkout

The kit runs in place on the handoff branch. From the repository root run these commands with Python 3.11+, GNU C++17, OpenSSL, KiCad 10 and ngspice on PATH plus the repo's host-test dependencies. Use absolute paths for K10 and NGSPICE overrides. Use an external executable TMPDIR. The work uses disposable host files. Neither a device nor real station credentials are needed.

~~~bash
set -euo pipefail
REVIEW="$PWD/rev2/reviews/B3-E9/7459032/replay"
(cd "$REVIEW" && sha256sum --quiet -c MANIFEST.sha256)
git merge-base --is-ancestor 74590327284b6c1cb43ce57abe78d63b55b50256 HEAD
test "$(git rev-parse HEAD:rev2/qualification/E919)" = 24ba8b90e13b5f88a58c4e3de988a619a30927ac
test "$(git rev-parse HEAD:rev2/qualification/E9)" = a576d0bf82674cf92384fe4c27f157e2b2beba29
test "$(git rev-parse HEAD:rev2/qualification/E912)" = 9a0c5783ab2cbd8fff2ad932e291db378d6af21d
git diff --quiet HEAD -- rev2/qualification/E9 rev2/qualification/E912 rev2/qualification/E919
cd rev2/qualification/E919
unset PYTHONOPTIMIZE GR86_I05_CUSTODY
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS
python3 -B recorder/dropouts.py
python3 -B "$REVIEW/replay.py"
python3 -B "$REVIEW/tests/factory_repro.py"
~~~

For a mirror with different Git IDs, verify the original upstream commit and matching candidate tree `24ba8b90e13b5f88a58c4e3de988a619a30927ac` before adapting the Git check. The replay also reads the E9 station and E912 route inputs, so keep those at the reviewed revision.

Select one or more groups by name, for example `python3 -B "$REVIEW/replay.py" logger gnss gain transient`. The other groups are `archive`, `cad`, `r128` and `en`. CAD uses a disposable project copy. The two shunt probes use the same series resistance in the modeled branch and measurement denominator. The inspection check uses a function-level adapter for A03. The optional full staging mode in that individual script was not run.

## Additional model sweeps

The focused reproductions above run independently of the longer sweeps. To regenerate the paired comparisons and the 3,072 transient cases, from the same E919 directory run the following commands.

~~~bash
OUT="$(mktemp -d)"
python3 -B "$REVIEW/extra/pairs.py"
python3 -B "$REVIEW/extra/trial.py" "$OUT/rails"
~~~

The CSV files in `evidence` contain 1,024 rows per nominal C170 value. Identify a simulation by both its filename and row ID. The 'rail_screen' column uses the project's existing margins. The 10 ns grid is a sensitivity sweep. The smaller 2.5 ns replay checks selected boundary cases. The pairs output lists nominal C170 in pF, low R153 in ohms, hot gain in dB at the corresponding high resistance, then four cold high-side margins in mV. These cover 8 and 12 µF in that order, with 1,000 then 500 ppm additional drift at each capacitance. The 500 ppm trial is an improvement target whose feasibility needs evidence.

`replay.log` captures the focused run. The original worker cases, factory counts and additional studies are in `evidence`. Use `sha256sum -c MANIFEST.sha256` from this folder to check the kit. Run the repository's own pinned qualification workflow separately for any successor.
