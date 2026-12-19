#!/usr/bin/env python3
"""Read the focused E9.13 packet offline. No build, solver, sourcing calls or release."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

if not __debug__ or len(sys.argv)>2:
    raise SystemExit("Run python3 -B verify_focus.py [git-tree] with assertions enabled")
review=Path(__file__).resolve().parent
root=review.parents[3]
current=root/"rev2/qualification/E913"
old=current.parent/"E912"
tree=sys.argv[1] if len(sys.argv)==2 else "HEAD"
sealed={
    "rev2/qualification/E9":"a576d0bf82674cf92384fe4c27f157e2b2beba29",
    "rev2/qualification/E912":"9a0c5783ab2cbd8fff2ad932e291db378d6af21d",
    "rev2/reviews/B3-E9/3e4f6ba/E912":"56e5a24c0e6dcd597a9ebc94bf11809e864aa033",
    "rev2/qualification/E913":"c86669ae021b219a9b6e173f3a81fd9aea3e728e",
}
records={
    "PERSISTENT.md":"6769d9119d5bc1b5a78652494451de757b3b86556a9e647d1900aaa2402ed6c9",
    "replay_u121.py":"cc16f6709e0fc813385181b23497ceeadd225eb29a71638f2882dee246b580fb",
    "u121-issued.json":"fbd59cffec09d9a62f48d8d0a4980b1e28a524baf5839c18b617ca6e6df94671",
    "jobs.csv":"fbdccddd16ba6b41faf75df5e7d18dd1c30d28113b460c30047271855b7cf6a2",
    "changes.csv":"3ad5ff1042523aff73fea55ebf0ab5444316a5e2433ec31708d1e447bc3007f7",
    "layout-repair.json":"7d20984ba4756d3452a27df0d93003cb0f4f28397f32798b646f01793c76d4c1",
}


def git(*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()


def digest(path):
    assert path.is_file() and not path.is_symlink(),path
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_tree():
    for path,expected in sealed.items():
        assert git("rev-parse","--verify",tree+":"+path)==expected,path
    for name,expected in records.items():
        assert digest(review/name)==expected,name
    contents=git("ls-tree","-r","--name-only",tree+":rev2/qualification/E913").splitlines()
    changed=read(review/"changes.csv")
    assert len(changed)==len(contents)==553
    ledger=current/"SHA256SUMS"
    assert digest(ledger)=="9d949de6843f01661d5b83614c1a3feab63e8fd849585cd6ad1e55889a1d34c4"
    hashes={name:h for h,name in (r.split("  ",1) for r in ledger.read_text().splitlines())}
    assert len(hashes)==552 and set(hashes)==set(contents)-{"SHA256SUMS"}
    assert sorted(e["path_under_E913"] for e in changed)==sorted(contents)
    for entry in changed:
        rel=entry["path_under_E913"]
        assert digest(current/rel)==entry["E913_sha256"]==hashes.get(rel,digest(ledger)),rel
        before=digest(old/rel) if (old/rel).is_file() else ""
        assert entry["E912_sha256"]==before,rel
        assert entry["compared_to_E912"]==("identical" if entry["E913_sha256"]==before else
                                            "changed" if before else "added"),rel
    jobs=read(review/"jobs.csv")
    assert len(jobs)==44 and max(float(j["seconds"]) for j in jobs)<=600
    assert [j["job"]for j in jobs if j["exit_code"]=="1"]==["test_sourcing","artwork","diagnose_cam"]
    assert all(j["exit_code"]=="0" for j in jobs if j["stage"] in ("repair","focused"))
    print("Verified E9, E912, its review tree and 553 E913 product files.")


def check_layout():
    checks=current/"checks"
    ref=old/"checks"
    for file in ("pins.json","all-erc.json","excluded.json"):
        assert digest(checks/file)==digest(ref/file),file
    assert sum(map(len,load(checks/"pins.json").values()))==1147
    assert len(read(checks/"pin-map.csv"))==1165
    for name in ("drc.txt","drc10.txt"):
        s=(checks/name).read_text()
        assert all("Found 0 "+k in s for k in ("DRC violations","unconnected pads","Footprint errors"))
    assert "ERC messages: 0  Errors 0  Warnings 0" in (checks/"erc.txt").read_text()
    for file in ("ipc.json","diagnostic-10-HOLD.json"):
        a,b=(load(p/file) for p in (ref,checks))
        assert a["nets"]==b["nets"]==279 and a["plated_barrels"]==860 and b["plated_barrels"]==861
        assert not any(b[q] for q in ("shorts","opens","unmatched","unprobed_conductive_groups","unprobed_islands"))
        assert all(a[k]==b[k] for k in a if k.startswith("USB_"))
        assert abs(a["C532_2_to_OIL_5V_mm"]-.2098)<1e-6 and abs(b["C532_2_to_OIL_5V_mm"]-.2998)<1e-6
    control=load(checks/"diagnostic-10-polygons.json")
    assert len(control["control"])==3 and all(v["extra"]==0 for v in control["replay"].values())
    for section in load(checks/"drills.json").values():
        assert section["counts"]==dict(NPTH_hits=21,PTH_hits=855,PTH_slots=6)
    assert load(checks/"interfaces.json")["JLC_stack_accepted"] is False
    for rel,h in load(review/"layout-repair.json")["final_candidate_sha256"].items():
        assert digest(current/rel)==h
    film=read(checks/"film-delta.csv")
    assert len(film)==11 and all(float(p["elsewhere_mm2"])==float(p["tdk_window_mm2"])==0 for p in film)
    assert all(float(p["D501_xor_mm2"])==float(p["C532_xor_mm2"])==0
               for p in film if p["layer"] in ("g1","g2","g3","g4","gm1"))
    place=checks/"placement"
    scope=load(place/"scope.json")
    assert len(scope["removed"])==11 and len(scope["added"])==12 and scope["moved_pads"]==5
    assert scope["new_via"]==[dict(n="GND",w=.6,d=.30,xy=[69.69,77.75])]
    assert (place/"E912-courtyard-control.txt").read_text().count("[pth_inside_courtyard]")==2
    assert all(abs(float(p["court_signed_X_mm"])-.155)<1.e-6 for p in read(place/"access.csv")[2:])
    paths=read(place/"paths.csv")
    for a,t,b in zip(paths[:2],paths[2:4],paths[4:],strict=True):
        assert float(a["return_mm"])<float(b["return_mm"])<float(t["return_mm"])
        for k in ("local_area_mm2","to_J701_2_mm2","signal_squares","return_squares"):
            assert float(b[k])<float(a[k])<float(t[k])
    print("Verified pin and plot evidence, unchanged USB projections, local film and placement deltas.")


def check_supply():
    directory=current/"sourcing"
    summaries=read(directory/"readback-HOLD.csv")
    assert len(summaries)==6 and [int(r["factory_net"]) for r in summaries]==[9150,9150,18300,9125,9125,18250]
    assert all(r["status"]=="HOLD" and r["firm_allocation"]==r["receipt_confirmed"]==r["price_complete"]=="False"
               for r in summaries)
    pairs={"R128":"C844895","R151":"C2076038","R153":"C2097541","L121":"C6089378",
           "R511":"C4231814","R521":"C4231814","C127":"C3833292","C128":"C3833292"}
    for label in ("preferred","contingency"):
        path=current/"assembly"/("fallback" if label=="contingency" else "")
        m={ref:t for t in read(path/"BOM.csv") for ref in t["Designator"].split(",")}
        assert set(m)=={r["Designator"]for r in read(path/"CPL.csv")} and len(m)==366-(label=="contingency")
        assert all(m[k]["LCSC Part #"]==v for k,v in pairs.items())
        assert {k for k,v in m.items() if not v["LCSC Part #"]}==({"R155","C407"} if label=="preferred" else {"R155"})
        assert m["R155"]["MPN"]=="RNCF0603TKY4K70" and m["R156"]["MPN"]=="RNCF0603TKY2K00"
        for lot in ("A","B","pool"):
            entries=read(directory/label/(lot+"-request-HOLD.csv"))
            assert len(entries)==176 and all(t["status"]=="HOLD" and not t["incoming_code"] for t in entries)
    totals=load(directory/"totals-HOLD.json")
    assert totals["preferred"]["mixed_date_partial_usd"]=="4870.2686"
    assert all(not r["payment_authorized"] and not r["allocation_confirmed"] and r["complete_landed_cost"] is None
               for r in totals.values())
    print("Verified six site mappings, both factory populations and six unsigned lot plans.")


def check_power():
    base=current/"checks/power"
    reuse=load(base/"reuse.json")
    for filename,h in reuse["copied_input_sha256"].items():
        assert h==digest(old/"checks/power"/filename)==digest(base/filename)
    assert reuse["via_C128_1_mm"]==.245
    a,b=load(review/"u121-issued.json"),load(base/"u121.json")
    for folder,run in ((old,a),(current,b)):
        for name,expected in run["inputs"].items():
            if not name.startswith("board/"):
                assert digest(folder/name)==expected,name
    assert a["cases"]==b["cases"] and a["seed"]==b["seed"]
    d=load(base/"diagnosis.json")
    edge=load(base/"edge-resolution.json")
    assert d["control_sha256"]==digest(base/"u121.json") and edge["initial_sha256"]==digest(base/"diagnosis.json")
    assert d["budget_sha256"]==digest(old/"checks/power/load.csv")
    assert len(d["results"])==14 and len(edge["results"])==3
    for r in [*[q["result"] for q in d["results"]],*edge["results"]]:
        assert r["pass"] and r["screen"] and r["all_mV"]>=13 and r["ripple_mV"]>=13
        assert 0<r["settled_max_Hz"]<=1e6 and r["short_ns"]>=1001+2*r["dt_ns"]
        assert all(4.9005<=r["lo"+k]<=r["hi"+k]<=5.0995 for k in "PAST")
    summary=read(base/"operating-mode.csv")
    assert all(r["old_judge"]=="PASS" and float(r["margin_43K4_C"])>0>float(r["margin_70_C"]) for r in summary)
    assert [int(float(r["cuts"]))for r in summary]==[0,0,558,559,0,0,557,558,0,0,3,138,0,0]
    for r in summary[4:8]:
        for k,target in zip(("fixed_A","GNSS_A","excitation_A","digital_A"),(.027,.055,.115,.603)):
            assert abs(float(r[k])-target)<1.e-6
    samples=read(base/"edge-resolution.csv")
    assert [(int(float(p["cut_load"])),int(float(p["periods"]))) for p in samples]==[
        (3,565),(138,566),(303,567),(401,566),(428,567)]
    print("Reproduced evidence includes limiting at nominal command in a permitted write corner.")
    print("HOLD. U121 engineering blocker. Supplier, bench and full qualification gates remain open.")


if __name__=="__main__":
    check_tree()
    check_layout()
    check_supply()
    check_power()
