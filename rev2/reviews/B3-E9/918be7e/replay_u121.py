#!/usr/bin/env python3
"""Four diagnostic U121 cases using the existing split solver. Run from E912.
Arguments are a new external scratch directory and native+CAM board output.
The exit status checks execution and the existing judge. Inspect limiting separately.
"""
import hashlib
import json
import os
from pathlib import Path
import sys


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit("Use python -B replay_u121.py NEW_SCRATCH BOARD_OUTPUT with assertions enabled")
    product = Path.cwd().resolve()
    root = Path(__file__).resolve().parents[4]
    if product.parent != root / "rev2/qualification" or not (product / "tools/split_pair.py").is_file():
        raise SystemExit("Run from the working qualification product directory in this checkout")
    work, board = (Path(arg).resolve() for arg in sys.argv[1:])
    if work.is_relative_to(root) or work.exists() or work.is_relative_to(board):
        raise SystemExit("Use an absent scratch directory outside the repository and board output")
    files = ["cad/GR86_Rev1.kicad_pcb", "checks/native.xml", "assembly/BOM.csv",
             "checks/power/TDK-sheet.csv", "checks/power/TDK-loops.csv",
             "tools/split_pair.py", "tools/isolation.py", "tools/power.py"]
    inputs = {name: digest(product / name) for name in files}
    if inputs[files[0]] != digest(board / files[0]):
        raise SystemExit("Scratch PCB differs from product. Rebuild native and CAM evidence together.")
    for name in ("geometry.json", "evidence/board.json"):
        inputs["board/" + name] = digest(board / name)
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[key] = "1"
    sys.path.insert(0, str(product / "tools"))
    import power
    power.prepare(work)
    import split_pair as model

    source = model.sets["main"]
    seed = source[0]
    if float(seed["L_fraction"]) != .8 or seed["bank_start"] != "precharged":
        raise SystemExit("First issued main case has changed. Review stimuli before reuse.")
    rows = []
    for scale in (1.0, 1.15):
        source.append(dict(seed, source_V="14", ton_scale=str(scale)))
        try:
            case = dict(suite="main", line=len(source) + 1, corner="hot",
                        pwm=(400000., 4.8, 50., .25))
            for dt in (2.5, 1.25):
                # Reproduce the issued solver unchanged, including its local load allocation.
                args = (case, "typ", dt, 1., .5, .5, "nom", 1 - .115 / (.80 - .15),
                        0., .80, 50., .6)
                r = model.one(args)
                flags = model.judge(r)
                row = dict(source_V=14., ton_scale=scale, step_ns=dt,
                           periods=r["periods"], limit_events=r["cut_load"],
                           low_V=min(r["lo" + p] for p in "PAST"),
                           high_V=max(r["hi" + p] for p in "PAST"),
                           feedback_mV=r["ripple_mV"], flags=flags)
                print(json.dumps(row, allow_nan=False), flush=True)
                rows.append(dict(summary=row, stimulus=args, result=r))
        finally:
            source.pop()
    report = dict(scope="Diagnostic only. Review all current-limit events. HOLD.",
                  inputs=inputs, seed=seed, cases=rows)
    (work / "u121.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if any(row["summary"]["flags"] or row["summary"]["periods"] <= 0 for row in rows):
        raise SystemExit("The solver reported a failed check or no complete periods")
    if any(row["summary"]["limit_events"] for row in rows):
        print("REVIEW REQUIRED — current limiting occurred. Inspect u121.json before disposition.")


if __name__ == "__main__":
    main()
