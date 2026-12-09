"""Run the patched 0.2.1 native audit entry point on native KiCad 10 derivatives and controls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
DIGEST="b69b033bf2691d9a454ad019e923b2abcb909f73800fad8d82eeb5fa42a8e36e"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("framework_src",type=Path)
    ap.add_argument("kicad10_bin",type=Path)
    ap.add_argument("output",type=Path)
    a=ap.parse_args()
    if digest(a.framework_src/"pcb_assure/native.py")!=DIGEST:raise ValueError("Unsupported assurance adapter revision")
    kbin=a.kicad10_bin.resolve()
    os.environ["PATH"]=str(kbin)+os.pathsep+os.environ["PATH"]
    os.environ["PCB_ASSURE_PHYSICAL_HELPER"]=str(HERE/"check_physical_pads.py")
    os.environ["PCB_ASSURE_KICAD_PYTHON"]=str(kbin/"python3.11")
    proofs={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp);shutil.copytree(a.framework_src/"pcb_assure",root/"pcb_assure")
        patch=HERE/"assurance/physical-pads.patch"
        subprocess.run(["patch","-p1","-i",patch],cwd=root,check=True,stdout=subprocess.DEVNULL)
        sys.path.insert(0,str(root))
        from pcb_assure.native import run_native
        for name,rev,control in (("R2C","ASC-R2C",None),("R2D","ASC-R2D",None),
                                 ("ring","ASC-R2D","ring"),("swap","ASC-R2D","swap"),("repeat","ASC-R2D","repeat")):
            with TemporaryDirectory(dir=root) as cell:
                folder=Path(cell);intake=folder/"in";source=HERE.parents[1]/rev/"cad"
                shutil.copytree(source,intake/"cad",ignore=shutil.ignore_patterns("*.kicad_prl","*.lck"))
                pcb=intake/"cad/GR86_Rev1.kicad_pcb";original=digest(pcb)
                for table in ("fp-lib-table","sym-lib-table"):
                    (intake/table).write_text((intake/"cad"/table).read_text().replace("${KIPRJMOD}/libraries/","${KIPRJMOD}/cad/libraries/"))
                subprocess.run([kbin/"kicad-cli","pcb","upgrade",pcb],check=True,stdout=subprocess.DEVNULL)
                if control:
                    subprocess.run([kbin/"python3.11",HERE/"assurance/mutate.py",pcb,control],check=True,stdout=subprocess.DEVNULL)
                manifest={"ecad":{"schematic":"cad/GR86_Rev1.kicad_sch","pcb":"cad/GR86_Rev1.kicad_pcb","project":"cad/GR86_Rev1.kicad_pro"}}
                result=run_native(intake,manifest,folder/"out")
                report=result.get("netlist_crosscheck") or {}
                proofs[name]=dict(status=result["status"],crosscheck=report.get("status"),pads=report.get("physical_pads"),
                                  native_sha256=original,derivative_sha256=digest(pcb),patched_adapter_sha256=digest(root/"pcb_assure/native.py"),
                                  erc=(result.get("erc") or {}).get("status"),drc=(result.get("drc") or {}).get("status"),
                                  parity=result.get("parity"),blocker=result.get("blocker"),error=report.get("mismatched_mpn"),
                                  commands=[{"name":Path(x["argv"][0]).name,"args":x["argv"][1:3],"exit":x["exit"]} for x in result["commands"]])
                a.output.write_text(json.dumps(proofs,indent=2)+"\n")
    if any(proofs[k]["crosscheck"]!="PASS" for k in ("R2C","R2D")):return 1
    return int(any(proofs[k]["crosscheck"]!="FAIL" for k in ("ring","swap","repeat")))

if __name__=="__main__":raise SystemExit(main())
