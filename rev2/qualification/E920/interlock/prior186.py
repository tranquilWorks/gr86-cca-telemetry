"""Authenticate the 186 measurements and rail extraction, excluding waveforms."""
import csv
from hashlib import sha256
import io
import tarfile
from check import BASE,require
import prior172

BUNDLE="f3117ab5431a030a3ec4fb250e4270a4aa05a7c4fb946bfb569eb3e231d5c500"
INDEX="23b2767f6c1da7ca9253e5bb2cef2693231bc621003faf30a4b848636d012fda"
PCB="8f0499420c6e9b13bb7fa9e63dfbee8a0c165259413bdcb869bc41205eeafab6"


def verify():
    prior172.verify()
    def contents(body):
        return list(csv.DictReader(io.StringIO(body.decode())))
    previous={r["item"]:(int(r["bytes"]),r["sha256"]) for r in
              contents((BASE/"prior172-HOLD.csv").read_bytes()) if r["archived"]=="1"}
    manifest=(BASE/"prior186-HOLD.csv").read_bytes()
    archive=(BASE/"prior186.tar.xz").read_bytes()
    require(sha256(manifest).hexdigest()==INDEX and sha256(archive).hexdigest()==BUNDLE,
            "186 bundle checksum")
    entries=contents(manifest)
    for r in entries:
        if r["source"]=="172":
            require(previous[r["item"]]==(int(r["bytes"]),r["sha256"]),"186 inherits data")
    checks={r["item"]:(int(r["bytes"]),r["sha256"]) for r in entries if r["source"]=="186"}
    names=[]
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as f:
        for entry in f:
            parts=entry.name.split("/")
            require(entry.isreg() and len(parts)==2 and parts[0] in ("auxiliary","interlock")
                    and entry.name.endswith("-HOLD.csv") and entry.name in checks and
                    entry.name not in names and entry.mtime==0,"186 data entries")
            b=f.extractfile(entry).read()
            require((len(b),sha256(b).hexdigest())==checks[entry.name],entry.name)
            names.append(entry.name)
            if entry.name=="auxiliary/extracted-HOLD.csv":
                require(contents(b)[0]["sha256"]==PCB,"186 identity")
    require(sorted(names)==sorted(checks) and "auxiliary/extracted-HOLD.csv" in names and
            "interlock/fixed-marker-HOLD.csv" in names,"incomplete 186 archive")
    print("Historical 186 measurements authenticated",len(names))


if __name__=="__main__":
    verify()
