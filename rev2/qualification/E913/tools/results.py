"""Shared deterministic exports and explicit assertions for the E9.13 evidence."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
from selection import HOME, BASE, REVIEW, read, require


def table(file,rows,columns=None):
    p=Path(file)
    if not p.is_absolute():
        p=HOME/p
    p.parent.mkdir(exist_ok=True,parents=True)
    rows=list(rows)
    require(rows,"empty table "+str(p))
    with p.open("w",encoding="utf-8",newline="") as stream:
        w=csv.DictWriter(stream,columns or list(dict.fromkeys(k for row in rows for k in row)),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def output(name,obj):
    p=HOME/name
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n")


def pack(source,destination):
    with (HOME/destination).open("wb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as stream:
        stream.write(Path(source).read_bytes())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fitted():
    parts=json.loads((HOME/"parts.json").read_text())
    pins=json.loads((HOME/"checks/pins.json").read_text())
    return parts,pins
