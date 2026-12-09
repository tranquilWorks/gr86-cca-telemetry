"""Solve the reservoir return between the actual grounded pad faces on the four copper films."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "ASC-R2D/tools"
sys.path.insert(0,str(TOOLS))

def solve(cad, films, pitch):
    with TemporaryDirectory() as tmp:
        source=Path(tmp)/"return_paths.py"
        shutil.copyfile(TOOLS/source.name,source)
        subprocess.run(["git","apply",str(HERE/"reservoir-returns.patch")],cwd=tmp,check=True)
        spec=importlib.util.spec_from_file_location("reservoir_mesh",source)
        mesh=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mesh)
        mesh.ROOT=cad.parent
        return {rail:mesh.run(films,pitch,sink,source_ref) for rail,sink,source_ref in
                (("main","C127","C131"),("sensor","C503","C507"))}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("cad","films","output"):
        p.add_argument(key,type=Path)
    p.add_argument("--pitch",type=float,required=True)
    args=p.parse_args()
    if args.cad.name!="cad" or args.pitch<=0:
        p.error("Expected the extracted cad directory and a positive mesh pitch")
    args.output.write_text(json.dumps(solve(args.cad,args.films,args.pitch),indent=2)+"\n")
