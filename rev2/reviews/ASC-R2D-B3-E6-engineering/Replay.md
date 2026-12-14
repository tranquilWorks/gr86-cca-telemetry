# Reproducing the E6 review

Run from a clean extraction on Linux with Python 3.11 or newer, assertions on, and GNU sha256sum. The first command validates the packet. The last command returns 2 while the manufacturing evidence is incomplete.

    sh tools/check_packet.sh
    python3 -B tools/gate.py forms

Use a second extraction for regeneration. The KiCad project is the source. KiCad and ZIP timestamps, generated identifiers and host test durations can change. Compare semantic results before refreshing any hashes. Preserve the signed returns and existing baselines separately.

## Plots and geometry

Set K9 to the KiCad 9.0.9 CLI, PCB to its pcbnew Python interpreter, CAM to Python with NumPy, Shapely 2, Gerbonara and ReportLab, and NGSPICE to the ngspice binary. Use absolute paths and place KiCad CLI 10.0.6 and Poppler on PATH. Use a clean shell without simulation or resume overrides.

    kicad-cli pcb drc --schematic-parity --refill-zones --format json -o evidence/drc.json cad/GR86_Rev1.kicad_pcb
    sh tools/replot.sh "$K9" "$PCB" "$CAM"
    for face in top bottom; do pdftoppm -scale-to 1600 -png cam/drawings/assembly-$face.pdf evidence/$face; done
    "$CAM" tools/geometry.py
    python3 tools/travelers.py new-forms
    python3 tools/station.py
    for t in routes paths engineering branch distribution field inspect_cam process pair bounds oil service_maps compare; do "$CAM" tools/$t.py E6; done
    python3 tools/sensor_limits.py
    python3 tools/docs_check.py
    python3 tools/values.py
    python3 tools/rules6.py

Geometry scripts use the supplied forms for identical designs. Retain the originals and reconcile any changes before using new forms. The geometry checker rejects any change to frozen class, switch, parallel-run and corner evidence. The board, netlist, factory plots, placement and firmware identities are separately bound. Firmware source and the four service images are unchanged from E5. The original rebuild transcript is retained and the source ID and image hashes are checked again.

## Electrical replay

    g++ -O3 -std=c++17 power/passives.cpp -o power/passives
    JOBS=12 python3 power/design.py fullE6 34800,43200,560,1330,15800,2,220,66,15
    python3 power/envelopes.py
    python3 power/envelopes.py --extended
    python3 power/envelopes.py --refine
    python3 power/asymmetry.py
    python3 power/dem_test.py
    (cd power && LEGS=2 LOAD_DELAY_NS=0 "$CAM" dense.py)
    python3 power/port.py
    sh tools/front.sh
    python3 tools/thermal.py
    python3 tools/comparison.py
    python3 tools/power_check.py
    "$CAM" tools/report.py

The historical fields of power/issued are retained only for provenance. Each run derives acceptance from the stimulus and current solver outputs. history contains the previous failures and the final design trial for direct comparison. The integration sweep changes the numerical method while preserving the control equations. Physical scope analysis uses power/fa26.py and the calibrated settings described in [the pilot protocol](First-article.md). Never substitute a solver trace for a measured return.
