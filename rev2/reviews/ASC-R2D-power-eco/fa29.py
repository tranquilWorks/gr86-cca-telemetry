"""Check FA29 pressure sweep coverage and logged rail limits for one serial and loom."""
import argparse
import json
import hashlib
import math
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"ASC-R2D/tools"))
from pressure_budget import accept

def review(path,limit,conditions,points,tolerance):
    if not conditions or len(set(conditions))!=len(conditions) or len(set(points))!=len(points):
        raise ValueError("Supply distinct required conditions and pressure targets")
    if len(points)<3 or not all(math.isfinite(x) and 0<=x<=150 for x in points):
        raise ValueError("At least three distinct targets in 0–150 psi are required")
    if not math.isfinite(tolerance) or tolerance<0 or any(b-a<=2*tolerance for a,b in zip(sorted(points),sorted(points)[1:])):
        raise ValueError("Target windows must be disjoint")
    rows=accept(path,limit)
    expected={(condition,direction,point) for condition in conditions for direction in ("up","down") for point in points}
    seen=set(); identities=set();failures=[]
    previous={}; captures={}
    for i,row in enumerate(rows,2):
        ref=float(row["reference_psi"])
        matches=[target for target in points if abs(target-ref)<=tolerance]
        condition=row["condition"].strip();direction=row["sweep"].strip().lower()
        direction={"increasing":"up","decreasing":"down"}.get(direction,direction)
        if len(matches)!=1 or (condition,direction,matches[0]) not in expected:
            raise ValueError(f"Unexpected target, condition or direction at line {i}")
        key=(condition,direction,matches[0])
        sweep=(condition,direction)
        last=previous.get(sweep)
        if key in seen or last is not None and (ref-last)*(1 if direction=="up" else -1)<=0:
            failures.append(i)
        previous[sweep]=ref
        seen.add(key)
        identity=tuple(row[k].strip() for k in ("board_serial","loom_id","firmware_sha256"))
        if not re.fullmatch(r"[a-fA-F0-9]{64}",identity[-1]):
            raise ValueError(f"Invalid firmware digest at line {i}")
        identities.add(identity)
        vals=[float(row[k]) for k in ("board_excitation_V","remote_B_minus_A_V","signal_C_minus_A_V","return_A_to_board_V","raw_SIG","raw_EXC")]
        if not all(math.isfinite(v) for v in vals):
            raise ValueError(f"Missing or non-finite electrical reading at line {i}")
        capture=path.parent/row["raw_capture"].strip()
        if not capture.is_file() or not capture.stat().st_size:
            raise ValueError(f"Missing or empty raw capture at line {i}")
        name=row["raw_capture"].strip()
        if name not in captures:
            with capture.open("rb") as source:
                captures[name]=hashlib.file_digest(source,"sha256").hexdigest()
        if not row["within_limit"] or not (4.90<=vals[0]<=5.10 and 4.75<=vals[1]<=5.25):
            failures.append(i)
    if len(identities)!=1:raise ValueError("Mixed board, loom or firmware identity")
    missing=sorted(expected-seen)
    return dict(points_measured=len(rows),unique_targets=len(seen),required_targets=len(expected),
                missing=missing,failed_lines=sorted(set(failures)),raw_capture_sha256=captures,max_guarded_error_psi=max(row["guarded_error_psi"] for row in rows),
                passed=not missing and not failures)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations",type=Path);parser.add_argument("--limit-psi",type=float,required=True)
    parser.add_argument("--condition",action="append",required=True,help="Repeat for each required load/temperature condition.")
    parser.add_argument("--targets",nargs="+",type=float,default=[0,25,50,75,100,125,150])
    parser.add_argument("--target-tolerance-psi",type=float,required=True,help="Fixture setpoint tolerance, separate from allowed measurement error.")
    a=parser.parse_args()
    result=review(a.observations,a.limit_psi,a.condition,a.targets,a.target_tolerance_psi)
    print(json.dumps(result,indent=2))
    raise SystemExit(int(not result["passed"]))
