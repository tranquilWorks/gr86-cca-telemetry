"""Run otherwise ignored via-centering and footprint-filter rules on a disposable project."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cad",type=Path);p.add_argument("cli");p.add_argument("out",type=Path)
    a=p.parse_args()
    with TemporaryDirectory() as tmp:
        cad=Path(tmp)/"cad";shutil.copytree(a.cad,cad)
        pro=cad/"GR86_Rev1.kicad_pro";config=json.loads(pro.read_text())
        for k in ("track_not_centered_on_via","footprint_filters_mismatch"):
            config["board"]["design_settings"]["rule_severities"][k]="warning"
        config.setdefault("erc",{}).setdefault("rule_severities",{})["footprint_filter"]="warning"
        pro.write_text(json.dumps(config))
        result={}
        for cmd,verb,name in (("pcb","drc","kicad_pcb"),("sch","erc","kicad_sch")):
            path=cad/(verb+".json");args=["--schematic-parity"] if cmd=="pcb" else []
            subprocess.run([a.cli,cmd,verb,*args,"--format","json","-o",path,cad/("GR86_Rev1."+name)],check=True,stdout=subprocess.DEVNULL)
            report=json.loads(path.read_text())
            items=(report["violations"]+report["schematic_parity"] if cmd=="pcb" else
                   [v for s in report["sheets"] for v in s["violations"]])
            result[verb]=items
        a.out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":main()

