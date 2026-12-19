# E9.12 • Reproduction and independent checks

**This packet qualifies a set of local calculations and exports for engineering review.** A clean rebuild reproduces a proposed design and its known limitations. Keep [the release gates](REVISION.md#release-review), [adverse cases](checks/adverse.csv), [commercial review](sourcing/README.md) and [blank inspection record](bench/first-article/record.csv) with it. Do not apply power, order boards or assign an assembly release from a passing script.

## What is pinned

* Use the complete Git history. Start with engineering baseline [E9.11](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/e4aad1ae2f2ed83d41227777c4aeb2936906b233) and sourcing review [09695a9](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/09695a99caf568877d6b26acf7d9ded55ee1a14d). The sealed E9 directory must resolve to `a576d0bf82674cf92384fe4c27f157e2b2beba29`. The [dependency list](tools/dependencies.git-blobs) pins 214 additional historical source, test, geometry and procurement inputs. The [manifest](SHA256SUMS) covers every product file except itself. Use the repository revision and [review index](../../reviews/CURRENT.md) to identify the manifest.
* [Build](tools/build.py) reconstructs the native project in scratch from the control, the [selection rules](tools/selection.py), [routing and topology](tools/timing.py) and [package definitions](tools/packages.py). [Populate](tools/populate.py) checks both inherited and new component fields, the exported schematic and placed board. The saved [part population](parts.json), [delta](delta.json) and complete native directory must compare equal to the rebuild. Modify the generator first. A hand edit to the board or plot will break parity.
* The software remains the [profile 7 control](../E9/SOFTWARE.md). The verifier checks image hashes, runs the actual host suites, compiles model code and exercises the inherited log, display and station checks. It makes no new embedded binaries and never opens a hardware port. The [bench adapter](tools/bench.py) binds separate temporary copies of the inspection tools to the E9.12 identity, two exact splits and new limits. Its tests cannot turn the empty physical record into a qualification.

## Reproduce in two clean worktrees

Use Linux x86-64, LF checkouts, a complete repository and private scratch outside the checkout. Allow multiple hours and several GiB including exports and logs. Every scratch path passed to a run must be absolute and absent. Set these paths in both shells.

| Name | Tested tools |
|---|---|
| On PATH | Bash, Git 2.39.5, GNU coreutils, diffutils, grep, sed, tar, gzip, Python 3.11.2 with assertions, G++ 12.2.0 with C++17, OpenSSL 3.0.18, time-zone data including America/Phoenix |
| `K9`, `PY` | KiCad CLI 9.0.9 and its Python 3.11 interpreter with matching pcbnew. Use the normal KiCad resources, fonts and writable user configuration. |
| `K10` | KiCad CLI 10.0.6 for the independent refill, parity, plots and drill checks |
| `CAM` | Python 3.13.5 with NumPy 2.2.4, Shapely 2.1.0, Gerbonara 1.6.3, Pillow 11.1.0 and ReportLab 4.3.1 |
| `NGSPICE` | ngspice 39 executable |
| Rendering | rsvg-convert 2.60.0 and Poppler 25.03.0 pdftotext and pdftoppm. Optional `RSVG` gives the executable and `POP` a wrapper accepting the Poppler command as its first argument. |

Set the tool variables to absolute executable paths before starting. Test the exact tool versions. The renderer, numerical libraries, compiler and compression libraries can affect the bytes. Match the recorded environment and investigate any difference. Never regenerate the manifest to get past a mismatch.

~~~bash
set -euo pipefail
export K9 PY K10 CAM NGSPICE
export JOBS=5 LANES=4 PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE PYTHONHOME PYTHONPATH PYTHONUNBUFFERED E910_REF
root=$(git rev-parse --show-toplevel)
candidate=$(git rev-parse HEAD)
rel=rev2/qualification/E912
work=$(mktemp -d)
git worktree add --detach "$work/one" "$candidate"
git worktree add --detach "$work/two" "$candidate"
cd "$work/one/$rel"
python3 -B tools/seal.py check
sha256sum --quiet -c SHA256SUMS
python3 -B tools/verify.py integrated "$work/pass1"
cd "$work/two/$rel"
python3 -B tools/verify.py challenge "$work/pass2"
python3 -B tools/verify.py compare "$work/pass1" "$work/pass2"
git -C "$work/one" status --short
git -C "$work/two" status --short
~~~

Both status results must be empty. Archive both `receipt.json` files, `inputs.sha256`, `support.sha256`, `products.sha256`, `control/normalized`, job logs and the comparison result. The sealed control driver normally uses E9.10 commit `2402935af858844291e6a80098c7eb924db0ef34`. A scoped offline mirror can identify a different local ancestor with `E910_REF` only when the E9.10 tree equals `df57ad0b23aa43ac29aba136e0addc989c912bec` and the historical checks still succeed. Compare the product tree and file hashes across mirrors. Local commit IDs can differ from published IDs if the mirror excludes unrelated history.

[Verification driver](tools/verify.py) refuses a dirty checkout, changed controls and missing or extra products. Each run extracts a fresh Git archive into an empty directory. Only the new CAD, code, population inputs and board map enter it alongside the pinned prior evidence. The published E9.12 analyses, photos, exports and caches are absent. The second run changes job order and hash seed, and adds adversarial checks. `compare` reopens the staged files and compares each inventory with the checkout. Elapsed times and logs can differ. `--generate` only prepares a development run and cannot count as either pass. The four maintained guides are sealed separately from the regenerated products.

## What to review

### Controls and population

1. [Historical replay](../E9/tools/verify911.sh) checks the E9.10 and E9.11 records, the full host transcript, 67 and 41 integrated observations, 9 and 64 PPS controls and the added 34, 35 and 80 challenge observations on pass two. [The alternate feedback control](../E9/bench/procurement/alternate.sh) must reproduce the original wide CSV after decompression.
2. The historical [assignment](../../reviews/B3-E9/3e4f6ba/PERSISTENT.md) runs in scratch. Its build, tests, margin calculation, 16 December plan and tests, and 17 December reconciliation and tests must all pass. Only the 17 December offers drive the preferred population. Earlier overlays remain controls.
3. [Selection evidence](tools/evidence.py) joins the 44 review groups to 57 sites, 51 consequential records, 108 document groups, the actual pin map, opening data, 367 fitted positions, 163 MPNs, both owner options, placements, supplier identity and dated quantities. The [receipt tests](tools/test_sourcing.py) reject malformed quantities, duplicate or ambiguous allocations, invalid sourcing and incorrect authority records. They use locally generated test credentials. No supplier or production signatures are generated.

### Native and physical checks

| Inspection | Evidence and interpretation |
|---|---|
| Electrical rules | [Full ERC](checks/all-erc.json) retains the single documented U153.7 unused PG to ground exclusion per [TPS22953 page 24](https://www.ti.com/lit/ds/symlink/tps22953.pdf#page=24). U152.7 is in use. [Project difference](checks/review/project.diff) changes the reference to the fitted device. The rule file is unchanged. |
| Board parity | [KiCad 9](checks/drc.txt) and [KiCad 10](checks/drc10.txt) check all enabled severities and schematic parity. Read the ignored categories printed by KiCad 10. Use the separate land, contact, aperture, drill, clearance and model reports. |
| Fabrication | [Controlled plotter](tools/cam.sh) reads the 15-entry HOLD archive back, subtracts holes and reconstructs plated interfaces. [Independent refill](tools/crossplot.sh) runs in another directory. Require zero opens, shorts, unmatched points or unclassified copper in [9](checks/ipc.json) and [10](checks/diagnostic-10-HOLD.json). [The original three L3 slivers](checks/diagnostic-10-polygons.json) must still be detectable in the baseline control. |
| Specimen and fit | Review [native positions](checks/review/positions.csv), [pin differences](checks/review/pins.csv), both faces, [37 comparison and fit views](checks/review/index.json), [3D clearances](checks/solids.csv), [probe directory](checks/probes.csv) and [printed openings](checks/pad-audit.csv). Contact coordinates and orientation must match the factory preview. The views and 3D proxies cannot establish reel rotation, yield, solder quality or the actual case fit. |
| Document integrity | [Schematic checks](tools/drawings.py) cover 21 sheets, 40 probes and six stale-data controls. The PDF adds searchable ActualText for 89 hidden Unicode words in the KiCad export. [Visual verification](tools/visual.sh) compares all 21 rasterizations to the direct export and checks 22 assembly pages. [Interface tests](tools/ports.py) cross-check the XML, physical contact coordinates and D-356 records, including repeated and common lands. |

The [assurance map](pcb-review.toml) selects the full logger and all supporting inputs. The workflow reference is [pcb-design-assurance f452162](https://github.com/tranquilWorks/pcb-design-assurance/tree/f4521622005db5e236938035d44877eaf09a3184). With that repository checked out separately at `$ASSURANCE`, inspect the exact mapped selection with the following command.

~~~bash
python3 "$ASSURANCE/tools/kicad-review/product.py" --repo "$root" \
    --config "$rel/pcb-review.toml" --rev "$candidate" \
    --base 09695a99caf568877d6b26acf7d9ded55ee1a14d \
    --out "$work/selection" --plan-only --all
~~~

The baseline has no such board map. The official plan selects one board and renders zero packets. The container renderer requires access to its pinned image and engine. The native [change reviewer](tools/change_review.py) separately compares the two actual KiCad revisions, sheets, films, contact lists, surfaces, routing, models and plotted differences. Its artifacts are native review products. They confer no Docker, KiBot, independent engineer or production signoff.

### 5 V numerical sensitivity

Each full run retains the original 13,664 stimulus and corner identities. For each resolution or capacitance change, all 13,632 expected passes must pass and all 32 unprepared hard connections must fail. [Summary](checks/regulator/summary.json) uses the 4.90 and 5.10 V limits for reserves. The [limiting-case report](checks/limits.md) also subtracts the internal 0.5 mV guard. Preserve the raw stimulus IDs and unrounded values when comparing cases.

| Grid | Low reserve, mV | High reserve, mV | Least FB ripple, mV | Least regulated off-time residual, ns |
|---|---:|---:|---:|---:|
| [Issued steps](checks/regulator/fullIssued.csv.gz) | 6.0154 | 9.5935 | 13.7282 | 1.8178 |
| [Half steps](checks/regulator/fullHalf.csv.gz) | 5.4668 | 9.8006 | 13.6959 | 1.8040 |
| [Extended C](checks/regulator/fullCap.csv.gz) | 5.9171 | 8.1173 | 13.7259 | 1.7444 |

Per-case changes can exceed the change between global extrema. Check [the paired trials](checks/regulator/before-after.csv), [cycle limits](checks/regulator/extremes.csv) and [shifted phases](checks/regulator/ramp-phase.csv). The off-time residual is numerical. The time resolution, input and current-sense tolerances, real delay and parasitics matter at this scale.

* [Distributed results](checks/regulator/split-summary.json) retain 10,561 cases. Of these, 9,213 are the admitted combined tests. The other 1,072 prior models, 72 fast transfers and 204 fast edges contain adverse controls. The four upstream nodes span 4.918986–5.094800 V in the admitted set and the minimum FB ripple is 13.16743 mV. Require the 13 mV guarded threshold including uncertainty. Inspect the 224 paired takeoff cases. The older design reaches 5.100248 V at L121.2 and misses 26 guards. The new design reaches 5.092364 V or less at that terminal on the paired set.
* [Independent AC reconstruction](checks/regulator/terminals.csv) checks the passive matrix against the integration kernel. [PWM harmonics](checks/regulator/harmonics.csv) and the [additional pin sweep](checks/power/PWM-ports.csv) check edge excursions, RMS and interval integrals. [Fine-step and Fourier comparisons](checks/power/PWM-convergence.csv) provide a numerical check on the selected extrema. They retain idealized input impedances and no package-specific ringing guarantee.
* [TDK dynamic response](checks/power/TDK-dynamic.json) exercises seven pairings of individual C(V) curves on 336 switching cases. Python integrates the chart and compiled code inverts charge on each capacitor separately. [Independent readback](tools/challenge.py) recomputes charge and stored energy from tabulated endpoints with separate quadrature, checks curve assignment, re-evaluates terminal limits and rejects modified rows. Typical curves and synthetic aging cannot certify lot limits.

### Other coupled checks

Use the [positive margins](checks/margins.csv) and [failing hypotheses](checks/adverse.csv) side by side. Each refers to its own raw file and record. These are model-dependent bounds, with deliberate overlap between suites. Counts do not represent independent statistical samples.

* [Startup and protection](tools/branch_spice.py) use ngspice plus separate timing, winding, pickup, diode, loss and fuse screens. Check [the protection results](checks/protection/D101.json), [pickup summary](checks/protection/pickup.json), [loaded power limits](checks/power/load.csv) and [brownout timing](checks/power/restart.csv). A DC headroom test cannot certify SOA or repeated pulse life.
* [3V3 releases](checks/power/shed-summary.json) include first-cycle, phase, ringing, trace inductance, interconnect and delay challenges. The stricter R153 test retains prior overshoot controls. Measure all later controller pulses as well as the first one. [Repeated GNSS duty](checks/power/FMR-periodic.csv) distinguishes first startup from periodic retention. Compare against empty, leaky and precharged hardware after supplier pulse review.
* [Sensor studies](checks/sensors/paths.json) separate the chosen transient surrogate from the wider controller study. [Installed pressure](checks/sensors/drive.csv) includes the line, loaded signal, extra source loss, contact resistance, shared current and post-trim thermal error. The independent readback solves back to the sensor pin and checks both error budgets. [Fault injections](checks/sensors/station-controls.csv) must remain rejected.
* [Display](checks/display/summary.json), [USB process](checks/lines/process-gates.csv), [VBUS](checks/inputs/service.json) and [flex](checks/inputs/summary.json) retain unsuccessful peer, termination, process, unplug and leakage assumptions. Compare them with the [installation limits](REVISION.md#harness) and the [commissioning procedures](bench/first-article/ITP.md).
* The independent readback also joins native XML, both BOMs and both placement sets, verifies exact protected parts and all workload cases, rechecks the split pair, package fit, contact faces, component quantities, negative controls and blank physical record. Pass two perturbs every factory MPN, angle, schedule identity and annual quantity on both splits. Both passes must rebuild the same complete evidence.
