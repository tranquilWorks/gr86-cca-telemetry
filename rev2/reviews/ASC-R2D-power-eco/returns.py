"""Solve the issued connector return mesh with the ECO board and its matching films."""
import argparse
import json
from pathlib import Path
import sys
tools=Path(__file__).resolve().parents[2]/"ASC-R2D/tools"
sys.path.insert(0,str(tools))
import return_paths

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("cad",type=Path);p.add_argument("films",type=Path);p.add_argument("out",type=Path)
p.add_argument("--pitch",type=float,default=.15);args=p.parse_args()
return_paths.ROOT=args.cad.parent
if args.cad.name!="cad":
    raise ValueError("Expected project directory named cad")
args.out.write_text(json.dumps(return_paths.run(args.films,args.pitch),indent=2)+"\n")
