"""Restart long sweeps within a scratch run. Each clean pass creates its own empty work area."""
import hashlib
import json
import os
import sys
from pathlib import Path


def compute(work,pool,fn,items):
    jobs=list(items)
    # Seal inputs, methods, executable and source sweeps. A changed job or model
    # cannot resume under the previous run's signature. Never read published results.
    h=hashlib.sha256()
    for d in (Path(__file__).parent,work/"power",work/"results",work/"evidence"):
        for p in sorted(d.rglob("*")):
            if not p.is_file() or '__pycache__' in p.parts:continue
            if d.name=="results" and not p.name.startswith("full"):continue
            if d.name=="tools" and p.suffix not in (".py",".csv",".hpp",".cpp"):continue
            h.update(str(p.relative_to(d)).encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest())
    h.update(repr((sys.argv[2:],fn.__module__,fn.__qualname__,jobs)).encode())
    cache=work/"resume"/Path(sys.argv[0]).stem/h.hexdigest()
    cache.mkdir(exist_ok=True,parents=True)
    def one(pair):
        index,job=pair
        p=cache/str(index)
        if p.is_file():
            row,expected=json.loads(p.read_text())
            if hashlib.sha256(row.encode()).hexdigest()!=expected:raise ValueError(p)
            return json.loads(row)
        value=fn(job)
        row=json.dumps(value,allow_nan=False)
        tmp=p.with_suffix(".part")
        tmp.write_text(json.dumps([row,hashlib.sha256(row.encode()).hexdigest()]))
        os.replace(tmp,p)
        return value
    out=[]
    for i,result in enumerate(pool.map(one,enumerate(jobs)),1):
        out.append(result)
        if i%250==0 or i==len(jobs):print(Path(sys.argv[0]).stem,i,len(jobs),flush=True)
    return out
