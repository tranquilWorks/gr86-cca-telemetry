#!/usr/bin/env python3
"""Apply the 18-port solver to the C variant and its own extracted board."""
import sys
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec

HERE=Path(__file__).resolve().parent
SHARED=HERE.parent/'b-mesh'
sys.path.insert(0,str(SHARED))
sys.path.insert(0,str(HERE))
spec=spec_from_file_location('eighteen',SHARED/'verify.py')
solver=module_from_spec(spec)
spec.loader.exec_module(solver)
solver.CHECK(solver.cfg.BOARD=='c-mesh'and solver.HERE==HERE,'C population')
if __name__=='__main__':
    solver.main()
