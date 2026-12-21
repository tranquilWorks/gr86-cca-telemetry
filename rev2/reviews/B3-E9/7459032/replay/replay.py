#!/usr/bin/env python3
"""Run against the historical E919 checkout only. Zero means the expected problems were observed."""
from pathlib import Path
import os,sys,subprocess
if not __debug__ or not Path("cad/GR86_Rev1.kicad_pcb").exists():
    sys.exit("Run without -O from rev2/qualification/E919.")
tests={"logger":["recorder_repro.py"],"gain":["aux_repro.py"],"transient":["aux_switched_repro.py"],"gnss":["inspection_repro.py"],
       "archive":["registration_repro.py"],"cad":["cad_repro.py"],"r128":["buck_repro.py","r128"],"en":["buck_repro.py","en"]}
names=sys.argv[1:] or list(tests)
if set(names)-set(tests):
    sys.exit("Available groups are "+", ".join(tests))
here=Path(__file__).resolve().parent
env=os.environ.copy()
env.pop("GR86_I05_CUSTODY",None)
env.pop("PYTHONOPTIMIZE",None)
env.update(PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
for name in names:
    filename,*args=tests[name]
    print("\n---",name,"---",flush=True)
    subprocess.run([sys.executable,"-B","-u",here/"tests"/filename,*args],env=env,check=True)
print("\nHistorical E9.19 findings reproduced. No manufacturing approval.")
