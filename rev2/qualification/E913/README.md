# GR86 Rev 2 • B3-E9.13 engineering candidate

**Manufacturing, procurement and vehicle use remain on HOLD.** Start with the [decisions and remaining gates](../../reviews/B3-E9/918be7e/RESULTS.md). The [power review](checks/power/README.md) identifies a credible current-limit corner at the allowed writing load. No part was changed to resolve that risk and no lower operating rating was assumed.

## Review the product

* Open [GR86_Rev1.kicad_pro](cad/GR86_Rev1.kicad_pro) in KiCad 9.0.9. The legacy project filename and E912 package IDs retain the established library paths. The board legend and fitted engineering fields identify E9.13. Keep [parts](parts.json), the [generator delta from E9](delta.json), [pin map](checks/pin-map.csv) and [native electrical netlist](checks/native.xml) together.
* Compare [D501 and J701](checks/placement/D501-HOLD.png) and [C532](checks/placement/C532-HOLD.png) on both sides. The [E9.12 differential](checks/placement/scope.json) lists the altered segments, new return via, moved sites and unchanged zone definitions. [Controlled films](checks/plots-HOLD.zip) and [assembly geometry](assembly/layout-HOLD.glb) are diagnostic review material. Visual package proxies cannot establish real tool access.
* Use the [supply review](sourcing/README.md) to select the matching BOM, CPL, manual operations and owner list. All factory paths require JLCPCB. The preferred variant has 366 placements plus owner U401. C407 is the only permitted exception after evidence and approval. The five new library identities come from the dated review. Two authenticated IDs, live listing checks and a complete quote remain outstanding.
* [E9.12](../E912/README.md) stays sealed. The two products share E9.11 base assets, established native libraries, unmodified electrical model inputs and software. [File origin and digest comparison](../../reviews/B3-E9/918be7e/changes.csv) identifies byte-identical assets and fresh exports. The older review PDFs, pass results and bench forms retain their previous identities. There is no E9.13 qualification release.

## Reproduce the focused checks

For inspection without rebuilding, run `python3 -B ../../reviews/B3-E9/918be7e/verify_focus.py` from this directory at the published revision. Use a complete, clean checkout. The verifier reads the committed evidence and does not perform qualification.

The following is the scoped regeneration recipe for a separate writable checkout. Use the [pinned E9.12 tools](../E912/VERIFICATION.md#reproduce-in-two-clean-worktrees), set `PY`, `CAM`, `K9`, `K10` and `RSVG`, and enable Python assertions. KiCad 9.0.9 is the controlled plotter. KiCad 10.0.6 independently refills and reconstructs connectivity. CAM uses Python 3.13.5, Gerbonara 1.6.3, Shapely 2.1.0 and NumPy 2.2.4. Use rsvg-convert 2.60.0 and DejaVu Sans for the crop sheets. Use scratch outside the checkout. Each job has a ten-minute cap. The recipe does not call the qualification runner.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
root=$(git rev-parse --show-toplevel)
review="$root/rev2/reviews/B3-E9/918be7e"
scratch=$(mktemp -d)
board="$scratch/board"
pcb=cad/GR86_Rev1.kicad_pcb
cd "$root/rev2/qualification/E913"
run_focus_job() { timeout -k 5 600 "$@"; }

# Recreate the two pre-edit errors on an isolated prior board.
mkdir -p "$scratch/pre/evidence" "$scratch/gen"
cp -a ../E912/cad "$scratch/pre/"
sed -i 's/"pth_inside_courtyard": "ignore"/"pth_inside_courtyard": "error"/' "$scratch/pre/cad/GR86_Rev1.kicad_pro"
run_focus_job "$K10" pcb drc --severity-all --all-track-errors --schematic-parity --refill-zones \
  -o "$scratch/pre/before.txt" "$scratch/pre/$pcb"
test "$(grep -c '^\[pth_inside_courtyard\]' "$scratch/pre/before.txt")" = 2

# Generate into scratch and reject drift from the checked-in candidate.
run_focus_job "$PY" tools/build.py "$scratch/gen/cad"
diff -rq "$scratch/gen/cad" cad
cmp "$scratch/gen/parts.json" parts.json
cmp "$scratch/gen/delta.json" delta.json
run_focus_job bash tools/native.sh "$board"
cmp checks/pins.json ../E912/checks/pins.json
run_focus_job bash tools/cam.sh "$board"
run_focus_job bash tools/crossplot.sh "$board"
(cd "$scratch/pre" && run_focus_job "$PY" "$board/extract.py")

run_focus_job "$CAM" tools/lands.py "$board"
run_focus_job "$PY" tools/drills.py "$board"
for item in fmr connectors process tdk_fit; do
    run_focus_job "$CAM" "tools/$item.py" "$board"
done
run_focus_job python3 -B tools/ports.py
run_focus_job "$K9" pcb export glb --no-dnp --force -o "$scratch/layout.glb" "$board/$pcb"
run_focus_job "$CAM" tools/solids.py "$scratch/layout.glb" "$board/evidence/board.json"
run_focus_job "$CAM" -B tools/artwork.py "$board"
run_focus_job "$CAM" -B tools/layout.py "$scratch/pre" "$board"
run_focus_job "$CAM" -B tools/crops.py "$scratch/pre" "$board" "$scratch/crops"

for item in sourcing market test_sourcing; do
    run_focus_job python3 -B "tools/$item.py"
done
run_focus_job python3 -B tools/supply_readback.py "$board"

# Use only matching geometry. The preceding artwork gate controls TDK reuse.
run_focus_job "$CAM" -B "$review/replay_u121.py" "$scratch/power-focus" "$board"
cmp "$scratch/power-focus/u121.json" checks/power/u121.json
run_focus_job "$CAM" -B tools/current_mode.py "$scratch/current" "$board"
run_focus_job "$CAM" -B tools/edge_resolution.py "$scratch/boundary" "$board"
sha256sum --quiet -c SHA256SUMS
run_focus_job python3 -B "$review/verify_focus.py"
~~~

For a control replay alone, use `cd ../E912` from this product directory and run `"$CAM" -B "$review/replay_u121.py" "$scratch/control" "$E912_BOARD"` with a matching, previously generated E9.12 native and CAM directory. Compare the result to [u121-issued.json](../../reviews/B3-E9/918be7e/u121-issued.json). Do not substitute E9.13 geometry. No previous campaign is needed for the E9.13 recipe.

[The local fill step](tools/local_fill.py) first requires a complete native refill. It retains the new geometry beside the two edits. At remote portions of the two GND_OUTER_RETURN polygons it requires the reviewed vertex fingerprints and at most 5 µm of chord error between matched endpoints, then preserves the issued vertices exactly. Other polygons are untouched by this step. Unreviewed changes fail. A manual refill can alter these chords. Regenerate from source and recheck [all electrical films](checks/film-delta.csv) before comparing any resaved board.

The [artwork gate](tools/artwork.py) compares all copper, masks, paste, outline, drilled features, component identities and pin connectivity. It reuses only two historical TDK numerical inputs after confirming unchanged geometry across the sheet window and model source hashes. See [reuse details](checks/power/reuse.json). The old split solver is imported for the focused cases only. Its historical campaigns and control files stay with E9.12. A successful exit from this recipe still requires inspection of current limiting, physical gates and supplier terms.
