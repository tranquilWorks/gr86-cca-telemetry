"""Numerical review of a supplier's proposed gauge limits on the held drill map. Always HOLD."""
import argparse
from copy import deepcopy
import csv
from decimal import Decimal as D
from pathlib import Path
import re

from factory import M, ORDER, check, digest, read, emit

PROFILE=M/"supplier-gauges-HOLD.csv"
FIXED="ref mpn feature process X_mm Y_mm".split()
REPORT="finished_min_mm finished_max_mm radial_position_mm registration_mm copper_edge_loss_mm finished_ring_mm".split()
PIN="pin_envelope_mm residual_pin_position_mm".split()
DOC="drawing gauge_report mating_report lot".split()


def template():
    return [dict({k:x[k] for k in FIXED},package_sha256=digest_order,**dict.fromkeys(REPORT+PIN+DOC,""))
            for x in read(M/"bores-HOLD.csv")]


def numeric(value):
    check(re.fullmatch(r"[0-9]{1,2}(\.[0-9]{1,8})?",value),"non-metric or missing field")
    return D(value)


def review(rows):
    base=template()
    check(len(rows)==len(base)==51 and len({r["lot"] for r in rows})==1,"one complete lot required")
    margins=[]
    for r,b,h in zip(rows,base,read(M/"bores-HOLD.csv"),strict=True):
        why=(b["ref"],b["feature"])
        check(list(r)==list(b) and all(r[k]==v for k,v in b.items() if v) and
              all(r[k].strip().casefold() not in ("","n/a","none","unknown","hold","pending","pass","tbd")
                  and not r[k].strip().startswith("<") for k in DOC),why)
        a,z,rad,reg,etch=map(numeric,(r[k] for k in REPORT[:5]))
        check(0<a<=z and rad>0 and reg>0 and etch>0,why)
        # The proposal is one possible contract. Reject other processes for separate review.
        pin=h["process"]=="PTH"
        slacks=[a-D(h["controlled_min_mm"]),D(h["controlled_max_mm"])-z,D(".015")-rad,
                D(".015")-reg,D(".005")-etch,
                D(h["nominal_slack_mm"])-max(D(0),(z-D(h["finished_mm"]))/2)-reg-etch]
        if pin:
            dia,offset=map(numeric,(r[k] for k in PIN))
            check(dia>0 and offset>0,why)
            slacks.extend([D(".910")-dia,D(".015")-offset,
                a-dia-2*(rad+offset)-D(".010"),numeric(r["finished_ring_mm"])-D(".254"),
                D(".775")-z/2-reg-etch-D(".254")])
        else:
            check(not any(r[k] for k in PIN+["finished_ring_mm"]),why)
        check(min(slacks)>=0,(why,"outside proposed envelope",str(min(slacks))))
        margins.append(min(slacks))
    return min(margins)


def exercise():
    base=template()
    for row in base:
        row.update(dict.fromkeys(DOC,"synthetic"))
        row.update(radial_position_mm="0.015",registration_mm="0.015",copper_edge_loss_mm="0.005")
        if row["process"]=="PTH":
            row.update(finished_min_mm="0.980",finished_max_mm="1.000",pin_envelope_mm="0.910",
                       residual_pin_position_mm="0.015",finished_ring_mm="0.255")
        else:
            row.update(finished_min_mm="2.975",finished_max_mm="3.025")
    check(review(base)==0,"boundary")
    def refuse(rows):
        try:
            review(rows)
        except ValueError:
            return
        raise AssertionError("accepted incorrect return")
    for a in (template(),base[1:],base+[base[-1]],base[:1]+base[:-1]):
        refuse(a)
    variants=[("PTH","finished_min_mm","0.979"),("PTH","finished_max_mm","1.001"),
              ("PTH","pin_envelope_mm","0.911"),("PTH","residual_pin_position_mm","0.016"),
              ("PTH","finished_ring_mm","0.253"),("NPTH","finished_min_mm","2.974"),
              ("NPTH","finished_max_mm","3.026"),("NPTH","registration_mm","0.016"),
              ("NPTH","copper_edge_loss_mm","0.006"),("PTH","radial_position_mm","0.016"),
              ("PTH","mpn","430451202"),("PTH","gauge_report",""),("NPTH","mating_report","pending"),
              ("NPTH","X_mm","0"),("NPTH","lot","unknown"),("NPTH","process","PTH"),
              ("PTH","package_sha256","0"*64),("PTH","finished_max_mm","NaN")]
    for process,k,value in variants:
        rows=deepcopy(base)
        next(r for r in rows if r["process"]==process)[k]=value
        refuse(rows)
    print("PASS 51-site synthetic boundary, 22 malformed or unsupported returns refused. No physical approval.")


digest_order=digest(ORDER)
if __name__=="__main__":
    check(__debug__ and digest_order=="835ea0dba9e1f5492a1632689fced7099fd87a1a55992becd88219dc9834a7f3","archive")
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write",action="store_true")
    ap.add_argument("return_csv",type=Path,nargs="?")
    args=ap.parse_args()
    emit(PROFILE,template(),args.write)
    exercise()
    if args.return_csv:
        with args.return_csv.open(encoding="utf-8-sig",newline="") as f:
            data=csv.DictReader(f,strict=True)
            check(data.fieldnames==list(template()[0]),"header order or duplicate")
            print("Smallest allowance remaining (mm)",review(list(data)))
        print("HOLD for original report, calibration, lot, uncertainty, process and mechanical review.")
