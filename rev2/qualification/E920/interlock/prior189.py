"""Authenticate the 189 measurements and rail extraction, including waveforms."""
import csv
from hashlib import sha256
import io
import tarfile
from check import BASE,require
import prior186

BUNDLE="9ec29dcca9ada409bfc28e7e9883bce5d8865dc1a99daa7a43736433bf422a64"
INDEX="73413d0d34138642253ed0e0519165683f96174cea28fc157e08dd165f646c75"
PCB="c788c05639e45deabf6c5dcf7a9713520ac65a5a6d370827544f3a7a7abe420a"


def verify():
    prior186.verify()
    def contents(body):
        return list(csv.DictReader(io.StringIO(body.decode())))
    previous={("172",r["item"]):(int(r["bytes"]),r["sha256"]) for r in
              contents((BASE/"prior172-HOLD.csv").read_bytes()) if r["archived"]=="1"}
    previous.update({(r["source"],r["item"]):(int(r["bytes"]),r["sha256"]) for r in
                    contents((BASE/"prior186-HOLD.csv").read_bytes())})
    manifest=(BASE/"prior189-HOLD.csv").read_bytes()
    archive=(BASE/"prior189.tar.xz").read_bytes()
    require(sha256(manifest).hexdigest()==INDEX and sha256(archive).hexdigest()==BUNDLE,
            "189 bundle checksum")
    entries=contents(manifest)
    for r in entries:
        if r["source"]!="189":
            require(previous[r["source"],r["item"]]==(int(r["bytes"]),r["sha256"]),"189 inherits data")
    checks={r["item"]:(int(r["bytes"]),r["sha256"]) for r in entries if r["source"]=="189"}
    names=[]
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as f:
        for entry in f:
            parts=entry.name.split("/")
            require(entry.isreg() and len(parts)==2 and parts[0] in ("auxiliary","interlock")
                    and entry.name.endswith("-HOLD.csv") and entry.name in checks and
                    entry.name not in names and entry.mtime==0 and entry.mode==0o644 and
                    entry.uid==entry.gid==0,"189 data entries")
            b=f.extractfile(entry).read()
            require((len(b),sha256(b).hexdigest())==checks[entry.name],entry.name)
            names.append(entry.name)
            if entry.name=="auxiliary/extracted-HOLD.csv":
                require(contents(b)[0]["sha256"]==PCB,"189 identity")
    require(sorted(names)==sorted(checks) and "auxiliary/extracted-HOLD.csv" in names and
            "interlock/fixed-marker-HOLD.csv" in names,"incomplete 189 archive")
    print("Historical 189 measurements authenticated",len(names))


if __name__=="__main__":
    verify()
