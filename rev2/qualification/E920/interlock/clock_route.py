"""Incremental charge with independently identified reference and current copper."""
import csv
from hashlib import sha256
from io import StringIO
from itertools import product
import tarfile
from check import BASE,require

OLD="a610193c21f050cc682e05056e44c0e2372fd7becaef9e41e5b93e3e585b465c"
LINE={"clock":("SD_CLK_MCU","SD_CLK_LINK","SD_CLK"),
      "cmd":("SD_CMD","SD_CMD_CARD"),"dat":("SD_DAT0","SD_DAT0_CARD")}


def previous():
    # The 190 measurement was identical to archived issue 189.
    with tarfile.open(BASE/"prior189.tar.xz","r:xz") as f:
        x=f.extractfile("interlock/copper-HOLD.csv").read()
    require(sha256(x).hexdigest()==OLD,"reference charge geometry")
    return list(csv.DictReader(StringIO(x.decode())))


def summary(old,new):
    def grouped(records,names):
        selected=[r for r in records if r["net"] in names and float(r["fringe_ratio"])==1.]
        require(sorted(r["net"] for r in selected)==sorted(names) and
                all(int(r["opens"])==0 for r in selected),"clock route continuity")
        return [sum(float(r[k]) for r in selected)
                for k in ("copper_mm","track_pF","pad_plate_pF","via_count")]
    rows=[]
    for key,nets in LINE.items():
        x,p,q,s=grouped(old,nets)
        y,u,v,t=grouped(new,nets)
        rows.append(dict(circuit=key,old_mm=x,new_mm=y,old_route_pF=p,old_plate_pF=q,
                         old_vias=s,route_pF=u,plate_pF=v,vias=t,shrink_trace_pF=p-u,
                         shrink_plate_pF=q-v,removed_vias=s-t))
    return rows


def evaluate(records,scale,via):
    # No energy credit on non-periodic data. Double each positive change
    # separately, matching the CAN2 capacitive surcharge. Clock-only changes
    # share stackup and etch in this paired model. Keep a zero-credit control.
    clk=records[0]
    loss=0.
    for line in records[1:]:
        loss+=.5*(2*max(0.,-line["shrink_trace_pF"]) + 2*max(0.,-line["shrink_plate_pF"])
                    + max(0.,-line["removed_vias"]))
    clk_credit=scale*(clk["shrink_trace_pF"]+clk["shrink_plate_pF"])+via*clk["removed_vias"]
    return clk_credit,loss


def measure(emit):
    with open(BASE/"copper-HOLD.csv") as f:
        data=list(csv.DictReader(f))
    records=summary(previous(),data)
    emit("clock-route",records)
    cases=[]
    for scale,via,extra in product((0.,.7,.8,1.,1.5,2.),(0.,.2,.4,.6,1.),(0.,.13,.5,1.01)):
        pos,loss=evaluate(records,scale,via)
        free=pos-loss-extra
        i=3.46*20.10*(1.5-free)
        cases.append(dict(paired_fringe=scale,paired_via_pF=via,extra_pF=extra,
                    clock_saved_pF=pos,cmd_dat_penalty_pF=loss,net_saved_pF=free,
                    peak_20M10_extra_uA=i))
    emit("clock-charge",cases)
    return cases

# Before allowing the 1.25 pF in the logic bank, require the measured
# trajectory in the same population. A larger benefit does not add headroom.
CREDIT=1.25


def apply(emit):
    rows=measure(emit)
    qualified=[r for r in rows if r["paired_fringe"]>=.8 and r["paired_via_pF"]>=.2
                                      and r["extra_pF"]<=.13]
    saved=min(r["net_saved_pF"] for r in qualified)
    print("Clock minimum pair saving vs allowed pF",saved,CREDIT)
    require(saved>=CREDIT and any(r["net_saved_pF"]<0 for r in rows),
            "conditional routing allowance")
