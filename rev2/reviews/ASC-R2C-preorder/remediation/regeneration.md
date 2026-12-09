# Make verification follow the board that will be ordered

R2C’s normal replay copies the issue, regenerates several outputs, and returns the CAM comparison status. It also reads a saved supplier catalog. A successful exit can coexist with the known 5 V failure. Update the **candidate’s** normal entry points so results are bound to its actual geometry, parts and revision. Keep the R2C failing inputs as regression controls.

| Source of stale results | Change in the implementation branch | Qualification of the change |
|---|---|---|
| `tools/power_transient.py`, `tools/system_models/regulation.py`, `tools/power_screen.py` | `simulate()` has fixed L, C and feedback-network values. Its standalone fitted-parts guard is bypassed on import. Bind candidate designators/nets/values to exported CAD and exact-part characteristics, including changed passives and the excitation input load. Retain a named, frozen R2C fixture. | Change one candidate value in a disposable input. The normal replay must change the matching model input/results or fail clearly on an unsupported topology. Exercise both edge limits, corner coverage and the downstream reset gate. A missing case fails the local check. |
| `tools/export.py`, `tools/assurance_inputs.py`, `tools/check_unnumbered_pads.py` | Replace the fixed 340-placement and 1,088-net expectations with independently reviewed, revision-specific part/net change expectations. Compare complete sets and every physical pad, including repeats. Declare owner-install and DNP references explicitly in source. | R2C must reproduce its original counts. A deliberate dropped factory designator, extra copper ring, wrong net or partly miswired repeated pad must fail. The candidate BOM/CPL/copper diff must explain each intended change. |
| `tools/factory_stencil.py`, drawings, review manifest and firmware | Derive U401’s paste coordinates from orientation and placement if it moves. Update candidate paths in `pcb-review.toml`. Update the native board mark, service-artwork check, title blocks, first-article forms, source package and image identification. Keep R2C firmware/device compatibility explicit. | Native and factory films must differ only where the documented factory process requires. Verify every removed paste deposit belongs to U401. Verify schematic, board, drawings, preview, firmware boot/GR1 and README agree on their board/profile/harness mapping. |
| `tools/assurance_inputs.py`, `tools/power_paths.py`, `tools/catalog.py` | Carry the actual reviewed criteria, original observations, finished stack tolerances and exact MPN/quantity metadata into the run. Print computed thicknesses instead of the hardcoded R2C description. Use a fresh dated catalog for an order decision. | Dimensional and stock changes must propagate to rail margins, allowances and cost. Report unverified fields or unknown lifecycle/allocation explicitly. Attach JLC’s accepted BOM/stack separately when obtained. |
| `tools/replay.sh`, `SHA256SUMS`, firmware build | Stage candidate inputs in fresh directories and regenerate each CAD/firmware output claimed by the package. Make the local-design verdict fail on failed normal electrical limits, missing required cases, unchecked resets, native/film mismatch or missing newly generated outputs. Report physical, formal and supplier holds separately so they cannot accidentally turn green. | A known electrically failing board must return a failed electrical verdict even when CAM passes. A correct offline candidate can have a verified design package with an explicit production hold. Compare archived and editable firmware builds, hash final deliverables, and verify the published manifest from a clean checkout. |

## Command sequence

Run from the repository root in the populated implementation checkout. First implement the entry-point changes above. Export the KiCad and ngspice executable paths named in the [R2C replay instructions](../../../ASC-R2C/README.md). The pinned reference setup uses KiCad 9.0.9 and 10.0.6, KiCad 9 `pcbnew`, ngspice, plus the CAM/PDF dependencies listed in that README. Use the pinned Arduino CLI, Arduino-ESP32 3.3.6 and vendored NimBLE 2.3.6 for the matching firmware. Record any tool-version change and demonstrate it on the old input.

```sh
candidate=rev2/ASC-R2D
run_dir=$(mktemp -d)
(
  cd "$candidate" || exit
  python3 tools/export.py manufacturing --kicad-cli "$KICAD_CLI" &&
    python3 tools/catalog.py manufacturing/by-designator.csv "$run_dir/catalog" production/factory-catalog.json &&
    bash tools/replay.sh "$run_dir/replay"
) &&
  bash firmware/rev1/check.sh &&
  bash firmware/rev1/build.sh
```

The current replay expects the target `$run_dir/replay` to be absent. Its generated package lands at `$run_dir/replay/issue/`. Have the candidate workflow collect verified outputs from there and surface the electrical verdict. On machines without catalog access, run electrical/CAD work using a labeled cached snapshot and refresh the commercial screen before quoting.

Generate the separate assurance input and audit the new candidate under the corrected/pinned checker. `$KICAD9_BIN_DIR` and `$KICAD10_BIN_DIR` below are the binary **directories** containing the respective `kicad-cli` executables. `$run_dir/assurance` and `$run_dir/audit` are fresh paths.

```sh
(
  cd "$candidate" || exit
  python3 tools/assurance_inputs.py "$run_dir/assurance" "$KICAD9_BIN_DIR" "$KICAD10_BIN_DIR" &&
    pcb-assure audit --project "$run_dir/assurance/inputs" --out "$run_dir/audit"
)
```

Record the audit exit code and its findings. Verify any evidence bundle it produced with `pcb-assure verify-evidence --run "$run_dir/audit"`. Check the positive baseline and mutated negative fixtures described in the [assurance instructions](assurance.md). Rebuild the *new* source archive independently with the same toolchain, compare the image digests to the editable-source build, then recompute `SHA256SUMS` for the final issue and verify with `(cd "$candidate" && sha256sum -c --quiet SHA256SUMS)`. Include the R2C→R2D native, firmware, cost and output comparisons, the local verdict, and external evidence status at the candidate’s top-level README.

[Return to the implementation handoff](../REMEDIATION.md)
