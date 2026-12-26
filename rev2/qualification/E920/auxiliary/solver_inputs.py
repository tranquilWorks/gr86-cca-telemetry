"""Audit complete serialized inputs to the forced-PWM and comparator solvers.

This standalone readback never calls a numerical solver or writes
solver results. Regenerate the actual native mesh separately with routed.py.
"""
from hashlib import sha256
import argparse
from itertools import product
import json
import sys
from report import HERE,table
import b_sweep
import inrush
import starting
import switching

sys.path.insert(0,str(HERE.parent/"interlock"))
import native_tracking


def samples(ac,age,refine=False):
    for name,(label,active,settings) in b_sweep.deck(ac,age).items():
        if refine:settings=settings|dict(step=.0025)
        meta,trial=switching.sample(name,**settings)
        yield (label,active,meta),trial


def startups(refine=False):
    for i,(name,args) in enumerate(starting.deck()):
        if refine:args=args|dict(step=.0025)
        meta,trial=starting.case("S%04d"%i,**args)
        yield (name,starting.admitted(name,args),meta),trial


def receipt(model,code,rows):
    count=0
    inputs=sha256()
    control=sha256()
    for meta,trial in rows:
        inputs.update((trial+"\n").encode("ascii"))
        control.update((json.dumps(meta,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode("ascii"))
        count+=1
    return dict(model=model,rows=count,source_sha256=sha256(code.encode("utf-8")).hexdigest(),
                trials_sha256=inputs.hexdigest(),metadata_sha256=control.hexdigest())


def manifests():
    for ac,age in product((True,False),(False,True)):
        key=("loop" if ac else "transient")+("-2000" if age else "-1000")
        source=switching.pulsed()
        if ac:
            # AC uses the selected gain and geometry from the metadata
            # and the full transfer implementation in switching.py.
            source=(HERE/"switching.py").read_text()
        yield receipt(key,source,samples(ac,age))
        # Compare every potential refinement input, including trials
        # that the issued solver never selects as extreme.
        if not ac:
            yield receipt(key+"-all-fine",source,samples(ac,age,True))
    yield receipt('launch',starting.code(),startups())
    yield receipt('launch-all-fine',starting.code(),startups(True))
    yield receipt('driver-cap',starting.code(),inrush.challenges())
    for age in (False,True):
        yield receipt("veto-"+("2000" if age else "1000"),
                      native_tracking.instrument(switching.cpp()),native_tracking.grid(age))


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--write",action="store_true")
    args=arg.parse_args()
    rows=[]
    for row in manifests():
        rows.append(row)
        print(row["model"],row["rows"],row["trials_sha256"],flush=True)
    table("solver-vectors",rows,args.write)
