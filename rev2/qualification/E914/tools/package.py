"""Build and reopen exactly one E913 preferred review package. No supplier connection."""
from collections import Counter
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from windings import HERE,B,check,digest,refuse

P=HERE/"package"
OUT=HERE/"preferred-25-HOLD.zip"
FAB="fabrication/E913-Gerber-NC-HOLD.zip"
EXACT={
    "":"README.md SIGNOFF.md RFQ.md MANIFEST.json",
    "fabrication":"E913-Gerber-NC-HOLD.zip",
    "factory":"BOM-HOLD.csv CPL-HOLD.csv contact-landmarks-HOLD.csv manual-joints-HOLD.csv owner-HOLD.csv",
    "machine":"BOM-SMT-HOLD.csv CPL-SMT-HOLD.csv",
    "review":("Bottom-CPL-HOLD.svg Top-CPL-HOLD.svg E913-HOLD-schematics.pdf E913-HOLD-visual-review.pdf "
              "atlas.json drawings.json film-hashes.csv fine-pitch.csv fixture.csv headers.csv parallel.csv "
              "probes.csv via-openings.csv")}
NAMES={str(Path(d)/x) for d,group in EXACT.items() for x in group.split()}
COPY={**{f"factory/{n}-HOLD.csv":f"assembly/{n}.csv" for n in ("BOM","CPL","owner","contact-landmarks")},
      **{"review/"+n:"checks/"+n for n in ("fine-pitch.csv","fixture.csv","headers.csv","via-openings.csv")},
      "review/parallel.csv":"checks/dfm/parallel.csv"}


def csvdata(blob):
    return list(csv.DictReader(blob.decode().splitlines()))


def index(rows,key):
    d={r[key]:r for r in rows}
    check(len(rows)==len(d) and "" not in d,key)
    return d


def expand(rows):
    return index([dict(r,Designator=k) for r in rows for k in r["Designator"].split(",")],"Designator")


def confirm(data):
    check(set(data)==NAMES,"unexpected package entry")
    for name,src in COPY.items():
        check(data[name]==(B/src).read_bytes(),name)
    check(data["machine/CPL-SMT-HOLD.csv"]==(B/"assembly/SMT.csv").read_bytes(),"SMT CPL")
    full=expand(csvdata(data["factory/BOM-HOLD.csv"]))
    smt=expand(csvdata(data["machine/BOM-SMT-HOLD.csv"]))
    machine=index(csvdata(data["machine/CPL-SMT-HOLD.csv"]),"Designator")
    check(len(machine)==356 and smt=={k:full[k] for k in machine},"machine match")
    check(len(full)==366 and full["L121"]["MPN"]=="7443551600" and "U401" not in full,"preferred only")
    joints=csvdata(data["factory/manual-joints-HOLD.csv"])
    check(Counter(r["ref"] for r in joints)==dict(F1=12,J701=4,J702=4,J703=4,J704=4,J705=6,J706=8,
          J202=2,J203=2,C407=2,J1201=4) and len({(r["native_X"],r["native_Y"]) for r in joints})==52,"manual")
    for side in ("Top","Bottom"):
        refs={r.get("id") for r in ET.fromstring(data["review/"+side+"-CPL-HOLD.svg"]).iter() if r.get("id")}
        expected={r["Designator"] for r in csvdata(data["factory/CPL-HOLD.csv"]) if r["Layer"]==side}
        check(refs==expected|({"U401"} if side=="Top" else set()),"overlay")
    with ZipFile(BytesIO(data[FAB])) as z,ZipFile(B/"checks/plots-HOLD.zip") as frozen:
        items={Path(n).name:frozen.read(n) for n in frozen.namelist()}
        check(len(z.namelist())==len(items)==15 and not z.testzip() and set(z.namelist())==set(items),"CAM files")
        hashes=index(csvdata(data["review/film-hashes.csv"]),"file")
        check(hashes.keys()==items.keys(),"CAM inventory")
        for name,blob in items.items():
            check(z.read(name)==blob and sha256(blob).hexdigest()==hashes[name]["sha256"]
                  and len(blob)==int(hashes[name]["bytes"]),name)
    check(len(json.loads(data["review/atlas.json"])["pages"])==24 and
          len(json.loads(data["review/drawings.json"])["sheets"])==21,"pages")
    check(len(csvdata(data["review/probes.csv"]))==40,"probes")


def inventory(data):
    files={k:dict(bytes=len(b),sha256=sha256(b).hexdigest()) for k,b in data.items() if k!="MANIFEST.json"}
    return (json.dumps(dict(status="HOLD",starts=25,physical="B3-E9.13",review="E9.14",
             source_revision="66abbcd00f33f77388e4cd3d2705429298e5a52f",
             source_tree="c86669ae021b219a9b6e173f3a81fd9aea3e728e",
             pcb_sha256=digest(B/"cad/GR86_Rev1.kicad_pcb"),original_plot_zip_sha256=digest(B/"checks/plots-HOLD.zip"),
             factory=366,owner=["U401"],files=files),indent=2,sort_keys=True)+"\n").encode()


def main(write=False):
    if write:
        for name,src in COPY.items():
            (P/name).write_bytes((B/src).read_bytes())
        data={f:(P/f).read_bytes() for f in NAMES-{"MANIFEST.json"}}
        (P/"MANIFEST.json").write_bytes(inventory(data))
    check(not any(f.is_symlink() for f in P.rglob("*")),"link")
    data={str(f.relative_to(P)):f.read_bytes() for f in P.rglob("*") if f.is_file()}
    confirm(data)
    if write:
        with ZipFile(OUT,"w") as z:
            for name,blob in sorted(data.items()):
                z.writestr(ZipInfo(name,(2026,12,19,0,0,0)),blob,ZIP_DEFLATED,compresslevel=9)
    with ZipFile(OUT) as z:
        check(z.testzip() is None and len(z.namelist())==len(NAMES),"corrupt or repeated file")
        actual={n:z.read(n) for n in z.namelist()}
        check(data==actual and actual["MANIFEST.json"]==inventory(actual),"archive or manifest")
        confirm(actual)
    for key,wrong in [("machine/CPL-SMT-HOLD.csv",data["factory/CPL-HOLD.csv"]),
                       ("factory/BOM-HOLD.csv",data["factory/BOM-HOLD.csv"].replace(b"7443551600",b"7443551181")),
                       ("factory/manual-joints-HOLD.csv",data["factory/manual-joints-HOLD.csv"].split(b"J1201,")[0]),
                       ("contingency.csv",b"")]:
        refuse(lambda:confirm({**data,key:wrong}))
    print("HOLD",len(data),"files and 15 nested exact plots",digest(OUT))


if __name__=="__main__":
    check(sys.argv[1:] in ([],["--write"]),"arguments")
    main(bool(sys.argv[1:]))
