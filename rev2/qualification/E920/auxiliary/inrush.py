"""Charge every logic grant and an extra 1 µF at two remote locations."""
import csv
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from report import HERE,require
from limits import C_STRESS
from starting import case,solve,code,build

TOTAL=235.
NAME="driver-cap"
CHECKS=("upper_guard_mV","lower_after_mV","reset_acquire_mV","FB_max_spare_pct",
        "PG_hold_pct","peak_spare_A","old_reverse_A","fixed_reverse_A",
        "negative_guard_mV","mean_floor_mV")


def challenges():
    require(TOTAL-C_STRESS>.25092+1.+.0005,"extra CT and logic capacitance")
    params=product((-40,125),(-1,1),(570.,1090.),(4.352,8.16),(4.55,5.10),
                   ((9.4,3.),(10.6,1.)),(0.,.10),(1,3))
    compiled=code().encode()
    for n,(t,sign,f,L,V,ramp,bias,j) in enumerate(params):
        row,line=case("c"+str(n),t,sign,L,f,V,.2543,css=ramp[0],iss=ramp[1],
                      prebias=bias,fold=(.30,.55),cap="stress",age=.002)
        # starting.case carries the actual eight-node capacitance vector.
        # Preserve the full local bank and put the entire additional burden
        # at C201 (controller side) or at C801 (remote socket side).
        words=line.split()
        bank=list(map(float,words[28:36]))
        require(abs(sum(bank)-C_STRESS)<1e-9 and bank[j]>0 and bank[4]==0,"port mapping")
        bank[j]+=TOTAL-C_STRESS
        require(abs(sum(bank)-TOTAL)<1e-9,"235 uF bank")
        words[28:36]=map(str,bank)
        trial=" ".join(words)
        row.update(remote_uF=TOTAL-row["local_uF"],extra_port={1:"C201",3:"C801"}[j],
                   total_uF=TOTAL,input_sha256=sha256(compiled+trial.encode()).hexdigest())
        yield row,trial


def verify(emit,spice,write):
    path=HERE/(NAME+"-HOLD.csv")
    deck=list(challenges())
    if spice:
        with TemporaryDirectory() as work:
            exe=build(work,code())
            rows=[solve((exe,cfg)) for cfg in deck]
        emit(NAME,rows)
    with path.open() as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==len(deck)==256,"driver-cap count")
    for row,(inputs,_) in zip(rows,deck):
        for k,v in inputs.items():
            require(row[k]==(format(v,".9g") if isinstance(v,float) else str(v)),"driver-cap "+k)
        require(row["screen"]=="True" and min(float(row[k]) for k in CHECKS)>0
                and float(row["late_clamps"])==float(row["limit_hits"])==0,row["id"]+" driver-cap")
    print("235 uF at .2543 A",len(rows),"minimum", {k:min(float(r[k]) for r in rows) for k in CHECKS})
