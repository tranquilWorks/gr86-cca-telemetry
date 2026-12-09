"""Apply the released copper extractor to the editable ECO, including both new reservoirs."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys

tools=Path(__file__).resolve().parents[2]/"ASC-R2D/tools"
board,out=map(Path,sys.argv[1:])
sys.argv=[str(tools/"power_paths.py"),"--board",str(board),"--minimum"]
stream=io.StringIO()
with contextlib.redirect_stdout(stream):
    api=runpy.run_path(sys.argv[0])
report=json.loads(stream.getvalue())
for first,last in [("C507","C503"),("C131","C127")]:
    result=api["path_resistance"](api["find_pad"](first,"1"),api["find_pad"](last,"1"))
    if result["status"]!="traced":
        raise ValueError("No continuous positive copper path from "+first+" to "+last)
    report.setdefault("reservoir_positive",{})[first+".1 to "+last+".1"]=result
out.write_text(json.dumps(report,indent=2)+"\n")
