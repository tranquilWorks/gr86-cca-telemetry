# Start here · next revision after 4add210

**Keep E9 on engineering hold.** Implement every locally actionable item below. Return the corrected candidate, the test results and any decisions that require supplier data or actual hardware. This handoff covers the [independent review](README.md) of [4add210](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/4add2103da6b975fb8aa2f303ef913f2ef345d9a) on `design/asc-r2d-e9`. It includes no production changes, orders or release authorization.

## Run order

1. **Record the starting point.** Use the current branch tip. Compare later changes to the reviewed commit before reapplying a remedy. Preserve valid intervening work. Work in a complete checkout with the pinned tools. Run the unmodified reference probes below. Copy [ACTIONS.csv](ACTIONS.csv) to the successor's evidence folder and track all 20 review items there. The IDs are local to this review, independent of older numbered issues.
2. **Isolate the one known PCB correction.** Land H1 separately so the single electrical delta can be audited. Open H2 and S1–S2 immediately. Prepare both supplier cases. Keep alternate routing and stack changes out of the selected artwork until the process decision. If a reply is missing, finish the baseline correction, prepare the alternative separately and continue all independent work.
3. **Work in parallel.** P1–P4 define the permitted power envelope and measurement method. C1–C2 and Q1–Q2 cover the station and first-article evidence. T1–T2 and D1–D2 cover live and recorded telemetry. Reconcile shared files such as the logger sketch, trip decoder and acceptance templates after integrating the changes. Do not lower a requirement to make a test pass.
4. **Rebuild from source.** Finish H3, V1 and V2. Issue new review plots with the hold intact. Do not reuse a negative control, quoted variant or pre-change artifact as a build release. S3 remains an operator and first-article task after approval.

| Instructions | Required outcome |
|---|---|
| [H1–H3 · PCB and CAM](Hardware.md) | U153.7 grounded, U152.7 intact, intentional ERC conflict explicitly reviewed, verified native delta, process-specific stack, clearance and USB decisions. |
| [P1–P4 · Power](Power.md) | Bound simultaneous loading and heat, include the intended antenna option, correct the F1 model, separate steady leakage and ramp current, verify supervisor margins. |
| [C1–C2 and Q1–Q2 · Station and inspection](Station.md) | Validate unshunted operation and actual persistence, reject incomplete timing coverage and contradictory measurements, preserve manual sign-off. |
| [T1–T2 and D1–D2 · Telemetry and screen](Telemetry.md) | Trustworthy clock joins and same-epoch retractions, coherent lap data and measured 20 Hz distinct pressure changes. |
| [S1–S3 · Repeatable production](Production.md) | Costed 25-unit lots twice yearly, U401-only owner work by default, fit and fixture review, qualified small build before batch approval. |

## Baseline reproduction

Use Bash, Python 3.11+, a C++17 compiler and a Python environment with KiCad 10 pcbnew for the two sense probes. Use a trusted working tree. Run the commands below from the root with a clean copy of the reviewed design. If the design has advanced, supply a separate checkout of 4add210 as `baseline` and retain the current review directory. The handoff itself is newer than 4add210.

```sh
set -eu
review="$PWD/rev2/reviews/B3-E9/4add210"
baseline="$PWD/rev2/qualification/E9"
results=$(mktemp -d)
(cd "$review" && sha256sum -c SHA256SUMS)
(cd "$baseline" && sha256sum -c SHA256SUMS)
bash "$review/replay.sh" "$baseline" "$results"
for probe in "$review"/probes/*.py; do
    name=$(basename "$probe" .py)
    test -s "$results/$name.txt"
    diff -u "$review/evidence/$name.txt" "$results/$name.txt"
done
```

The reference run reproduced all nine outputs. A successful replay includes deliberate failures and demonstrates reproducibility only. Investigate toolchain-dependent differences. If either sense probe was skipped, set `PCB_PYTHON` and rerun. The supplied probes use source extraction and baseline assumptions. In particular `probes/power.py` expects U153.7 to be open. It must cease to match after H1. Port each case into maintained candidate tests with explicit assertions for the corrected behavior, then retain the originals as historical controls. Preserve raw failing inputs so future tests cannot silently stop exercising the same path.

## V1 · Rebuild identity and run the integrated regression

- Follow [VERIFICATION.md](../../../qualification/E9/VERIFICATION.md) and [SOFTWARE.md](../../../qualification/E9/SOFTWARE.md) in the successor. Use clean, isolated outputs because several scripts regenerate files. Pin Arduino CLI 1.3.1, ESP32 core 3.3.6, vendored NimBLE 2.3.6 and the two target-specific build configurations. Build the logger and display from the tested source. Regenerate the full source inventory, compile and memory reports, application and partition hashes, station identity and traveler. Check the board profile, partition bounds and 64-bit logger source ID in the image against the recomputed digest.
- Correct the stale 871,779-byte logger figure in SOFTWARE.md. The previous build log reports 872,311 bytes. Use the next compiler report for both targets. Distinguish program use, image file length, partition size and RAM. Remove stale cross-references to prior limits or identities in release summaries.
- Run the host suite with assertions enabled and fresh outputs, then the independent regression cases, build checks and native verification. Inspect every generated diff. Include the updated measured-input schema, decoder compatibility tests, adverse cases and representative end-to-end recordings. Log tool versions, command, exit status, observed values and artifacts. A missing tool or test is pending. Keep synthetic data out of physical acceptance records.
- Recheck native CAD and CAM after the final merge. Recreate the schematic and visual packet. Inspect all sheets, front/back assembly, mask, paste, drills, layer order, annotation, connector orientation, fitted bodies and trace-to-pad geometry. Rebuild SHA256SUMS last and verify it from a clean checkout. Archive any diagnostics and unresolved exclusions explicitly.

## V2 · Return one auditable decision record

For each action supply the tested revision, changed files, baseline symptom, corrected result, positive and negative controls, evidence paths, remaining limits and the owner of any missing decision. Use separate local and external states in the copied checklist. A local pass can coexist with pending measurement. Avoid marking the whole row complete when only one proof exists.

- **Review candidate.** Publish one current index entry linked to the candidate and evidence. Distinguish old design data, the corrected baseline, optional stack/routing experiments, fixture data and final images. Include a short change summary, feature and limitation changes, and precise remaining holds. Keep checkout-relative links usable.
- **First-article decision.** Require a defined and defensible test envelope, reviewed H1 and final artwork, supplier DFM and pricing, exact materials, fit disposition, controls and funded prototype scope per I01. Keep unresolved items visible. Once separately approved, build a small instrumented lot to obtain physical evidence.
- **Production decision.** Require the serialized [ITP](../../../qualification/E9/bench/first-article/ITP.md) and [ATP](../../../qualification/E9/bench/first-article/ATP.md) records, independent review, accepted cost and repeatable allocations before 25. Preserve passive CAN verification, USB orientation/backfeed/TDR checks, SPI margins, installed loom and sensor calibration, camera rate, retention, thermal and storage-cut tests. A normal crank reset is acceptable. Require unattended recovery with accurate missing coverage or an explicitly unknown duration. Keep protective fault latching separate.

No external reply or physical test can be created by a host simulation. Record the exact evidence needed when those gates remain open and complete the rest of the revision.
