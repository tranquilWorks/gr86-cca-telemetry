# Reproduce the review

Use a scratch copy. Before any edits, run sha256sum -c SHA256SUMS and python3 tools/verify.py. Paths below start at the package root. Preserve the supplied evidence and manifests. The host runs used Python 3.11+, KiCad CLI 10.0.6 for the schematic and parity checks, KiCad 9.0.9 CLI and pcbnew Python for native layout and films, a Python environment with Shapely 2, Gerbonara, NumPy and ReportLab for CAM, Poppler, g++ with C++17 and ngspice 39. Set K9, PCB and CAM to the corresponding executable paths and NGSPICE to the simulator. The rebuild uses kicad-cli for v10. Dates, temporary file paths, generated IDs, plotting metadata and host timings can change. Compare extracted metrics and netlists. The unmodified control is separate from this review.

## Layout and forms

The supplied CAD is the starting point. To derive it from E1 instead, verify the input PCB hash is 0d8e5f676846cfb9301099ec459a6f382ae98212f143487818d11fd61c585e8d before running the first optional command. It assumes the E1 routing exactly. Refill, export and bind the resulting identity again after any edit.

    "$PCB" tools/layout.py /path/to/E1/GR86_Rev1.kicad_pcb cad/GR86_Rev1.kicad_pcb

    kicad-cli pcb drc --schematic-parity --refill-zones --format json -o evidence/drc.json cad/GR86_Rev1.kicad_pcb
    sh tools/replot.sh "$K9" "$PCB" "$CAM"
    "$PCB" tools/drills.py
    "$CAM" tools/webs.py
    "$CAM" tools/draw.py
    for s in top bottom; do pdftoppm -scale-to 1600 -png cam/drawings/assembly-$s.pdf evidence/$s; done
    python3 tools/travelers.py fresh-forms
    python3 tools/station.py
    python3 tools/test_gate.py
    python3 tools/gate.py forms

The last command must exit 2 on blank returns. The host checks extract and hash-check the ZIP before exercising the station. Running the scripts does not operate a vehicle or flash a board. Use the return process in Manufacturing.md for a physical article. The assembly script uses the unchanged E1 outline in tools/outline.json. Changing board shape or footprints requires a fresh geometry audit.

## Isolated restart schematic

    python3 tools/prototype.py
    kicad-cli sch erc --format json -o evidence/prototype-erc.json prototype/GR86_Rev1.kicad_sch
    kicad-cli sch export netlist --format kicadxml -o evidence/prototype.xml prototype/GR86_Rev1.kicad_sch
    kicad-cli sch export pdf --pages 3 -o prototype/P01.pdf prototype/GR86_Rev1.kicad_sch

    cd power
    export OPENBLAS_NUM_THREADS=1
    python3 boundary.py div18.2 ../evidence/divider.csv
    python3 boundary.py positive ../evidence/positive.csv
    python3 gate_sweep.py gate ../evidence/gate.csv
    python3 refine.py ../evidence/refine.csv
    python3 scale_sweep.py scaled ../evidence/scaled.csv
    python3 check_scaled.py ../evidence/check-scaled.csv
    python3 recovery.py div18.2 > ../evidence/recovery.csv
    for m in positive gate scaled; do python3 recovery.py "$m" > ../evidence/recovery-$m.csv; done
    cd ..

The first recovery run used the original fixed-step harness. The current harness also records solver and requested step, retries truncated integrations and flags unresolved cases. The initial positive-feedback trap run is preserved as partial evidence. Only the complete rerun counts. The simulator uses a hand-authored behavioral deck. The native netlist comparison in tools/verify.py independently checks the intended wiring delta.

## Switching and station gates

    cd power
    c++ -O3 -std=c++17 sync.cpp -o freq
    python3 -B -m unittest -v test_fa26 test_shared
    python3 -B all_windows.py
    python3 -B parity.py
    python3 -B convergence.py
    python3 -B sweep.py full-common 30100,5360,15,150,200,2670,2520
    python3 -B sweep.py critical 36500,5360,15,180,200,2670,2520,270 36500,5360,15,160,200,2670,2520,220 36500,5360,15,160,200,2670,2520,270 36500,5110,15,180,200,2430,2290,220
    python3 -B search.py
    python3 -B phase.py
    python3 -B sweep.py full-challenge 34800,5110,15,150,200,2800,2640,220
    python3 -B holdout.py
    cd ..
    python3 tools/verify.py

Sweep arguments after the tag are R121 Ω, R124 Ω, L121 µH, C126 pF, combined C127/C128 µF, R122 Ω, R123 Ω and optional C131 µF. A tag starting with full uses all issued inputs in timing / uvlo / main order at hot and fast corners. Other tags read power/TAG-cases.csv. Cases use the source CSV line including the header in the count. JOBS sets sweep parallelism. To resume the same ordered sweep, set RESUME to the previous row count excluding the header. FAIL_FAST=1 stops after the first failing 48-case batch. Set neither for an uninterrupted complete sweep.

The pre-correction model files in power/original-window record which rail test generated full-layout, full1, full2 and the exploratory screens. To replay that decision in a scratch copy replace power/sync.cpp and power/model.py with those sources and use the matching original sweep driver. The historical trial CSVs document search decisions. Some intentionally repeat cases or have different parameter sets. Use the common-window run and the paired evidence for the decision. Only the layout parameters represent the routed hardware.

