"""Authenticate the 190 measurements and rail extraction, including waveforms."""
import csv
from hashlib import sha256
import io
import tarfile
from check import BASE,require
import prior189

BUNDLE="7bea5f736882d7e0712687dc18542a726b151c2c3ac66cf5a5a05701d28be850"
INDEX="fb89ca0c15b577761937464496a134d8b78671cbdbe761dee19dc52983e0063b"
PCB="0f3bb50bfd050eca80fc35454d09e192c7d3ddb82fc44edd05978269dc381d2a"


def verify():
    prior189.verify()
    def contents(body):
        return list(csv.DictReader(io.StringIO(body.decode())))
    previous={("172",r["item"]):(int(r["bytes"]),r["sha256"]) for r in
              contents((BASE/"prior172-HOLD.csv").read_bytes()) if r["archived"]=="1"}
    previous.update({(r["source"],r["item"]):(int(r["bytes"]),r["sha256"]) for r in
                    contents((BASE/"prior186-HOLD.csv").read_bytes())})
    previous.update({(r["source"],r["item"]):(int(r["bytes"]),r["sha256"]) for r in
                    contents((BASE/"prior189-HOLD.csv").read_bytes())})
    manifest=(BASE/"prior190-HOLD.csv").read_bytes()
    archive=(BASE/"prior190.tar.xz").read_bytes()
    require(sha256(manifest).hexdigest()==INDEX and sha256(archive).hexdigest()==BUNDLE,
            "190 bundle checksum")
    entries=contents(manifest)
    for r in entries:
        if r["source"]!="190":
            require(previous[r["source"],r["item"]]==(int(r["bytes"]),r["sha256"]),"190 inherits data")
    checks={r["item"]:(int(r["bytes"]),r["sha256"]) for r in entries if r["source"]=="190"}
    names=[]
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as f:
        for entry in f:
            parts=entry.name.split("/")
            require(entry.isreg() and len(parts)==2 and parts[0] in ("auxiliary","interlock")
                    and entry.name.endswith("-HOLD.csv") and entry.name in checks and
                    entry.name not in names and entry.mtime==0 and entry.mode==0o644 and
                    entry.uid==entry.gid==0,"190 data entries")
            b=f.extractfile(entry).read()
            require((len(b),sha256(b).hexdigest())==checks[entry.name],entry.name)
            names.append(entry.name)
            if entry.name=="auxiliary/extracted-HOLD.csv":
                require(contents(b)[0]["sha256"]==PCB,"190 identity")
    require(sorted(names)==sorted(checks) and "auxiliary/extracted-HOLD.csv" in names and
            "interlock/clock-recross-HOLD.csv" in names,"incomplete 190 archive")
    print("Historical 190 measurements authenticated",len(names))


if __name__=="__main__":
    verify()
