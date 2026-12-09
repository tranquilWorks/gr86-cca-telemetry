"""Compare the issued and freshly regenerated factory members and major engineering results."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
STAMP=rb"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:?\d{2})?"
def canonical(data):
    lines=[]
    for line in data.splitlines(keepends=True):
        if line.lstrip().startswith((b"%TF.CreationDate,",b"G04 Created by KiCad ",b"; DRILL file {KiCad ",b"; #@! TF.CreationDate,",b'"CreationDate":')):
            line=re.sub(STAMP,b"TIMESTAMP",line)
        lines.append(line)
    return b"".join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("replayed_issue",type=Path);a=p.parse_args()
    hashes={}
    for kind in ("Factory-films","Gerbers-and-drills"):
        path=Path(f"manufacturing/ENGINEERING-REVIEW-{kind}.zip")
        with ZipFile(ROOT/path) as issued,ZipFile(a.replayed_issue/path) as fresh:
            if sorted(issued.namelist())!=sorted(fresh.namelist()):raise ValueError("Film membership changed")
            entries={}
            for name in issued.namelist():
                old,new=issued.read(name),fresh.read(name)
                if canonical(old)!=canonical(new):raise ValueError(f"Artwork change at {name}")
                entries[name]=hashlib.sha256(canonical(old)).hexdigest()
            hashes[kind]=entries
    exact={}
    for name in ("manufacturing/BOM.csv","manufacturing/CPL.csv","manufacturing/by-designator.csv",
                 "manufacturing/owner-install.csv","production/quote-material.csv","assembly/factory-preview.csv",
                 "firmware/firmware-source.tar.gz","firmware/build-identity.json","verification/core-corners.csv",
                 "verification/production-simulation.csv","verification/excitation-step.csv","verification/core-alternatives.csv",
                 "verification/sensor-loop.csv","verification/pressure-harness-budget.csv","verification/display-recovery.csv",
                 "verification/station-link-host.json","verification/sensor-distribution-trials.csv","verification/release.json"):
        source=(ROOT/name).read_bytes();rebuilt=(a.replayed_issue/name).read_bytes()
        if source!=rebuilt:raise ValueError(f"Byte mismatch at {name}")
        exact[name]=hashlib.sha256(source).hexdigest()
    a_seal=json.loads((a.replayed_issue/"verification/assurance/integrity.json").read_text())
    print(json.dumps(dict(board="ASC-R2D",comparisons="Both ZIPs include every member. Only KiCad generation timestamps in recognized header lines are normalized.",
                          film_content_sha256=hashes,byte_identical=exact,replay_seal=a_seal),indent=2))


if __name__=="__main__":main()

