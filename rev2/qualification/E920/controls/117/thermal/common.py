"""Input and artifact helpers for the E920 thermal and pulse screens."""
from pathlib import Path
import csv
import hashlib
import io
import json
import math
import sys

HERE=Path(__file__).resolve().parent
E=HERE.parent
BASE=E.parents[1].with_name('E912')/'checks/protection'


def require(test,msg):
    if not test:raise ValueError(msg)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(filename):
    with Path(filename).open() as f:
        rows=list(csv.DictReader(f))
    require(rows and all(None not in r and None not in r.values() for r in rows),str(filename))
    return rows


def compare(filename,rows,write=False):
    records=list(rows)
    require(bool(records),'missing output '+str(filename))
    def number(value):
        if isinstance(value,float):
            require(math.isfinite(value),'nonfinite output '+str(filename))
            return format(value,'.10g')
        require(value is not None,'missing value')
        return value
    buf=io.StringIO()
    table=csv.DictWriter(buf,fieldnames=list(records[0]),lineterminator='\n')
    table.writeheader()
    for row in records:table.writerow({k:number(v)for k,v in row.items()})
    path=HERE/filename
    if write:path.write_text(buf.getvalue())
    else:require(path.read_text()==buf.getvalue(),'artifact differs '+str(filename))
    print(filename,len(records))


def inputs():
    return json.loads((E/'parts.json').read_text())
