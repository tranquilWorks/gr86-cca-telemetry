"""Compare native E9.19 and the conditional outer 0.160 mm spacing case on disposable KiCad files."""
from collections import Counter
from pathlib import Path
import csv, hashlib, json, os, re, shutil, subprocess, tempfile
import xml.etree.ElementTree as ET

def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    e=Path.cwd()
    cli=os.environ.get("K10", "kicad-cli")
    print("KiCad",subprocess.check_output([cli,"version"],text=True).strip(),flush=True)
    with tempfile.TemporaryDirectory(prefix="e919-drc-") as work:
        tmp=Path(work)
        src=tmp/"cad"
        shutil.copytree(e/"cad",src)
        pcb=src/"GR86_Rev1.kicad_pcb"
        sch=pcb.with_suffix(".kicad_sch")
        def call(*args):
            subprocess.run([cli,*args],check=True,cwd=tmp,timeout=240)
        assert hashlib.sha256(pcb.read_bytes()).hexdigest()=="8b2a4518eb2b04822e65ea62d78296465465d0555f618cf90699eb1575421b5d"
        tracks=re.findall(r'\(segment\s.*?\(width ([\d.]+)\)\s+(?:\(locked yes\)\s+)?\(layer "([^"]+)"\)\s+\(net (\d+)\)',pcb.read_text(),re.S)
        small=[(width,net) for width,layer,net in tracks if layer in ("F.Cu","B.Cu") and float(width)<.160]
        print("Raw segments",len(tracks),"outer below 0.160 mm",Counter(w for w,_ in small),"nets",len(set(n for _,n in small)),flush=True)
        assert (len(tracks),len(small),len(set(n for _,n in small)))==(4444,427,36)
        call("sch","erc","--severity-all","--format","json","-o","erc.json",sch)
        assert not any(s["violations"] for s in json.loads((tmp/"erc.json").read_bytes())["sheets"])
        call("sch","export","netlist","--format","kicadxml","-o","fresh.xml",sch)
        def mapping(path):
            return {n.get('name'):sorted((q.get('ref'),q.get('pin')) for q in n.findall('node')) for n in ET.parse(path).findall('.//nets/net')}
        fresh=mapping(tmp/"fresh.xml")
        assert fresh==mapping(e/"checks/native.xml")
        print(len(fresh),"nets,",sum(map(len,fresh.values())),"pin keys match")
        with (e/"checks/unrouted-HOLD.csv").open() as f:
            stored={r["net"]:int(r["open_connections"]) for r in csv.DictReader(f)}
        def drc():
            call("pcb","drc","--severity-all","--schematic-parity","--all-track-errors","--refill-zones","--format","json","-o","drc.json",pcb)
            result=json.loads((tmp/"drc.json").read_bytes())
            gaps=Counter(re.search(r'\[([^]]+)\]',v["items"][0]["description"])[1] for v in result["unconnected_items"])
            assert gaps==stored and not result["schematic_parity"]
            return result["violations"]
        assert not drc()
        print("Configured board",sum(stored.values()),"opens on",len(stored),"nets, no other configured issues")
        rules=pcb.with_suffix(".kicad_dru")
        raw=rules.read_text()
        anchor='(rule "Protected automotive voltage clearance"'
        assert raw.count(anchor)==1
        rules.write_text(raw.replace(anchor,'(rule "Outer 0.16 mm sensitivity"\n  (layer outer)\n  (constraint clearance (min 0.16mm)))\n'+anchor))
        issues=drc()
        pairs={tuple(sorted(i["uuid"] for i in q["items"])) for q in issues if q["type"]=="clearance"}
        print("0.160 mm conditional clearance study",Counter(q["type"] for q in issues),len(pairs),"distinct pairs")
        assert pairs
        print("This study does not determine which JLC process applies.")

if __name__=="__main__":
    main()
