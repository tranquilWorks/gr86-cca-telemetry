"""Read board geometry through KiCad 9 and the repository six-layer exporter."""
from collections import Counter
import json
from hashlib import sha256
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
        # Exercise the same native pin/field comparisons, but inspect the
        # exact issued zones. A second fill can rearrange overlap islands.
        probe=(E/"design/probe.py").read_text()
        boundary="k.ZONE_FILLER(b).Fill(b.Zones())"
        if probe.count(boundary)!=1 or probe.split(boundary)[1].strip()!="k.SaveBoard(str(board),b)":
            raise ValueError("unrecognized probe")
        (tmp/"probe.py").write_text("__file__="+repr(str(E/"design/probe.py"))+"\n"+probe.split(boundary)[0])
        for filename in (tmp/"probe.py",tmp/"extract.py"):
            subprocess.run([environ["PY"],"-B",str(filename)],cwd=t,timeout=180,check=True)
        data=(tmp/"evidence/board.json").read_bytes()
        digest=sha256(data).hexdigest()
        print("direct issued geometry",digest,flush=True)
        if digest!="8c4e62cad2d65f39968e592bb03fa265e33ef95087c1c957e4bc1f8908af7f95":
            raise ValueError("geometry changed, verify independent readback")
        # Preserve all fills for the actual solve. Relative to the 254
        # control only R816, its two lands and nine zone arrays differ.
        before=json.loads(data)
        r=before["fp"].pop("R816")
        if (r["part"],r["value"])!=("RevB:E920_RN73H_1J","40.7k /0.05% 5ppm"):
            raise ValueError("unexpected monitor value")
        before["p"]=[p for p in before["p"] if p["ref"]!="R816"]
        for index in (0,4,62,72,74,76,86,90,92):
            del before["z"][index]["fill"]
        if sha256(json.dumps(before).encode()).hexdigest()!="eae71c1caed5c9af16331b63c75fd26a11ef20641de8f223631b843c72ef8c07":
            raise ValueError("unexpected change from issue 254")
        return json.loads(data)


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
