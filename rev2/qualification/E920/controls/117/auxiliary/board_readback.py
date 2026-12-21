"""Read board geometry through KiCad 9 and the repository six-layer exporter."""
from collections import Counter
import json
from os import environ
from pathlib import Path
import re
from shutil import copy2
from tempfile import TemporaryDirectory
import subprocess

HERE=Path(__file__).resolve().parent
E=HERE.parent


def native():
    script=(E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools/extract.py").read_text()
    key="k.In2_Cu,k.B_Cu"
    if script.count(key)!=1:
        raise ValueError("expecting four-layer baseline extractor")
    with TemporaryDirectory() as t:
        tmp=Path(t)
        (tmp/"cad").mkdir()
        (tmp/"evidence").mkdir()
        for suffix in ("kicad_pro","kicad_pcb","kicad_dru"):
            copy2(E/"cad"/("GR86_Rev1."+suffix),tmp/"cad")
        copy2(E/"checks/native.xml",tmp)
        (tmp/"extract.py").write_text(script.replace(key,"k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu"))
        for filename in (E/"design/probe.py",tmp/"extract.py"):
            subprocess.run([environ["PY"],"-B",str(filename)],cwd=t,timeout=180,check=True)
        return json.loads((tmp/"evidence/board.json").read_text())


def open_counts():
    report=json.loads((E/"checks/drc9.json").read_bytes())
    count=Counter()
    for issue in report["unconnected_items"]:
        nets={re.search(r"\[(.*?)\]",contact["description"]).group(1)
              for contact in issue["items"]}
        if len(nets)!=1:
            raise ValueError(("ambiguous open",issue))
        count[nets.pop()]+=1
    return count
