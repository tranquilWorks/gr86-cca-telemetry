"""Authenticate the superseded branch candidate, never run code from it."""
import csv
from hashlib import sha256
import io
import tarfile
from check import BASE,require

BUNDLE="fb9b888a60d8439ebd0b0618d8347c4e008ff1c2a1ce5c6861d39089fd14dcbb"
INDEX="11ee17343d80cf06c42dce195bbfd6004d0343f10d7b8ee9554cbcf20673ada1"
PCB="65185696792b7cc19366f762fecd715768ea16e7f7b11b20014dc6f20a142ac6"


def verify():
    # Verify bytes up front. No filenames are written to disk, imported
    # as modules, or handed to commands.
    manifest=(BASE/"prior172-HOLD.csv").read_bytes()
    archive=(BASE/"prior172.tar.xz").read_bytes()
    require(sha256(manifest).hexdigest()==INDEX and sha256(archive).hexdigest()==BUNDLE,
            "172 bundle checksum")
    entries=list(csv.DictReader(io.StringIO(manifest.decode())))
    checks={row["item"]:(int(row["bytes"]),row["sha256"])
            for row in entries if row["archived"]=="1"}
    names=[]
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as f:
        for entry in f:
            parts=entry.name.split("/")
            require(entry.isreg() and len(parts)==2 and parts[0] in ("auxiliary","interlock")
                    and entry.name.endswith(".csv") and entry.name in checks and
                    entry.name not in names and entry.mtime==0,"172 data entries")
            b=f.extractfile(entry).read()
            require((len(b),sha256(b).hexdigest())==checks[entry.name],entry.name)
            names.append(entry.name)
            if entry.name=="auxiliary/routed-HOLD.csv":
                baseline=list(csv.DictReader(io.StringIO(b.decode())))
                require(baseline[0]["sha256"]==PCB,"172 identity")
    require(sorted(names)==sorted(checks) and "auxiliary/routed-HOLD.csv" in names,
            "incomplete 172 archive")
    print("Historical 172 CSV entries verified",len(names))


if __name__=="__main__":
    verify()
